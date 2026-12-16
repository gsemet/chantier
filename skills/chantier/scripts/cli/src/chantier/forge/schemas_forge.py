"""The published models of the forge reader's `pr-conflicting@1` and `wait-cleared@1` lines and
their texts (see `schemas.py`). `pr-conflicting@1`:
an open or draft PR of the followed batch, of a CR not ended, that the forge shows in conflict
with its base at `head` (`batch_prs.events_of`). Its duplicate key is the PR and its head."""

from __future__ import annotations

import re
from typing import Any

from chantier.forge.schemas_base import SHA_SHOWN, CrId, Payload, Sha, WaitId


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


class WaitCleared1(Payload):
    batch: str
    cr: CrId
    wait: WaitId
    wait_type: str
    ref: str
    seen_at: str


def wait_cleared_text(e: dict[str, Any]) -> str:
    """The line a `wait-cleared@1` event is told by: the forge shows a wait met."""
    ref = str(e.get("ref"))
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", ref):
        ref = ref[:SHA_SHOWN]
    return (
        f"forge saw {e.get('wait_type')} met: {e.get('cr')} {e.get('wait')} ({ref}); "
        f"for the steering session: wait {e.get('cr')} clear {e.get('wait')} --epoch <n>, "
        "then take it back"
    )
