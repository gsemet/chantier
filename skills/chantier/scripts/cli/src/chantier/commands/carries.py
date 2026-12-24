"""The mark a CR leaves on the CRs stacked on it when it leaves the batch, or a release is
abandoned, with its PR not merged: they carry its changes until a head without them is shipped,
and the route that takes them out. Written from the record alone; no git read can block it."""

from __future__ import annotations

from collections.abc import Iterable

from chantier.core import handover as handed
from chantier.core.batch import Batch
from chantier.core.ended import ENDED
from chantier.core.no_pr import is_study
from chantier.core.records import BatchRecord, CrEntry, read_events
from chantier.core.release_records import Carry
from chantier.core.releases import HEAD_EVENTS, fix_apart, has_started, ranked
from chantier.stacks import stacked_on

ORDERED = frozenset({"stack", "series"})


def recorded_heads(b: Batch, r: CrEntry) -> list[str]:
    """Every head the record ever held for the CR: its entry's, and those it shipped and pushed."""
    found = [
        e.head
        for e in read_events(b.repo.store, b.dir)
        if e.cr == r.id and e.kind in HEAD_EVENTS and e.head
    ]
    return list(dict.fromkeys([*found, *([r.head] if r.head else [])]))


def above(d: BatchRecord, r: CrEntry, deps: Iterable[CrEntry] = ()) -> list[CrEntry]:
    """The open CRs that have started and stand on the CR `r`, in the batch's order: higher in a
    stack's or a series' order or started on its branch, waiting for it (`after`, in every mode), or
    one of `deps`, the CRs that waited with it while it was held or parked."""
    order = ranked(d.crs)
    at = next(i for i, x in enumerate(order) if x.id == r.id)
    waited = {x.id for x in deps}

    def stands(i: int, x: CrEntry) -> bool:
        if d.mode in ORDERED and (i > at or x.start_on == r.branch):
            return True
        return r.id in x.after or x.id in waited

    return [
        x
        for i, x in enumerate(order)
        if x.id != r.id
        and x.status not in ENDED
        and has_started(x)
        and not fix_apart(d.crs, x)
        and stands(i, x)
    ]


def mark(b: Batch, r: CrEntry, deps: Iterable[CrEntry] = ()) -> list[CrEntry]:
    """Record on each CR that stands on the leaving CR `r` (`above`) that it carries `r`'s
    changes; the CRs marked. Nothing for a CR whose PR was merged (its changes are on the default
    branch) or with no recorded head (it never gave anything to a CR above). Read before `r` leaves
    its place; `deps` are worked out before a held or parked `r` is unset. A CR handed back with
    no PR marks only the CRs its hand-back saw holding its own commits."""
    if r.no_pr is not None and r.status not in ENDED:  # no PR: in no chain
        heads = [r.no_pr.head] if r.no_pr.head else []
        found = [x for x in above(b.record, r, deps) if x.id in r.no_pr.above] if heads else []
    elif r.merged_pr or not (heads := recorded_heads(b, r)):
        return []
    else:
        found = above(b.record, r, deps)
    for c in found:
        c.carries = [*[x for x in c.carries if x.release != r.id], Carry(release=r.id, heads=heads)]
        b.touch(c)
    return found


def _stack_route(d: BatchRecord, r: CrEntry, marked_: list[CrEntry], why: str) -> list[str]:
    note = f"drop: {r.id} {why}"
    out = [
        f'stack: `take stack --note "{note}"`, or `[foreman→stack] note {note}` to the running '
        "stack driver; then the drop steps (help stack-changes)"
    ]
    out += [
        f"[foreman→driver {c.id}] note rebase: stacked on {stacked_on(d, c, [r.id])}, "
        f"without {r.id}"
        for c in marked_
        if c.status == "working" and _in_route(c)
    ]
    return out


def _in_route(c: CrEntry) -> bool:
    """A held or parked marked CR gets no step: its mark stands, and `ship` refuses it once it is
    back until its head is clean."""
    return c.held is None and c.parked is None and not is_study(c)  # a study: no step either


def _series_route(r: CrEntry, marked_: list[CrEntry], why: str, prefix: str) -> list[str]:
    word = "abandoned" if why == "abandoned" else "dropped"
    note = f"rebase: {r.id} {word}"
    out = []
    for c in marked_:
        if not _in_route(c):
            continue
        if c.status == "working":
            out.append(f"[foreman→driver {c.id}] note {note}")
        elif c.status in {"ready", "blocked"}:
            out.append(f'{prefix}`take {c.id} --note "{note}"`')
    return out


def route(b: Batch, r: CrEntry, marked_: list[CrEntry], why: str) -> list[str]:
    """What takes the leaving CR's changes out of the marked CRs, `why` being `abandoned` or
    `to <destination>`; nothing when none was marked. A parallel batch has no order: the series'
    notes, with no `series, bottom up:` prefix."""
    if not marked_:
        return []
    d = b.record
    waiting = handed.waiting(d)  # the user has them: their notes wait for the return
    drafts = [
        f"turn the PR of {c.id} back to draft first: {c.pr}"
        for c in marked_
        if c.pr and c.pr_draft is not True
    ]
    ids = ", ".join(c.id for c in marked_)
    free = [c for c in marked_ if c.id not in waiting]
    if d.mode == "stack":
        steps = _stack_route(d, r, free, why)
    else:
        prefix = "series, bottom up: " if d.mode == "series" else ""
        steps = _series_route(r, free, why, prefix)
    return [f"{ids} carry {r.id}'s changes: do not merge them until it is out", *drafts, *steps]
