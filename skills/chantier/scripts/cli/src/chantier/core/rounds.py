"""A CR's rounds: the batch's ordinary ones, the two escalated ones past them, the user's grant."""

from __future__ import annotations

from chantier.core.records import BatchRecord, BatchSettings, CrEntry

ESCALATED_ROUNDS = 2  # past `max_rounds`, on the escalation model, with no order


def max_rounds(d: BatchRecord) -> int:
    """The batch's rounds on the ordinary model."""
    return (d.settings or BatchSettings()).max_rounds


def rounds_cap(d: BatchRecord, granted: int | None = None) -> int:
    """The rounds a CR may have: `max_rounds` and the two after it, or the user's `order rounds`
    value when higher."""
    return max(max_rounds(d) + ESCALATED_ROUNDS, granted or 0)


def round_limit(d: BatchRecord, c: CrEntry) -> int:
    return rounds_cap(d, c.rounds)
