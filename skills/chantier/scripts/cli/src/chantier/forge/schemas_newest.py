"""The `newest@1` journal type: a `newest-<family>` entry starts on a newer model
(`playbook/newest.py` writes it) and the line it is told by."""

from __future__ import annotations

from typing import Any

from chantier.forge.schemas_base import Payload
from chantier.playbook.models import HOST_NAMES


class Newest1(Payload):
    host: str
    family: str
    old: str | None
    new: str
    role: str
    generic: bool
    wakes: bool


def untold(e: dict[str, Any]) -> bool:
    """A family's first record (`wakes` false): the journal keeps it and no reader tells it. The
    two ways a line reaches one ask this: the `events` topic and `journal.for_subscription`."""
    return e.get("type") == "newest@1" and e.get("wakes") is False


def newest_text(e: dict[str, Any]) -> str:
    host = HOST_NAMES.get(e.get("host", ""), e.get("host"))
    generic = (
        "; the role now starts as a generic agent, with every tool" if e.get("generic") else ""
    )
    return (
        f"newer model in use: Newest {str(e.get('family')).capitalize()} {e.get('old')} -> "
        f"{e.get('new')} ({host}, {e.get('role')}){generic}; "
        "for the Chief of Staff: tell the user, act on nothing"
    )
