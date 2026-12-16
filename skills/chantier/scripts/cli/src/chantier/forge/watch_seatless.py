"""The seatless watcher, `chantier watch --no-seat`: a watcher of a session that holds no seat
(an isolated Griller's). It takes no seat and writes nothing in `seat.json`. With no server
running at its start it starts one, which follows no seat and is marked as a seatless watcher's,
so a start that holds the seat takes it over; once linked it starts none while a seat of the
surface names a session, and ends when it cannot link then. It never ends on the seat. It tells
only the planning sync's publication lines, the take-over of its server and its own end: no forge
check,
no stack line, no `state:` line."""

from __future__ import annotations

from typing import Any

from chantier.board.restart import SEATED, SEATLESS
from chantier.forge import autostart, lock
from chantier.forge import times as forge_times
from chantier.forge.feed import board_argv
from chantier.forge.watch import END, EVENTS, IDLE, Watch
from chantier.forge.watch_lines import (
    SEATLESS_EVENTS_END,
    SEATLESS_IDLE_END,
    SEATLESS_LINK_ENDS,
    SEATLESS_NO_KEY,
    SEATLESS_NO_LINK,
    SEATLESS_NOT_STARTED,
    SEATLESS_STREAM_TOLD,
    SEATLESS_TOOK_OVER,
    SEATLESS_TYPES,
    Ended,
)
from chantier.forge.watch_seat import seat_named


class SeatlessWatch(Watch):
    """The watcher with no seat: what it starts, what it tells and when it ends are its own."""

    ends = SEATLESS_LINK_ENDS

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.griller = None  # `--no-seat` says what it is, whatever claim its session holds
        self.own = lock.SeatlessLock(self.repo.git_dir, self.project, self.session)

    def _command(self) -> str:
        return autostart.watch_command(self.repo, self.cursor, self.stream, seatless=True)

    def start(self) -> list[str]:
        if self.session == autostart.NONE:
            raise Ended(SEATLESS_NO_KEY.format(project=self.project))
        return super().start()

    # the server

    def starting(self) -> tuple[list[str], str] | None:
        """At its launch, whatever the seat says; once linked, none while a seat names a
        session."""
        if self.linked and seat_named(self.repo):
            return None
        if autostart.other_dev_build(self.repo, self.build) is not None:
            return None
        return board_argv(self.repo, None), SEATLESS_NOT_STARTED

    def register(self, entry: dict[str, Any], key: str) -> None:
        """It registers no seat."""

    def _take_over(self, entry: dict[str, Any], key: str) -> bool:
        return False

    def connect(self, now: float) -> int | None:
        """The link; a take-over of its server (a server a seat holder started in its place)
        told once; waiting for one after a lost link, the time to the end starts."""
        before = self.entry
        started = super().connect(now)
        if self.waiting:
            if self.linked and self.unlinked_since is None:
                self.unlinked_since = now
        elif before.get(SEATLESS) and self.entry.get(SEATED) and self.pid != before.get("pid"):
            self.look.held.append(SEATLESS_TOOK_OVER.format(project=self.project, pid=self.pid))
            self.last_new = self.woke_at = now
        return started

    def _silent(self) -> Ended:
        if not seat_named(self.repo):
            return super()._silent()
        return Ended(SEATLESS_NO_LINK.format(project=self.project, watch=self._command()))

    # what it tells and when it ends

    def _mine(self, new: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [e for e in super()._mine(new) if e.get("type") in SEATLESS_TYPES]

    def _check(self, now: float) -> str | None:
        """Never on the seat, and no batch or stack to look at."""
        return None

    def _wake(self, now: float, started: float) -> str | None:
        since = started if self.told_at is None else self.told_at
        if now - since < self.wake_every:
            return None
        if self.last_new is not None:
            return EVENTS if now - self.last_new >= forge_times.quiet_s() else None
        idle = now - max(started, self.woke_at or started) >= forge_times.idle_end_s()
        return IDLE if idle else None

    def tell(self, now: float) -> list[str]:
        out = self._told()
        texts = {"project": self.project, "n": self.cursor, "watch": self._command()}
        out.append(SEATLESS_STREAM_TOLD.format(**texts))
        self.events, self.last_new, self.told_at = [], None, now
        return out

    def lines(self, reason: str) -> list[str]:
        out = self._told()
        if reason == END and self.end is not None:
            return [*out, self.end.line]
        text = SEATLESS_IDLE_END if reason == IDLE else SEATLESS_EVENTS_END
        return [*out, text.format(project=self.project, watch=self._command())]
