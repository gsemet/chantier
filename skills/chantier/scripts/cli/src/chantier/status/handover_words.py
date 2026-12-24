"""The words of a handed-over CR and of a returned one. The record keeps a handed CR `blocked`;
every surface shows the state `handover` until `order return`."""

from __future__ import annotations

from chantier.core.clock import hm
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.waits import open_counted

WORD = "handover"
RETURNED = "returned:"  # the blocked reason of a CR the user gave back
NOW = "The user works on it."
NEXT = "The user's `order return`, then a new Driver."


def published(c: CrEntry) -> str:
    """The state a surface shows: `handover` while the user has the CR, else its status."""
    return WORD if c.handover is not None else c.status


def open_block(c: CrEntry) -> str | None:
    """The reason a CR waits for someone: none for a handed-over one, the user has it."""
    return c.blocked_reason if published(c) == "blocked" else None


def returned(c: CrEntry) -> bool:
    """A blocked CR the user gave back, with no wait since: the steering session owes its take,
    nobody waits for the user."""
    mine = c.status == "blocked" and (c.blocked_reason or "").startswith(RETURNED)
    return mine and not open_counted(c)


def marks(c: CrEntry) -> str:
    """`since 14:05 UTC (order O-7), requested, Driver unreachable`: the time and the order, then
    `requested` until the Driver has paused, and the mark of one that could not be reached."""
    h = c.handover
    assert h is not None
    said = [f"since {hm(h.t)} (order {h.order})"]
    if h.given is None:
        said.append("requested")
    if h.unreachable is not None:
        said.append("Driver unreachable")
    return ", ".join(said)


def pause_text(d: BatchRecord, order: str) -> str | None:
    """A pending handover order's due words: the pause to send; None for any other order."""
    c = next((c for c in d.crs if c.handover is not None and c.handover.order == order), None)
    if c is None:
        return None
    return (
        f"order {order} handover {c.id}: send `[foreman→driver {c.id}] pause handover: {order}`, "
        f"then `order done {order} --epoch <n>` on its `paused:` answer (no answer: stop it, "
        f"`order handover {c.id} --unreachable`)"
    )


def handoff_lines(c: CrEntry, events: list[EventRecord]) -> list[str]:
    """`handoff`'s and the briefs' lines: whether a handed-over CR is given, or what the user's
    latest return left to read; none for a CR never taken over."""
    h = c.handover
    if h is not None:
        state = "given" if h.given else "requested, not given yet: write nothing"
        lost = [f"Driver unreachable: {h.unreachable}"] if h.unreachable is not None else []
        return [f"handover: {state} (order {h.order}, since {hm(h.t)})", *lost]
    e = next((e for e in reversed(events) if e.kind == "return"), None)
    if e is None:
        return []
    out = [f"returned: order {e.order}, {e.t[:10]} (handover {e.handover})"]
    if e.not_checked:
        out.append(str(e.not_checked))
    elif e.commits:
        out += ["user's commits:", *(f"  {x}" for x in e.commits)]
    else:
        out.append("user's commits: none")
    if e.handover_note:
        out.append(f"handover note: {e.handover_note}")
    return [
        *out,
        f"specification: {'amended by the user' if e.spec_changed else 'unchanged'}",
        "proofs: all owed again",
    ]
