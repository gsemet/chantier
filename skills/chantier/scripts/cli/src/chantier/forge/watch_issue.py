"""The issue Griller's watcher, the third kind (`watch.py`): a run by a session that holds, or
held, a claim in `issues.json`. It reads only the `/chantier` comments addressed to it, starts no
server, never ends on the seat, has no idle end and no net, and ends with its claim: another
session's or none, or 24 h without an answer. It writes nothing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.forge import autostart, issue_claims, issues_file
from chantier.forge.watch_lines import Ended

NO_SERVER = (
    "watch: issue #{number}: no board running; the Chief of Staff's watcher starts it: run this "
    "watcher again in 5 minutes"
)
NOT_YOURS = "watch: issue #{number}: not your claim any more: end"
STALE = (
    "watch: issue #{number}: no /chantier comment for 24 h: chantier issues release {number}, "
    "then end"
)
AGAIN = (
    "watch: issue #{number} still listened to: for the issue Griller, start again in the "
    "background now: {watch}"
)


@dataclass
class Griller:
    """The session's claim: the issue's number and the session that holds it."""

    number: str
    session: str

    @classmethod
    def of(cls, repo: Repo, session: str) -> Griller | None:
        """This session's watcher is a Griller's when it holds a live claim now, or held one and
        is not the seat's: restarted after its claim went, it prints its end line."""
        if held := issue_claims.claimed(repo, session):
            return cls(held[0], session)
        number = None if session == autostart.NONE else issue_claims.past(repo, session)
        return cls(number, session) if number and not _seated(repo) else None

    def own(self, lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The comments addressed to this session; the other lines only move its cursor."""
        mine = f"session:{self.session}"
        return [
            e
            for e in lines
            if e.get("type") == "issue-comment@1" and mine in (e.get("audience") or [])
        ]

    def end(self, repo: Repo) -> Ended | None:
        """The line it ends with once its claim is gone or 24 h old; an `issues.json` it cannot
        read keeps it up."""
        record, unreadable = issues_file.read(repo)
        if unreadable:
            return None
        held = issue_claims.entries(record).get(self.number, {})
        if held.get("session") != self.session:
            return Ended(NOT_YOURS.format(number=self.number), 0)
        if not issue_claims.live(held):
            return Ended(STALE.format(number=self.number), 0)
        return None

    def no_server(self) -> Ended:
        return Ended(NO_SERVER.format(number=self.number))

    def again(self, watch: str) -> str:
        return AGAIN.format(number=self.number, watch=watch)


def _seated(repo: Repo) -> bool:
    """Whether this session holds the seat; a seat that cannot be read counts as its own."""
    try:
        seat = read_seat(repo)
    except (ChantierError, OSError, ValueError):
        return True
    return seat is not None and autostart.holds_seat(seat.transcript)
