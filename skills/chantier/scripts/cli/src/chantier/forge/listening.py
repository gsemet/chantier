"""Whether the project listens to the owner's `/chantier` comments, since when (`on_at`) and the
start of the last successful read (`read_at`), in `issues.json` (`issues_file.py`).
`chantier issues on|off` writes it, the forge reader moves `read_at` only. Absent or unreadable is
off."""

from __future__ import annotations

from typing import Any, NamedTuple

from chantier.core.repo import Repo
from chantier.forge import issues_file

FILE = issues_file.FILE


class Listening(NamedTuple):
    listening: bool
    on_at: str
    read_at: str


def of(record: dict[str, Any]) -> Listening:
    return Listening(record["listening"], record["on_at"], record["read_at"])


def read(repo: Repo) -> tuple[Listening | None, str | None]:
    """The record (None when absent or unreadable) and why it is unreadable, if it is."""
    record, unreadable = issues_file.read(repo)
    return (None if record is None else of(record)), unreadable


def listening(repo: Repo) -> bool:
    record, _ = read(repo)
    return record is not None and record.listening


def write(repo: Repo, record: Listening) -> None:
    """Set the listening, the issues' entries kept."""
    issues_file.update(repo, lambda held: {**(held or {}), **record._asdict()})


def turn_on(repo: Repo, now: str) -> None:
    """Listening from `now`, unless it already listens."""

    def change(held: dict[str, Any] | None) -> dict[str, Any] | None:
        if held is not None and held["listening"]:
            return None
        return {**(held or {}), **Listening(True, now, now)._asdict()}

    issues_file.update(repo, change)


def turn_off(repo: Repo, now: str) -> None:
    """Not listening. An unreadable file reads as off and is written whole again."""

    def change(held: dict[str, Any] | None) -> dict[str, Any] | None:
        if held is not None:
            return {**held, "listening": False} if held["listening"] else None
        unreadable = issues_file.read(repo)[1]
        return Listening(False, now, now)._asdict() if unreadable else None

    issues_file.update(repo, change)


def advance(repo: Repo, on_at: str, read_at: str) -> None:
    """Move `read_at` to the start of a successful read, unless the listening was turned off or
    on again since that read began."""

    def change(held: dict[str, Any] | None) -> dict[str, Any] | None:
        if held is None or not held["listening"] or held["on_at"] != on_at:
            return None
        return {**held, "read_at": read_at}

    issues_file.update(repo, change)
