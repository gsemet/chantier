"""What each release of a batch waits for (its `after`), kept as CRs arrive, leave and come back,
and checked so that no release waits for a CR without the open CRs it depends on."""

from __future__ import annotations

from collections.abc import Iterable

from chantier.core.batch import Batch
from chantier.core.ended import ENDED
from chantier.core.errors import ChantierError
from chantier.core.records import CrEntry, read_events
from chantier.core.releases import (
    acts,
    find,
    fix_apart,
    has_started,
    open_releases,
    releases,
    unstarted,
)


def check_cycles(b: Batch) -> None:
    graph = {x.id: x.after for x in b.record.crs}
    done: set[str] = set()

    def visit(node: str, path: list[str]) -> None:
        if node in path:
            cycle = [*path[path.index(node) :], node]
            raise ChantierError(f"dependency cycle: {' → '.join(cycle)}")
        if node in done:
            return
        for nxt in graph.get(node, []):
            visit(nxt, [*path, node])
        done.add(node)

    for node in graph:
        visit(node, [])


def _open(crs: list[CrEntry], cr_id: str) -> CrEntry | None:
    found = find(crs, cr_id)
    return found if found is not None and found.status not in ENDED else None


def _aside(crs: list[CrEntry], r: CrEntry, c: CrEntry) -> bool:
    """A fix of `r` or of an earlier release, which `r` never waits for by itself."""
    ids = [x.id for x in releases(crs)]
    if not fix_apart(crs, c) or c.fix_for not in ids or r.id not in ids:
        return False
    return ids.index(c.fix_for) <= ids.index(r.id)


def _missing(crs: list[CrEntry], r: CrEntry, c: CrEntry, after: Iterable[str]) -> list[str]:
    """The open CRs `c` depends on that `r`, waiting for `after`, would not wait for."""
    held = set(after)
    return [
        d.id
        for i in c.after
        if (d := _open(crs, i)) is not None
        and d.kind != "release"
        and d.id not in held
        and not _aside(crs, r, d)
    ]


def split(crs: list[CrEntry], r: CrEntry, after: list[str]) -> list[tuple[str, str]]:
    """The pairs (x, d): `r`, waiting for `after`, would wait for x and not for d, which x
    depends on."""
    return [
        (x.id, d)
        for i in after
        if (x := _open(crs, i)) is not None and x.kind != "release"
        for d in _missing(crs, r, x, after)
    ]


def check_split(crs: list[CrEntry], r: CrEntry, after: list[str]) -> None:
    """Refuses a change of a release's waits that would part a CR from one it depends on."""
    old = split(crs, r, r.after)
    for x, d in split(crs, r, after):
        if (x, d) not in old:
            raise ChantierError(
                f"order after: {r.id} would wait for {x} and not for {d}, which {x} depends on"
            )


def depends(crs: list[CrEntry], c: CrEntry) -> list[str]:
    """Every open CR that `c` depends on, directly or through others."""
    found: list[str] = []
    todo = list(c.after)
    while todo:
        d = _open(crs, todo.pop(0))
        if d is not None and d.kind != "release" and d.id not in found:
            found.append(d.id)
            todo += d.after
    return found


def check_dependent(crs: list[CrEntry], c: CrEntry, before: list[str]) -> None:
    """Refuses a change of what `c` waits for that gives it a dependency (`before` held the ones
    it had) which a release waiting for `c` does not wait for."""
    for r in open_releases(crs):
        if c.id not in r.after:
            continue
        for i in depends(crs, c):
            d = _open(crs, i)
            if d is not None and i not in before and i not in r.after and not _aside(crs, r, d):
                raise ChantierError(
                    f"order after: {r.id} waits for {c.id}, which would depend on {i}, which "
                    f"{r.id} does not wait for"
                )


