"""`order after`: what a queued CR, or a release that has not acted, waits for, replaced
(`--note`) or changed by one ref (`--add`, `--remove`); a ref names a CR of the batch by its id,
its folder slug or its path. A release that has started and not acted takes the change with no
voiding, but a CR that already stands on it in a stack or a series; the steering session relays
the new wait to its Driver."""

from __future__ import annotations

from pathlib import Path

from chantier.commands import carries
from chantier.commands.orders_word import Word, target
from chantier.commands.release_waits import (
    check_cycles,
    check_dependent,
    check_split,
    depends,
    void_gained,
)
from chantier.core.batch import Batch
from chantier.core.ended import DONE, ENDED
from chantier.core.errors import ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.records import CrEntry, read_events
from chantier.core.releases import (
    abandon_waits_for_handback,
    acts,
    done_actions,
    drop_waits_for_handback,
    has_started,
    is_open_release,
)
from chantier.lifecycle.filing import slugify
from chantier.lifecycle.stages import cr_slug
from chantier.rails import is_release
from chantier.stacks import in_order, stack_base

USAGE = (
    'order after <cr> --note "<refs>" (replaces the list; - for none) | --add "<refs>" | '
    '--remove "<refs>", for a queued CR, or a release that has not acted; a ref is a CR of the '
    "batch: its id (CR-447, 447), its folder slug, or its path (3-ready/<slug>, "
    "4-batch/1-pending/<n>-<slug>), comma separated"
)
_FORMS = (
    "its id (CR-447, 447), its folder slug, or its path "
    "(3-ready/<slug>, 4-batch/1-pending/<n>-<slug>)"
)


def resolve_ref(b: Batch, ref: str) -> CrEntry:
    """The CR of the batch a ref names: its id, else its folder slug or path."""
    text = normalize_cr(ref.strip())
    by_id = next((x for x in b.record.crs if x.id == text), None)
    if by_id is not None:
        return by_id
    key = slugify(cr_slug(Path(text.rstrip("/\\")).name))
    found = [x for x in b.record.crs if cr_slug(Path(x.path or "").name) == key]
    if len(found) == 1:
        return found[0]
    if found:
        ids = ", ".join(x.id for x in found)
        raise ChantierError(
            f"order after: {ref.strip()} names several CRs of {b.id}: {ids}; name it by its id"
        )
    raise ChantierError(f"order after: {ref.strip()} is not a CR of {b.id}; a ref is {_FORMS}")


def refs_of(text: str) -> list[str]:
    return [s.strip() for s in text.split(",") if s.strip()]


def _check_ref(c: CrEntry, dep: CrEntry) -> None:
    if is_release(dep) and not is_release(c):
        raise ChantierError(
            f"order after: {dep.id} is a release CR: a CR does not wait for a release"
        )
    if dep.id == c.id:
        raise ChantierError(f"order after: {c.id} cannot wait for itself")
    if is_release(dep) and dep.order > c.order:
        raise ChantierError(
            f"order after: {dep.id} was added after {c.id}: a release does not wait for a "
            "release added after it"
        )


def _checked(b: Batch, c: CrEntry, refs: list[str]) -> list[str]:
    """The ids the refs name, checked: no release for a CR, no later one for a release, not
    itself; a merged or done CR is met and not recorded; each once."""
    ids: list[str] = []
    for ref in refs:
        dep = resolve_ref(b, ref)
        _check_ref(c, dep)
        if dep.status not in {"merged", DONE} and dep.id not in ids:
            ids.append(dep.id)
    return ids


def _wanted(w: Word, c: CrEntry) -> list[str]:
    """The list the order asks for, as ids: the typed one, the current one plus, or minus. A
    release keeps the ended entries of its list, which place them under it."""
    b = w.b
    if w.add:
        added = _checked(b, c, refs_of(w.add))
        return [*c.after, *(x for x in added if x not in c.after)]
    kept = {x.id for x in b.record.crs if is_release(c) and x.status in ENDED and x.id in c.after}
    if w.remove:
        gone = {x.id for x in (resolve_ref(b, r) for r in refs_of(w.remove))}
        _check_earlier(b, c, gone)
        return [x for x in c.after if x not in gone - kept]
    typed = [] if w.note.strip() == "-" else _checked(b, c, refs_of(w.note))
    _check_earlier(b, c, {x for x in c.after if x not in typed and x not in kept})
    return [x for x in c.after if x in kept and x not in typed] + typed


def _check_earlier(b: Batch, c: CrEntry, gone: set[str]) -> None:
    """An earlier release stays in a release's waits: releases run one at a time."""
    for x in b.record.crs:
        if is_release(c) and is_release(x) and x.id in gone and x.id in c.after:
            raise ChantierError(
                f"order after: {c.id} waits for {x.id}: releases run one at a time, in the "
                "order they were added"
            )


