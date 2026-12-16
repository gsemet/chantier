"""The published model of the `surface-slot@1` line and its text (see `schemas.py`): a surface
slot freed in one project and reserved for another, whose Foreman's watcher it wakes. The
reservation's own record is `core/surface_slots.py`'s; its duplicate key is the batch, the CR and
the time the reservation ends."""

from __future__ import annotations

from typing import Any

from pydantic import ConfigDict, Field

from chantier.core import clock
from chantier.forge.schemas_base import CrId, Payload


class SurfaceSlot1(Payload):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, populate_by_name=True)

    project: str
    batch: str
    cr: CrId
    until: str
    from_: str = Field(alias="from")


def surface_slot_text(e: dict[str, Any]) -> str:
    """The line a `surface-slot@1` event is told by: the free slot, for whom, until when."""
    return (
        f"surface slot free for {e.get('project')}: take {e.get('cr')} before "
        f"{clock.local_hhmm(e.get('until'))} (freed by {e.get('from')}); after that it goes to "
        "the first take the ranking allows"
    )
