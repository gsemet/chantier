"""A lease as one line, with what a Driver's machine elsewhere last said of its long gate."""

from __future__ import annotations

from chantier.core import leases
from chantier.core.clock import hm, seconds_until
from chantier.core.places import gate_there
from chantier.core.records import BatchRecord, Lease
from chantier.core.repo import Repo


def lease_line(repo: Repo, d: BatchRecord, unit: str, lease: Lease | None) -> str:
    """The lease's line, as `lease <unit>` prints it; of a CR held elsewhere, with the time left
    and its gate there."""
    if lease is None:
        return f"{unit}: no lease"
    live = leases.liveness(repo, unit, lease)
    head = f"lease {lease.n} of {unit}: "
    if lease.suspended:
        return f"{head}suspended since {hm(lease.suspended)} (handover {lease.suspended_by})"
    if live.state == leases.ENDED and lease.ended:
        return f"{head}ended at {hm(lease.ended)}"
    if live.state == leases.NOT_CONFIRMED:
        ago = leases.minutes_ago(lease.expires)
        return f"{head}not confirmed since {hm(lease.expires)} ({ago} min ago)"
    c = next((x for x in d.crs if x.id == unit and x.environment), None)
    text = f"{head}live until {leases.hms(lease.expires)}"
    if c is not None:  # its Driver reads the Board's clock, not its own
        text += f", {max(0, int(seconds_until(lease.expires) // 60))} min left"
    text += f" (renewed {leases.hms(lease.renewed)})"
    if gate := live.gate or (gate_there(c) if c is not None else None):
        text += f", {gate}"
    return text
