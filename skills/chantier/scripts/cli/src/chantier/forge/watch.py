"""`chantier watch`: wait for the events of this project, with a running, a paused or no batch.

It reads no journal file and no forge: it subscribes to the Chantier Board's `events` topic for
its project from its cursor (`feed.py`), and reads the lines for it only (its audience holds
`project`, its own `session:<key>` or a `--for` value); the others only move its cursor. With no
server running it starts one, detached, when the project's seat is this session's. It tells the
events it gathered once `quiet_s()` has passed with no newer one that wakes, and no sooner than
`events.wake_every` after its start or last telling: plain, it then ends; with `--stream` (the form
printed on Claude Code, run through `Monitor`; the commands it prints keep it on any host) it prints
them with one `still watching` line and runs on. It ends when the seat is another session's, or,
while no batch is in flight (`batch_prs.followed_batch`), `idle_end_s()` (2 h) after the latest of
its start, its last waking line and the last moment it saw a batch in flight; the Site Manager's
watcher has no such end while the project listens to issues (`issues.json`). The Site
Manager's watcher also tells a stack left overdue, once per CR and run, and a slot left idle,
once per episode and run (`watch_stack.py`).

A watch run by the session that the running or paused batch records as its Foreman is the
Foreman's watcher (`watch_reads.foreman_end`): it reads only that batch's merge, red-CI, conflict,
wait-met and message lines, starts no server and never ends on the seat. A watch run by a session
that holds, or held, a claim on an issue is that issue Griller's watcher (`watch_issue.py`): it
reads only the comments addressed to it, starts no server, never ends on the seat or after 2 h,
and ends with its claim. `--once --after SEQ` is
the pull path: it prints the journal's lines past SEQ, takes no lock, reaches no server, starts
nothing.

At each telling, the steering session's watcher prints its batch's `state:` line just before its
last line (`watch_reads.steering_state`).

Its net (`watch_net.py`): at its `IDLE` end, and, while the forge reader is idle or its read of
the project
absent or stale, at a `--stream` telling or an `events.wake_every` wake, it asks the server for one
`prs.get` read and prints a merge it shows that the record does not hold, or why it could not ask
(a plain watcher holds them for its end). It drops that why line when, read just after the failed
check, the seat is another session's (the board may have stopped for that move); the Foreman's
watcher keeps it. A record it cannot read keeps it up, as a batch would."""

from __future__ import annotations

import contextlib
from typing import Any

from chantier import __version__
from chantier.board.projects import project_name
from chantier.board.restart import TOOK_OVER
from chantier.board.seats import SEAT_CHECK_S
from chantier.clients.tui.link import KEY, Event, Linked, Refusal, Refused
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.forge import arrival_mark, autostart, journal, lock, state
from chantier.forge import times as forge_times
from chantier.forge import watch_confirm as confirm
from chantier.forge.feed import Board, Feed, Got, passed_on
from chantier.forge.lines import foreign_build_clause
from chantier.forge.watch_issue import Griller
from chantier.forge.watch_lines import (
    EVENTS_END,
    FOREMAN_EVENTS_END,
    FOREMAN_IDLE_END,
    FOREMAN_NO_SERVER,
    IDLE_END,
    LINK_ENDS,
    NO_BOARD,
    OTHER_VERSION,
    SEAT_LINE,
    STREAM_TOLD,
    Ended,
    told,
)
from chantier.forge.watch_net import Net
from chantier.forge.watch_reads import (
    Rules,
    foreman_end,
    open_batch,
    own_lines,
    seat_moved,
    steering_state,
    subscription,
)
from chantier.forge.watch_seat import Plan, plan_start, register_seat, start_board, taken_over
from chantier.forge.watch_stack import Look
from chantier.plugin_files import cli_command

EVENTS, SEAT, IDLE, END = "events", "seat", "idle", "end"
SILENT_S = 20.0  # a recorded board links within this, else it holds the surface and is silent
RETRY_S = 5.0  # a lost link is tried again this often


