"""Comparing a recorded head with a head, and reading what stands at one: a long gate pass, a
verdict, a carry."""

from __future__ import annotations

import re
from typing import NamedTuple

from chantier.core.records import EventRecord

# the note the Driver records after the Inspector's pass (cr-path), of a round or of a move
APPROVED = re.compile(r"(?:r\d+|move \S+ \([^)]*\)) inspector approved at \S")


def same_head(recorded: str | None, head: str | None) -> bool:
    """Heads are recorded as the full SHA. One recorded short before (an open batch from an older
    version) matches the full SHA it is a prefix of."""
    if not recorded or not head:
        return False
    return recorded == head or head.startswith(recorded) or recorded.startswith(head)


def after_return(events: list[EventRecord]) -> list[EventRecord]:
    """Without what each CR did before its last `order return`: no long gate pass, verdict or
    review carries over a return."""
    last = {e.cr: i for i, e in enumerate(events) if e.kind == "return"}
    return [e for i, e in enumerate(events) if i >= last.get(e.cr, 0)] if last else events


def gate_passed(events: list[EventRecord], head: str | None) -> bool:
    """A long gate passed at a head: the last `gate` invocation at that head passed every command
    it was given. The events of one invocation share a `run`; it stops at its first failure, so
    its last event says. An event with no `run` (an older record) is an invocation by itself."""
    here = [e for e in after_return(events) if e.kind == "gate" and same_head(e.head, head)]
    if not here:
        return False
    run = here[-1].run
    if run is None:
        return bool(here[-1].result == "pass")
    return all(e.result == "pass" for e in here if e.run == run)


class Judged(NamedTuple):
    """A head a long gate pass or a verdict stands at, for a carry: the head, the base it was
    judged on (None when the event recorded none), and the original judged head it chains from."""

    head: str
    base: str | None
    origin: str


def conflict_cut(events: list[EventRecord]) -> int:
    """The index of the CR's last `order return`, or `ship` that resolved a conflict at a head no
    earlier `ship --conflict` had, else -1: what was judged or carried before never carries."""
    cut = -1
    cut_heads: list[str | None] = []
    for i, e in enumerate(events):
        if e.kind == "return":
            cut = i
        elif e.kind == "ship" and e.conflict:
            if not any(same_head(h, e.head) for h in cut_heads):
                cut = i
            cut_heads.append(e.head)
    return cut


def carry_at(
    events: list[EventRecord], head: str | None, key: str | None = None
) -> EventRecord | None:
    """The last `carry` event recorded at a head (with `key`, when given), or None; None as well
    when a `ship --conflict` is at or after it."""
    cut = conflict_cut(events)
    found = None
    for i, e in enumerate(events):
        if e.kind == "carry" and same_head(e.head, head) and (key is None or getattr(e, key)):
            found = e if i > cut else None
    return found


def last_verdict(events: list[EventRecord], head: str | None) -> str | None:
    """The last verdict recorded at a head: it decides; a verdict at another head never counts."""
    mine = after_return(events)
    seen = [e.result for e in mine if e.kind == "verdict" and same_head(e.head, head)]
    return seen[-1] if seen else None


def judged_verdict(events: list[EventRecord]) -> Judged | None:
    """The head of the CR's latest verdict when VERIFIED, or the latest head one was carried to;
    None when a later NOT VERIFIED blocks it, and before the last cut (`conflict_cut`)."""
    events = events[conflict_cut(events) + 1 :]
    for e in reversed(events):
        if e.kind == "carry" and e.head and e.verdict_from:
            return Judged(str(e.head), e.base, str(e.verdict_from))
        if e.kind == "verdict" and e.head:
            ok = last_verdict(events, e.head) == "VERIFIED"
            return Judged(str(e.head), e.base, str(e.head)) if ok else None
    return None


def approved_and_verified(events: list[EventRecord], head: str | None = None) -> bool:
    """One CR's events say that its pushed head (the last `push` or `ship`, else `head`) has a
    VERIFIED verdict, run there or carried, and the Inspector's approval since its last round."""
    pushed = [e.head for e in events if e.kind in {"push", "ship"} and e.head]
    at = pushed[-1] if pushed else head
    last = max((i for i, e in enumerate(events) if e.kind == "round"), default=-1)
    since = events[last + 1 :]
    j = judged_verdict(since)
    if not (j and same_head(j.head, at)):
        return False
    return any(e.kind == "note" and APPROVED.match(str(e.note or "")) for e in since)
