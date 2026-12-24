"""`chantier order drop`: a CR leaves the batch for the trash, the backlog or the next batch
(`3-ready`)."""

from __future__ import annotations

from chantier.commands import carries
from chantier.commands.orders_word import Word, target
from chantier.commands.release_waits import release_gone
from chantier.core import leases
from chantier.core.batch import Batch
from chantier.core.ended import ABANDONED, DONE
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import LIVE, TRASH, BatchRecord, CrEntry, read_events
from chantier.core.releases import done_actions, drop_waits_for_handback
from chantier.lifecycle.moveout import check_drop_free, leave_batch, pr_clause
from chantier.rails import apart, is_parked
from chantier.stack_apart import dependents


def check_stays(b: Batch, c: CrEntry) -> None:
    """A release that did what cannot be undone stays in its batch: no drop, no cancel."""
    if done := done_actions(b.record, c, read_events(b.repo.store, b.dir)):
        raise ChantierError(
            f"{c.id} of {b.id} did what cannot be undone ({done[0]}): it stays until it is "
            "released or the user declares it abandoned "
            f'(`order abandon {c.id} --note "<the user\'s words>"`)',
            EXIT_PRECONDITION,
        )


def _check_drop(b: Batch, c: CrEntry, to: str) -> None:
    """What refuses a drop, before anything changes."""
    if c.status == "merged":
        raise ChantierError(f"cannot drop {c.id}: it is already merged")
    if c.status == ABANDONED:
        raise ChantierError(f"cannot drop {c.id}: it is abandoned", EXIT_PRECONDITION)
    if c.status == DONE:
        raise ChantierError(f"cannot drop {c.id}: it is done, accepted with no PR")
    if c.status == "cancelled":
        raise ChantierError(f"{c.id} is already dropped: {c.path}", EXIT_PRECONDITION)
    if drop_waits_for_handback(c):
        raise ChantierError(
            f"{c.id} is working with its release PR {c.pr} open: drop is taken once its Driver "
            "has handed it back",
            EXIT_PRECONDITION,
        )
    check_stays(b, c)
    check_drop_free(b, c, to)


def _apart_line(
    d: BatchRecord, c: CrEntry, to: str | None, waiting: list[CrEntry], marked: list[CrEntry]
) -> str:
    """What dropping a held or parked CR says about the CRs that wait with it (`waiting`, worked
    out while it is still apart): none, no stack driver is needed; else who takes its commits out
    of their branches (park-live-Q16), unless the drop marked one of them: then the route says it,
    once."""
    kind = "parked" if is_parked(c) else "held"
    if not waiting:
        return f"{c.id} was {kind}: no stack driver needed"
    head = f"{c.id} was {kind}; waiting with it: {', '.join(x.id for x in waiting)}"
    if {x.id for x in waiting} & {x.id for x in marked}:
        return head
    tail = (
        f'the stack driver takes it out of their branches (`take stack --note "drop: {c.id} to '
        f'{to}"`)'
        if d.mode == "stack"
        else "their Drivers rebase to take its commits out "
        f"(the Foreman's note `rebase: {c.id} dropped`)"
    )
    return f"{head}: {tail}"


def stop_driver(c: CrEntry) -> list[str]:
    """A handed-over CR that ends keeps its Driver's agent: the steering session stops it."""
    if c.handover is None or not c.agent:
        return []
    return [f"stop its Driver if it still runs ({c.agent}), then `agents set {c.id} - --epoch <n>`"]


def drop(w: Word) -> list[str]:
    """`order drop <cr> --note <folder>`: the CR leaves the batch for `6-trash`, the backlog
    (`2-backlog/P<n>`) or the next batch (`3-ready`), its work kept; a live CR only records where,
    `cancel` moves it."""
    b, c, cr_id, to = w.b, target(w), w.cr_id, w.note
    _check_drop(b, c, to)
    out = []
    was_apart = apart(c)
    waiting = dependents(b.record.crs, c, b.record.mode) if was_apart else []
    # read while the CR still holds its place and its PR
    marked = carries.mark(b, c, waiting)
    if was_apart:
        out.append(_apart_line(b.record, c, to, waiting, marked))
        c.unset("held")
        c.unset("parked")
    c.left_to = to
    told = release_gone(b, c) if c.kind == "release" else []
    told += carries.route(b, c, marked, f"to {to}")
    w.clause = pr_clause(b, c)
    if c.status in LIVE:
        leases.end(c.lease)  # its old Driver's next command is `claim lost`
        b.touch(c)
        return [
            f"{cr_id} is live: the Foreman stops its Driver, then `chantier cancel {cr_id}`",
            *out,
            *told,
        ]
    out += stop_driver(c)
    lost = leave_batch(b, c)
    b.touch(c, status="cancelled")
    w.ended = True  # `end_of_batch` pauses the batch, or says what keeps it open
    here = "" if to == TRASH else f" to {to}"
    out.append(f"dropped {cr_id}{here}: {c.path}")
    if w.clause and (b.record.steering == "direct" or marked):
        out.append(w.clause.removeprefix("; "))
    return [*out, *lost, *told]
