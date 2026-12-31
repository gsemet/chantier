"""The steering role in a record: its old id, and a batch no session ever steered, whose
steering cost is none, never $0.00."""

from __future__ import annotations

from chantier.core.records import BatchRecord

NO_SESSION = "none: no session steered it"

# History: a record made before the rename names the steering role by its old id. It is read,
# never rewritten, and shown as the new one.
OLD_STEERING = "chief-of-staff"
STEERING_TYPES = ("site-manager", OLD_STEERING)


def shown_actor(actor: str) -> str:
    """An event's `actor` as shown."""
    return "site-manager" if actor == OLD_STEERING else actor


def never_steered(d: BatchRecord) -> bool:
    """A batch that held no CR and that no steering session ever claimed (no Foreman transcript
    recorded)."""
    return not d.crs and not (d.foreman_transcripts or d.foreman_transcript)