def _route(c: CrEntry, did_undoable: bool) -> str:
    """The way left to a release that has acted, as the command it names takes it
    (release-waits-edit-Q11)."""
    if did_undoable:
        cmd = f'`order abandon {c.id} --note "<the user\'s words>"`'
        if abandon_waits_for_handback(c):
            return (
                f"{cmd}, taken once its Driver has handed it back (`order drop` is refused: it did "
                "what cannot be undone)"
            )
        return f"{cmd} (the release stays until released or abandoned; `order drop` is refused)"
    cmd = f"`order drop {c.id} --note trash|ready|P1..P4`"
    if drop_waits_for_handback(c):
        return (
            f"{cmd}, taken once its Driver has handed it back: a drop is refused while its PR "
            f"{c.pr} is open (`order abandon` is refused: it did nothing that cannot be undone)"
        )
    return (
        f"{cmd} (it leaves the batch and joins again with `order add --release`; `order abandon` "
        "is refused: it did nothing that cannot be undone)"
    )


def _check_open(b: Batch, c: CrEntry) -> bool:
    """What may still change: a queued CR; a release that has not acted. True for an open release
    that has started and has not acted."""
    if is_release(c) and c.status not in ENDED and has_started(c):
        if not is_open_release(c):
            raise ChantierError(
                f"order after: {c.id} has started: what a release waits for is changed only "
                "before it starts"
            )
        events = read_events(b.repo.store, b.dir)
        if done := acts(b.record, c, events):
            route = _route(c, bool(done_actions(b.record, c, events)))
            raise ChantierError(
                f"order after: {c.id} has started and has acted ({'; '.join(done)}): what a "
                f"release waits for is changed only before it acts. Left: {route}."
            )
        return True
    if c.status != "queued":
        stack = "; in a stack, its place and base are set by `stack`"
        raise ChantierError(
            f"cannot change what {c.id} waits for: it is {c.status}, not queued"
            + (stack if b.record.mode == "stack" else "")
        )
    return False


def _check_standing(b: Batch, r: CrEntry, added: list[str]) -> None:
    """In a stack or a series, nothing is put under a started release that a started CR already
    stands on (release-waits-edit-Q12)."""
    if b.record.mode not in carries.ORDERED or not added:
        return
    standing = [x.id for x in carries.above(b.record, r)]
    for i in added:
        if i in standing:
            raise ChantierError(
                f"order after: {i} has started and stands on {r.id} (standing on it: "
                f"{', '.join(standing)}): nothing is put under a release that already carries a "
                "CR's commits"
            )


def after(w: Word) -> list[str]:
    b, c, cr_id = w.b, target(w), w.cr_id
    started = _check_open(b, c)
    ids = _wanted(w, c)
    previous = list(c.after)
    added = [x for x in ids if x not in previous]
    if started:
        _check_standing(b, c, added)
    if is_release(c):
        check_split(b.record.crs, c, ids)
    before = depends(b.record.crs, c)
    places = _places(b)
    _set_after(c, ids)
    try:
        check_cycles(b)
        if not is_release(c):
            check_dependent(b.record.crs, c, before)
    except ChantierError:
        _set_after(c, previous)
        raise
    b.touch(c)
    moved = [i for i, under in _places(b).items() if places.get(i, under) != under]
    b.log("depends", cr_id, after=ids, **({"moved": moved} if moved else {}))
    if is_release(c) and not started:
        void_gained(b, c, added)
    w.recorded = ", ".join(ids) if ids else "-"
    line = f"{cr_id} now waits for {', '.join(ids)}" if ids else f"{cr_id} waits for nothing"
    out = [line + (" (unchanged)" if ids == previous else "")]
    if started and added:
        out.append(
            f"{cr_id} has started: the steering session relays the new wait to its Driver (this "
            "command sends it nothing)"
        )
    if started and b.record.mode in carries.ORDERED and c.id in moved:
        base = stack_base(b.record, c, b.repo, planned=True)
        out.append(
            f"{cr_id}'s place and base follow its waits: it now stands on {base}; the stack "
            "driver restacks it (`help stack-restack`)"
        )
    return out


def _places(b: Batch) -> dict[str, str]:
    """The CR under each CR in the order of a stack or a series: its base's side."""
    ids = [x.id for x in in_order(b.record)]
    return dict(zip(ids, ["", *ids], strict=False))


def _set_after(c: CrEntry, ids: list[str]) -> None:
    if ids:
        c.after = ids
    else:
        c.unset("after")
