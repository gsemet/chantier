"""The surface watch, `chantier watch --surface`: the Chief of Staff's. It reads what the Board
serves for "All projects" and tells the important events of every project, each occurrence once:
a block, a question, a merge to make, the end of a batch, a budget exceeded and an ask that needs
the user. It holds no seat, stops no other watcher, and starts a Board only on the user's yes
(`--start-board`). Else it is the seatless watcher: it registers nothing and never ends on a
seat. After a relayed go (`--await-batch`) it counts work as open until what that project runs
changes (a batch opens where none ran, or the running one stops), for `AWAIT_BATCH_S` at most."""

from __future__ import annotations

import time
from typing import Any

from chantier.board import address, surface_events, surface_links
from chantier.clients.tui.link import Event, Link
from chantier.forge import autostart, lock
from chantier.forge import times as forge_times
from chantier.forge.feed import CLIENT, Board, Feed, Got, LinkFeed
from chantier.forge.surface_told import Awaited, Told
from chantier.forge.watch import END, EVENTS, IDLE, Watch
from chantier.forge.watch_lines import (
    SURFACE_AWAITED,
    SURFACE_EVENTS_END,
    SURFACE_IDLE_END,
    SURFACE_LINK_ENDS,
    SURFACE_NO_BOARD,
    SURFACE_NO_KEY,
    SURFACE_NO_LINK,
    SURFACE_NOT_STARTED,
    SURFACE_START,
    SURFACE_STREAM_TOLD,
    SURFACE_STREAM_WAKE,
    SURFACE_WAKE_END,
    Ended,
)
from chantier.forge.watch_reads import Rules
from chantier.forge.watch_seat import seat_named
from chantier.forge.watch_seatless import SeatlessWatch
from chantier.plugin_files import cli_command

TOPIC = "board"  # the Board's "All projects" data
WAKE = "wake"  # nothing new, work still open: the session looks again


class SurfaceBoard(Board):
    """The same Board, its link watching the data of every project."""

    def link(self, entry: dict[str, Any], key: str, project: str, after: int) -> Feed:
        base = address.loopback_base(str(entry["host"]), int(entry["port"]))
        link = Link(base, key)
        link.client = CLIENT
        return LinkFeed(link, project, after, topic=(TOPIC, {}))


def _open(line: dict[str, Any]) -> bool:
    """Work left open: a batch that runs, a paused one with an open PR, or a due ask unread whose
    subject is not over."""
    state = (line.get("batch") or {}).get("state")
    if state == "running" or (state == "paused" and line.get("open_prs")):
        return True
    events = line.get("surface_events") or []
    asks = (e for e in events if e["kind"] == surface_events.ASK)
    return any(not (e.get("read") or e.get("over")) for e in asks)


