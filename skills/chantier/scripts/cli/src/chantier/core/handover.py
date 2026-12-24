"""A handed-over CR: the one refusal of its Driver's commands, the CRs whose restack waits for
it, and the start and end of the suspension."""

from __future__ import annotations

from chantier.core.clock import hm, now
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import ranked


def refusal_text(c: CrEntry) -> str:
    h = c.handover
    assert h is not None
    return (
        f"{c.id} is handed over to the user (order {h.order}, since {hm(h.t)}): nothing recorded; "
        f"only their order return {c.id} gives it back"
    )


def refuse(c: CrEntry) -> None:
    """Exit 2 on a command that records something on a handed-over CR, whatever lease it gives."""
    if c.handover is not None:
        raise ChantierError(refusal_text(c), EXIT_PRECONDITION)


def refuse_unit(d: BatchRecord, unit: str) -> None:
    """`refuse` for a unit: a CR's id, or the CR of a QA order (the stack is no CR's)."""
    cr = next((o.cr for o in d.orders if o.id == unit), unit)
    for c in d.crs:
        if c.id == cr:
            refuse(c)


def handed(d: BatchRecord) -> list[CrEntry]:
    """The CRs handed over, in batch order."""
    return [c for c in sorted(d.crs, key=lambda x: x.order) if c.handover is not None]


def waiting(d: BatchRecord) -> set[str]:
    """The CRs whose branch nobody but the user rebases or pushes: the handed-over ones, and in a
    stack or a series every CR above the lowest of them, until the return."""
    found = {c.id for c in handed(d)}
    if not found or d.mode not in ("stack", "series"):
        return found
    order = [c.id for c in ranked(d.crs)]
    return found | set(order[min(order.index(x) for x in found) :])


def refuse_stack_push(d: BatchRecord, c: CrEntry) -> None:
    """`push --unit stack` of a CR at or above a handed-over one waits for the return."""
    refuse(c)
    if c.id in waiting(d):
        refuse(handed(d)[0])


def suspend(c: CrEntry, order: str) -> None:
    """The CR's lease is suspended: no expiry, never `not confirmed`, ended by nothing but
    `close`."""
    if c.lease is not None:
        c.lease.suspended, c.lease.suspended_by = now(), order


def close(d: BatchRecord, c: CrEntry) -> None:
    """The handover is over (a return, a drop, a merge): its order is done, and the suspended lease
    ends, so the old Driver's number is `claim lost`."""
    if c.handover is None:
        return
    for o in d.orders:
        if o.id == c.handover.order and not o.done:
            o.done = now()
    if c.lease is not None:
        c.lease.unset("suspended")
        c.lease.unset("suspended_by")
        c.lease.ended = c.lease.ended or now()
    c.unset("handover")
