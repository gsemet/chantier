"""The host each steering stint of a batch ran on, from its claims."""

from __future__ import annotations

from chantier.core.records import BatchRecord


def claim_host(d: BatchRecord, transcript: str) -> str:
    """The host a steering transcript is read on: its claim's (the last that names one), else the
    batch's."""
    held = (c.host for c in reversed(d.foreman_claims) if c.transcript == transcript and c.host)
    return next(held, d.host)


def stint_hosts(d: BatchRecord) -> set[str]:
    """The hosts the batch's steering stints ran on; with no claim, the batch's."""
    return {c.host or d.host for c in d.foreman_claims} or {d.host}
