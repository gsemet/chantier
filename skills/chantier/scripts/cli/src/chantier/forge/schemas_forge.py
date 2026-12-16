"""The published model of the forge reader's `pr-conflicting@1` line and its text (see
`schemas.py`):
an open or draft PR of the followed batch, of a CR not ended, that the forge shows in conflict
with its base at `head` (`batch_prs.events_of`). Its duplicate key is the PR and its head."""

from __future__ import annotations

from typing import Any

from chantier.forge.schemas_base import SHA_SHOWN, CrId, Payload, Sha


class PrConflicting1(Payload):
    batch: str
    cr: CrId
    pr: str
    head: Sha


def conflict_text(e: dict[str, Any]) -> str:
    """The line a `pr-conflicting@1` event is told by: the forge shows the PR in conflict with
    its base at a head."""
    return (
        f"forge saw conflict: {e.get('cr')} {e.get('pr')} at {str(e.get('head'))[:SHA_SHOWN]}, "
        "in conflict with its base; for the steering session: have the CR's Driver rebase it "
        "(help wakes-forge), record nothing"
    )


def conflict_event(batch: str, cr: str, pr: str, head: str) -> dict[str, Any]:
    """The `pr-conflicting@1` event of a PR the forge shows in conflict with its base at `head`."""
    return {"type": "pr-conflicting@1", "batch": batch, "cr": cr, "pr": pr, "head": head}