class SurfaceWatch(SeatlessWatch):
    ends = SURFACE_LINK_ENDS
    wall = staticmethod(time.time)  # an awaited batch's time outlives the process

    def __init__(
        self,
        repo: Any,
        rules: Rules | None = None,
        board: Board | None = None,
        start_board: bool = False,
        await_batch: tuple[str, str | None] | None = None,
    ) -> None:
        """`await_batch`: the project a go was relayed to, and the batch it runs now."""
        super().__init__(repo, 0, rules=rules, board=board or SurfaceBoard())
        self.may_start = start_board
        self.await_batch = await_batch
        self.lines_seen: list[dict[str, Any]] = []
        self.foreman = None
        self.project = "the planning surface"
        self.own = lock.SurfaceLock(repo.git_dir, self.session)
        folder = lock.surface_watch_folder(repo.git_dir)
        self.memory = Told(folder / f"{self.session}.json")
        self.awaited = Awaited(folder / f"{self.session}.await.json")
        self.pending: list[str] = []
        self.open: bool | None = None  # work left open, unknown until the Board's data comes

    def _cli(self) -> str:
        return cli_command(self.repo, surface=True)

    def _command(self) -> str:
        return autostart.surface_watch_command(self.repo, self.stream, self.may_start)

    def _texts(self) -> dict[str, str]:
        return {"project": self.project, "cli": self._cli(), "watch": self._command()}

    def starting(self) -> tuple[list[str], str] | None:
        plan = super().starting() if self.may_start else None
        return (plan[0], SURFACE_NOT_STARTED) if plan else None

    def start(self) -> list[str]:
        if self.session == autostart.NONE:
            raise Ended(SURFACE_NO_KEY.format(cli=self._cli()), 0)
        if self.await_batch:
            project, running = self.await_batch
            self.awaited.add(project, running, self.wall() + forge_times.AWAIT_BATCH_S)
        if not self.own.acquire() and self.await_batch:  # one runs: it reads what is awaited
            raise Ended(SURFACE_AWAITED.format(project=self.await_batch[0]), 0)
        if not self.may_start and self.board.recorded(self.repo.git_dir) is None:
            yes = autostart.surface_watch_command(self.repo, self.stream, True)
            raise Ended(SURFACE_NO_BOARD.format(watch=yes, cli=self._cli()), 0)
        pid = self.connect(self.board.clock())
        line = SURFACE_START
        if pid is not None:
            line += f"; started the board (PID {pid})"
        if self.waiting:
            line += "; no Board started: a chantier dev session's build serves the surface"
        else:
            line += f"; All projects: {surface_links.all_projects(self._base())}"
        if self.note:
            line += f"; configuration: {self.note}"
        return [line]

    def connect(self, now: float) -> int | None:
        """Its own lines are no event: a take-over of the server waits for the next block."""
        woke = self.last_new, self.woke_at
        started = super().connect(now)
        self.last_new, self.woke_at = woke
        return started

    def _base(self) -> str:
        return surface_links.base_of(self.entry)

    # what comes

    def _take(self, item: Got, now: float) -> None:
        if isinstance(item, Event) and item.topic == TOPIC:
            self._data(item.data, now)
        else:
            super()._take(item, now)

    def _data(self, data: dict[str, Any], now: float) -> None:
        lines = data.get("projects")
        if lines is None:
            return
        self.lines_seen = lines
        self.open = any(_open(line) for line in lines)
        self._awaiting()  # a batch that opened is awaited no more, even while other work is open
        if new := self.memory.news(lines, self._base()):
            self.pending += new
            self.last_new = self.woke_at = now
        elif not self.pending:
            self.memory.save()

    def _silent(self) -> Ended:
        """Never the seatless watcher's end, whose words are an isolated Griller's."""
        if not seat_named(self.repo):
            return Watch._silent(self)
        return Ended(SURFACE_NO_LINK.format(watch=self._command()))

    # what it tells and when it ends

    def _awaiting(self) -> bool:
        return self.awaited.pending(self.lines_seen, self.wall())

    def _nothing_open(self) -> bool:
        """No work left open, and no batch of a relayed go to wait for."""
        return self.open is False and not self._awaiting()

    def _wake(self, now: float, started: float) -> str | None:
        since = started if self.told_at is None else self.told_at
        if now - since < self.wake_every:
            return None
        if self.pending:
            if self.last_new is not None and now - self.last_new < forge_times.quiet_s():
                return None
            return IDLE if self._nothing_open() else EVENTS
        return self._nothing_new(now, started, since)

    def _nothing_new(self, now: float, started: float, since: float) -> str | None:
        """Nothing to tell: the end once no work is left open, else the 10 minute wake."""
        if self.open is None:  # no data yet: a dev session's build may serve the surface
            return IDLE if now - started >= forge_times.idle_end_s() else None
        if self._nothing_open():
            return IDLE
        if now - since < forge_times.SURFACE_WAKE_S:
            return None
        return EVENTS if self.stream else WAKE

    def _told(self) -> list[str]:
        out = [*self.pending, *self.look.take()]
        if self.pending:
            self.pending = []
            self.memory.save()
        return out

    def tell(self, now: float) -> list[str]:
        told = self._told()
        line = SURFACE_STREAM_TOLD if told else SURFACE_STREAM_WAKE
        out = [*told, line.format(watch=self._command())]
        self.last_new, self.told_at = None, now
        return out

    def lines(self, reason: str) -> list[str]:
        out = self._told()
        if reason == END and self.end is not None:
            return [*out, self.end.line]
        ends = {IDLE: SURFACE_IDLE_END, WAKE: SURFACE_WAKE_END}
        return [*out, ends.get(reason, SURFACE_EVENTS_END).format(watch=self._command())]
