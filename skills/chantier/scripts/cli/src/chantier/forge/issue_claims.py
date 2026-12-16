"""The claim of an issue by its Griller, in `issues.json`'s entries: a session's claim is live
for 24 h after its last answer; an assignment not yet claimed holds for 15 minutes."""

from __future__ import annotations

from typing import Any

from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import issues_file

LIVE_S = 24 * 3600
STARTING_S = 15 * 60
Entry = dict[str, Any]


def entries(record: dict[str, Any] | None) -> dict[str, Entry]:
    """The entries by issue number."""
    return (record or {}).get("issues") or {}


def new_entry() -> Entry:
    return {
        "cr": None,
        "assigned_at": None,
        "session": None,
        "last_at": None,
        "sessions": [],
        "raised": 0,
        "unread_yes": None,
        "warned": None,
        "state_comment": None,
        "synced": None,
    }


def entry_of(record: dict[str, Any] | None, number: str) -> Entry:
    """The issue's entry to change, whole: a new one when it has none."""
    return {**new_entry(), **entries(record).get(number, {})}


def with_entry(record: dict[str, Any] | None, number: str, held: Entry) -> dict[str, Any] | None:
    """The record with this entry; None (nothing written) with no record."""
    if record is None:
        return None
    return {**record, "issues": {**entries(record), number: held}}


def entry(repo: Repo, number: str) -> Entry | None:
    return entries(issues_file.read(repo)[0]).get(number)


def within(stamp: str | None, seconds: int) -> bool:
    """Whether the stamp is less than `seconds` old; no stamp, or one that does not read, is
    not."""
    try:
        return bool(stamp) and clock.seconds_until(clock.after(seconds, stamp)) > 0
    except ValueError:
        return False


def live(held: Entry) -> bool:
    """Whether a session holds the issue now."""
    return bool(held.get("session")) and within(held.get("last_at"), LIVE_S)


def starting(held: Entry) -> bool:
    """Whether an assignment under 15 minutes old has no claim yet."""
    assigned = held.get("assigned_at")
    return within(assigned, STARTING_S) and (held.get("last_at") or "") < str(assigned)


def claimed(repo: Repo, session: str) -> list[str]:
    """The numbers of the issues this session holds now."""
    found = entries(issues_file.read(repo)[0])
    return [n for n, held in found.items() if live(held) and held.get("session") == session]


def past(repo: Repo, session: str) -> str | None:
    """The number of an issue this session held and holds no more, live or not: a claim of its
    own that went stale first, else the last one it was a Griller of."""
    found = entries(issues_file.read(repo)[0])
    mine = {
        n: held
        for n, held in found.items()
        if held.get("session") == session
        or any(s.get("key") == session for s in held.get("sessions") or [])
    }
    return max(
        mine,
        key=lambda n: (mine[n].get("session") == session, mine[n].get("last_at") or ""),
        default=None,
    )