def new_waits(b: Batch, r: CrEntry) -> None:
    """A release that joins the batch waits for every other CR that has not ended, the earlier
    releases included, fixes of a release that stays excepted; never for a later release."""
    crs = b.record.crs
    after = list(r.after)
    after += [
        x.id
        for x in crs
        if x.id != r.id
        and x.id not in after
        and x.status not in ENDED
        and not fix_apart(crs, x)
        and not (x.kind == "release" and x.order > r.order)
    ]
    if after:
        r.after = after
    else:
        r.unset("after")
    check_cycles(b)


def _void(b: Batch, r: CrEntry, added: str) -> None:
    """The release gained a CR: the user's word to run its procedure no longer holds."""
    if r.procedure:
        r.unset("procedure")
        r.append("notes", f"procedure word voided: {added} was added")
        b.log("confirm-void", r.id, added=added)


def void_gained(b: Batch, r: CrEntry, gained: list[str]) -> None:
    """The same, for the CRs a release's waits gain by `order after`."""
    if gained:
        _void(b, r, ", ".join(gained))


def arrive(b: Batch, c: CrEntry) -> list[str]:
    """A CR that arrives (added, back, or a fix whose release left) joins the waits of each
    release not started yet, unless it depends on a CR that release does not wait for; the line
    that says which and why, and for each release started that has not acted, the line that names
    `order after` (it joins no such release by itself)."""
    crs = b.record.crs
    if c.status in ENDED or c.kind == "release" or fix_apart(crs, c):
        return []
    told = []
    for r in unstarted(crs):
        if c.id in r.after:
            continue
        if blockers := _missing(crs, r, c, [*r.after, c.id]):
            told.append(_depends_line(r, c, blockers))
            continue
        r.after = [*r.after, c.id]
        b.touch(r)
        _void(b, r, c.id)
    told += _told_started(b, c)
    check_cycles(b)
    return told


def _depends_line(r: CrEntry, c: CrEntry, blockers: list[str]) -> str:
    return (
        f"{r.id} does not wait for {c.id}: it depends on {', '.join(blockers)}, which {r.id} "
        "does not wait for"
    )


def _told_started(b: Batch, c: CrEntry) -> list[str]:
    """The open releases that have started and not acted, which `c` does not join by itself: the
    command that makes one wait for it (release-waits-edit-Q4). Nothing for one that has acted."""
    crs = b.record.crs
    started = [r for r in open_releases(crs) if has_started(r) and c.id not in r.after]
    if not started:
        return []
    events = read_events(b.repo.store, b.dir)
    told = []
    for r in started:
        if acts(b.record, r, events):
            continue
        if blockers := _missing(crs, r, c, [*r.after, c.id]):
            told.append(_depends_line(r, c, blockers))
            continue
        told.append(
            f"{r.id} does not wait for {c.id} (it has started and has done nothing that cannot be "
            f"undone): order after {r.id} --add {c.id} makes it wait"
        )
    return told


def leave_waits(b: Batch, cr_id: str) -> None:
    """A CR that comes back is first taken out of every release's waits: it arrives anew."""
    for r in releases(b.record.crs):
        if cr_id in r.after:
            if left := [x for x in r.after if x != cr_id]:
                r.after = left
            else:
                r.unset("after")
            b.touch(r)


def release_gone(b: Batch, r: CrEntry) -> list[str]:
    """A release left or was abandoned: its open fixes are ordinary CRs now, and arrive, each
    after the ones it depends on."""
    crs = b.record.crs
    fixes = [c for c in crs if c.kind == "fix" and c.fix_for == r.id and c.left_to is None]
    # a CR depends on more open CRs than any CR it depends on
    fixes.sort(key=lambda c: len(depends(crs, c)))
    return [line for c in fixes for line in arrive(b, c)]


def release_back(b: Batch, r: CrEntry) -> None:
    """A release that left comes back: its fixes are its own again, and the other releases stop
    waiting for them."""
    for c in list(b.record.crs):
        if c.kind == "fix" and c.fix_for == r.id:
            leave_waits(b, c.id)