class Watch:
    """One watcher: its lock, its link to the board (started when none runs and the seat is this
    session's), the lines for it past its cursor. `poll(now)` takes the monotonic time and reads
    what the link delivered since the last call, so a test drives it with no sleep, `Board`
    replaced by a fake."""

    ends = LINK_ENDS  # its last line on a server it cannot use

    def __init__(
        self,
        repo: Repo,
        cursor: int,
        version: str = __version__,
        rules: Rules | None = None,
        board: Board | None = None,
    ) -> None:
        self.repo, self.cursor, self.version = repo, cursor, version
        self.build = state.build_source()  # the build this watcher would start a board of
        self.waiting = False  # no board started: a chantier dev session's build serves the surface
        self.linked = False  # the recorded server has answered a link of this run
        self.took_over: int | None = None  # the seatless watcher's server it stopped: its PID
        rules = rules or Rules()
        self.wake_every, self.note, self.stream = rules.wake_every, rules.note, rules.stream
        self.board = board or Board()
        self.started: float | None = None
        self.told_at: float | None = None  # the last block told (`--stream`)
        self.woke_at: float | None = None  # the last new line for it that wakes, kept when told
        self.look = Look()  # the batch in flight, and the stack overdue lines it holds
        self.project = project_name(repo)
        self.session = autostart.session_key()
        self.own: lock.Own = lock.WatcherLock(repo.git_dir, self.project, self.session)
        self.subscribed = subscription(self.session, rules.audiences)
        d = autostart.foreman_batch(repo)  # the batch that records this session as its Foreman
        self.foreman = d.id if d is not None else None
        self.griller = None if self.foreman else Griller.of(repo, self.session)
        self.events: list[dict[str, Any]] = []
        self.last_new: float | None = None
        self.seat_at: float | None = None
        self.feed: Feed | None = None
        self.entry: dict[str, Any] = {}
        self.lost_at: float | None = None
        self.unlinked_since: float | None = None  # links opened, none answered by the server
        self.key, self.pid = "", None  # the recorded server this link is for: its key and PID
        self.stray: int | None = None  # the PID of another process that answered the link
        self.checked_at: float | None = None  # the last look at the record, while linked
        self.end: Ended | None = None
        self.net = Net()

    def _command(self) -> str:
        """The command that starts this watcher again from its cursor, in the form it runs."""
        return autostart.watch_command(self.repo, self.cursor, self.stream)

    def _texts(self) -> dict[str, str]:
        return {
            "project": self.project,
            "cli": cli_command(self.repo),
            "watch": self._command(),
        }

    def _where(self) -> dict[str, str]:
        return confirm.where_texts(self.entry, self._texts())

    # the board

    def starting(self) -> Plan | None:
        """With no server running: the board to start for this session's seat (`plan_start`)."""
        return plan_start(self.repo, self.session, self.build, self._texts())

    def register(self, entry: dict[str, Any], key: str) -> None:
        """On a board already running: this session's seat registered, so it follows it too; not
        the Foreman's nor an issue Griller's."""
        if self.foreman is None and self.griller is None:
            register_seat(self.repo, self.board, self.session, (entry, key))

    def _take_over(self, entry: dict[str, Any], key: str) -> bool:
        """A seatless watcher's server, which a watcher that holds the seat replaces with its own
        (never the Foreman's nor an issue Griller's): True once that server has ended."""
        if self.foreman is not None or self.griller is not None:
            return False
        ended, self.took_over = taken_over(self.repo, self.board, self.session, entry, key)
        return ended

    def connect(self, now: float) -> int | None:
        """The link to the recorded board, or to the one it starts: the started board's PID (its
        own process, from its entry), else None."""
        if self.griller is not None and (gone := self.griller.end(self.repo)) is not None:
            raise gone  # a claim already gone says so, board or not
        found = self.board.recorded(self.repo.git_dir)
        started = None
        self.waiting = False
        if found is not None and self._take_over(*found):  # its seatless server has ended
            found = self.board.recorded(self.repo.git_dir)
        if found is None and self.foreman is not None:  # the seat is not its: it starts none
            raise Ended(FOREMAN_NO_SERVER.format(project=self.project))
        if found is None and self.griller is not None:
            raise self.griller.no_server()
        if found is None:
            if (plan := self.starting()) is None:  # no board: tried again as a lost link is
                self.waiting, self.lost_at = True, now
                return None
            spawned, found = start_board(self.repo, self.board, plan, self._texts(), self.ends)
            started = int(found[0]["pid"])
            if not confirm.started_by(started, spawned):
                started = None  # another start won the surface: this one joins its board
            self.unlinked_since = None
        else:
            self.register(*found)
        self.entry, self.key, self.pid = found[0], found[1], found[0].get("pid")
        self.checked_at = now
        self.feed = self.board.link(found[0], found[1], self.project, self.cursor)
        self.lost_at = None
        if self.unlinked_since is None:
            self.unlinked_since = now
        return started

    def start(self) -> list[str]:
        """Its lock, the link, then the start line and the board's lines to pass on. Raises
        `Ended` when it cannot link."""
        self.own.acquire()
        pid = self.connect(self.board.clock())
        line = f"watch: {self.project} from cursor {self.cursor} for {', '.join(self.subscribed)}"
        if pid is not None:
            line += f"; started the board (PID {pid})"
        if self.took_over is not None:
            line += TOOK_OVER.format(pid=self.took_over)
        if self.waiting:
            line += NO_BOARD
        if other := autostart.board_clause(self.repo, self.version):
            line += OTHER_VERSION.format(version=other)
        elif foreign := foreign_build_clause(self.repo, self.version):
            line += f"; {foreign}"
        if self.note:
            line += f"; configuration: {self.note}"
        return [line, *([] if self.waiting else passed_on(self.repo, self.entry, pid is not None))]

    # what comes

    def _take(self, item: Got, now: float) -> None:
        if isinstance(item, Refusal):
            text = self.ends["key" if item.kind == KEY else "refused"]
            raise Ended(text.format(**self._where(), sentence=item.sentence))
        if isinstance(item, Refused):
            error = f"{item.status} {item.error}"
            raise Ended(self.ends["not_served"].format(**self._where(), error=error))
        if isinstance(item, Linked):
            if item.transport is not None:
                answered = confirm.answering_pid(self.board, self.entry, self.key, item)
                self.stray = confirm.other_than_recorded(
                    self.board, self.repo.git_dir, answered, self.pid
                )
                if self.stray is None:
                    self.unlinked_since, self.linked = None, True
                elif (
                    self.feed is not None
                ):  # not the server that holds the forge reader: not linked
                    self.feed.close()
                    self.feed, self.lost_at = None, now
            elif self.feed is not None:
                self.feed.close()
                self.feed, self.lost_at = None, now
            return
        if isinstance(item, Event) and item.topic == "events":
            self._lines(item.data.get("lines") or [], now)

    def _lines(self, lines: list[Any], now: float) -> None:
        new = sorted(
            (
                e
                for e in lines
                if isinstance(e, dict) and type(e.get("seq")) is int and e["seq"] > self.cursor
            ),
            key=lambda e: int(e["seq"]),
        )
        if not new:
            return
        mine = self._mine(new)
        self.events += mine
        self.net.saw(mine)
        self.cursor = int(new[-1]["seq"])  # a line for others is passed, never printed
        if any(journal.waking(e) for e in mine):
            self.last_new = self.woke_at = now

    def _mine(self, new: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The lines of `new` it tells (`own_lines`); an issue Griller's, only its comments."""
        mine = own_lines(new, self.subscribed, self.foreman)
        return mine if self.griller is None else self.griller.own(mine)

    def _silent(self) -> Ended:
        """The end of a watcher whose recorded server answered no link in `SILENT_S`."""
        return confirm.silent_end(self.ends, self._where(), self.entry, (self.stray, self.pid))

    def _link(self, now: float) -> None:
        if self.feed is None and (self.lost_at is None or now - self.lost_at >= RETRY_S):
            self.connect(now)
        for item in self.feed.drain() if self.feed is not None else []:
            self._take(item, now)
            if self.feed is None:  # lost, or not the recorded server: what follows is dropped
                break
        if self.feed is not None and now - (self.checked_at or 0.0) >= RETRY_S:
            self.checked_at = now
            if confirm.moved(self.board, self.repo.git_dir, self.pid):  # a restart: link again
                self.feed.close()
                self.feed = None
                self.connect(now)
        if self.unlinked_since is not None and now - self.unlinked_since >= SILENT_S:
            raise self._silent()

    def poll(self, now: float) -> str | None:
        """One look: its lock, what the link delivered, the link again once lost. The reason this
        watcher ends or tells (`events`, `seat`, `idle` or `end`), else None; with `--stream`,
        `events` is a block to tell (`tell`), and the watcher runs on."""
        self.own.acquire()
        if self.started is None:
            self.started = now
        try:
            self._link(now)
        except Ended as e:
            self.end = e
            return END
        return self._check(now) or self._wake(now, self.started)

    def _check(self, now: float) -> str | None:
        """Every `SEAT_CHECK_S`, the Foreman's batch or the seat; and the batch's stack."""
        if self.seat_at is None or now - self.seat_at >= SEAT_CHECK_S:
            self.seat_at = now
            if self.griller is not None:  # never on the seat: on its claim
                self.end = self.griller.end(self.repo)
            elif self.foreman is not None:  # never on the seat: on its batch's record
                self.end = foreman_end(self.repo, self.foreman, self.session)
            elif seat_moved(self.repo, self.session):
                return SEAT
            if self.end is not None:
                return END
        if self.griller is None and self.look.read(self.repo, now, self.foreman is None):
            self.last_new = self.woke_at = now
        return None

    def _wake(self, now: float, started: float) -> str | None:
        """Past `events.wake_every`: the events to tell, the idle end, else a wake, where the net
        may ask (a block to tell with `--stream` when it found something)."""
        since = started if self.told_at is None else self.told_at
        if now - since < self.wake_every:
            return None
        if self.last_new is not None and now - self.last_new >= forge_times.quiet_s():
            return EVENTS
        if self.griller is not None:  # no idle end, no net
            return None
        if self.look.idle(now, started, self.last_new, self.woke_at):
            return IDLE
        if self.net.due(self.board, self.repo, now, self.wake_every, started):  # a wake: the net
            self._ask(now)
        return EVENTS if self.stream and self.net.waiting() else None

    def _ask(self, now: float) -> None:
        """One check of the net. Its `not made` line is dropped when the seat, read after the
        failure, is another session's: a board stops for a seat move only once `seat.json` has
        changed. A line held from an earlier check stays."""
        held = self.net.failed
        self.net.ask(self.board, self.repo, self.project, now)
        if self.net.failed and self.foreman is None and seat_moved(self.repo, self.session):
            self.net.failed = held

    def _told(self) -> list[str]:
        out = [*(told(e) for e in self.events), *self.look.take()]
        with contextlib.suppress(OSError, ChantierError):
            arrival_mark.tell_arrivals(self.repo, self.events)
        return out

    def _name(self) -> str:
        return open_batch(self.repo) or f"{self.project} (no batch)"

    def tell(self, now: float) -> list[str]:
        """`--stream`: the block of events gathered and the `still watching` line; the block is
        emptied and the next comes no sooner than `events.wake_every` from now."""
        due = self.griller is None and self.net.due(
            self.board, self.repo, now, self.wake_every, self.started
        )
        if due:
            self._ask(now)
        out = [*self._told(), *self.net.take(), *self._state()]
        out.append(STREAM_TOLD.format(name=self._name(), n=self.cursor, watch=self._command()))
        self.events, self.last_new, self.told_at = [], None, now
        return out

    def _state(self) -> list[str]:
        """The steering session's `state:` line; the issue Griller's watcher has none."""
        return [] if self.griller else steering_state(self.repo, self.foreman)

    def lines(self, reason: str) -> list[str]:
        if reason == IDLE:  # its last word: the net always asks
            self._ask(self.board.clock())
        out = [*self._told(), *self.net.take()]
        if reason == END and self.end is not None:
            return [*out, self.end.line]
        if reason == SEAT:
            return [*out, SEAT_LINE.format(project=self.project)]
        if self.griller is not None:
            return [*out, self.griller.again(self._command())]
        if self.foreman is not None:
            text = FOREMAN_IDLE_END if reason == IDLE else FOREMAN_EVENTS_END
        else:
            text = IDLE_END if reason == IDLE else EVENTS_END
        end = text.format(name=self._name(), watch=self._command())
        return [*out, *self._state(), end]

    def code(self, reason: str) -> int:
        return self.end.code if reason == END and self.end is not None else 0

    def close(self) -> None:
        if self.feed is not None:
            self.feed.close()
            self.feed = None
        self.own.release()
