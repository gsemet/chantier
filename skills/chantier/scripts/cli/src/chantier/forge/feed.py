"""What a watcher needs of the Chantier Board: the recorded server, the link to its `events` topic
read in a thread of its own (`Feed`), the detached start of a board, and the board's lines the
watcher passes on. `Board` gathers every call that reaches the server or the system, so a test
replaces it whole and drives the watcher with no server, no process and no sleep."""

from __future__ import annotations

import contextlib
import queue
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Protocol

from chantier import __version__
from chantier.board import address, restart
from chantier.board.command import BEYOND, NO_NETWORK, files_line
from chantier.board.key import public_key
from chantier.board.projects import project_name
from chantier.board.start_lines import progress_lines
from chantier.clients.tui.link import Idle, Item, Link, Linked, Refusal
from chantier.core.repo import Repo
from chantier.forge import state
from chantier.playbook.layers_key import load_board
from chantier.plugin_files import cli_command

CLIENT = f"chantier-watch/{__version__}"
TOPIC = "events"

Got = Item | Refusal  # what a feed gives: the link's items, or the refusal that ended it


class Feed(Protocol):
    """One link to the board's `events` topic: `drain` gives what came since the last call,
    without waiting; `close` ends it."""

    def drain(self) -> list[Got]: ...

    def close(self) -> None: ...


class LinkFeed:
    """A `Link` read in a daemon thread into a queue. The thread ends at the link's first loss
    (a `Linked` with no transport) or refusal, which it passes on: the watcher decides what
    comes next (the same board again, or a board started), and links again from its cursor."""

    def __init__(
        self, link: Link, project: str, after: int, topic: tuple[str, dict[str, Any]] | None = None
    ) -> None:
        """`topic`: what it watches in place of the project's events, with its arguments."""
        self.link = link
        self.queue: queue.Queue[Got] = queue.Queue()
        self.closed = threading.Event()
        name, args = topic or (TOPIC, {"project": project, "after": after})
        link.want([(name, name, args)])
        self.thread = threading.Thread(target=self._run, name="chantier-watch-link", daemon=True)
        self.thread.start()

    def _pass(self, item: Item) -> bool:
        """Queue one item (an `Idle` says nothing); whether the thread goes on."""
        if self.closed.is_set():
            return False
        if not isinstance(item, Idle):
            self.queue.put(item)
        return not (isinstance(item, Linked) and item.transport is None)

    def _run(self) -> None:
        try:
            with contextlib.closing(self.link.items()) as items:
                all(map(self._pass, items))  # up to the first item that ends the thread
        except Refusal as e:
            self.queue.put(e)
        except Exception as e:  # anything else that ends the link is a loss
            self.queue.put(Linked(None, None, " ".join(str(e).split()) or type(e).__name__))

    def drain(self) -> list[Got]:
        out: list[Got] = []
        with contextlib.suppress(queue.Empty):
            while True:
                out.append(self.queue.get_nowait())
        return out

    def close(self) -> None:
        self.closed.set()


def board_argv(repo: Repo, session: str | None) -> list[str]:
    """The server a watcher starts: this CLI's `board --seat <session> --stop-idle`, or, for a
    seatless watcher (no session), `board --stop-idle --seatless`, which follows no seat."""
    seat = ["--seat", session] if session else []
    mark = [] if session else ["--seatless"]
    return [*shlex.split(cli_command(repo)), "board", *seat, "--stop-idle", *mark]


# Windows: the launcher `spawn` runs, which starts the board with the flags it is given, prints the
# board's PID and exits at once. Isolated (`-I`): no module of the working folder shadows its own.
LAUNCHER = (
    "import subprocess, sys\n"
    "n = subprocess.DEVNULL\n"
    "p = subprocess.Popen(sys.argv[2:], stdin=n, stdout=n, stderr=n, close_fds=True,"
    " creationflags=int(sys.argv[1]))\n"
    "print(p.pid, flush=True)\n"
)
LAUNCH_S = 15.0  # the launcher's longest life: one process start


def spawn(argv: list[str], cwd: Path) -> int:
    """Start the board detached, never waited on: it outlives the watcher, its output goes
    nowhere; the PID returned is the process of `argv` itself. Windows: a new process group and
    a hidden console of its own, which its children (`git`, `gh`) inherit; never
    `DETACHED_PROCESS`, under which Windows ignores `CREATE_NO_WINDOW` and each child would open
    a console window. The board is started through a launcher that exits at once, so it has no
    live parent: a host's `Monitor` ends the watcher's process tree by parent PID at its expiry
    (seen on T3 Code on Windows, 2026-12-02), which a breakaway from the host's job does not
    stop. macOS and Linux: a new session."""
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        launcher = subprocess.Popen(
            [sys.executable, "-I", "-c", LAUNCHER, str(flags), *argv],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            close_fds=True,
            creationflags=flags,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        try:
            out, err = launcher.communicate(timeout=LAUNCH_S)
        except subprocess.TimeoutExpired:
            launcher.kill()  # this call's own child, by its handle
            launcher.communicate()
            raise OSError(f"the board's launcher did not exit in {LAUNCH_S:.0f} s") from None
        pid = out.strip()
        if launcher.returncode != 0 or not pid.isdigit():
            lines = err.strip().splitlines() or [f"the launcher exited {launcher.returncode}"]
            raise OSError(lines[-1])
        return int(pid)
    else:
        return subprocess.Popen(
            argv,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        ).pid


class Board:
    """The watcher's every reach outside itself: the recorded server, its probe, the seat's
    registration, the link, the detached start, the forge reader's entry, the server's read of the
    batch's
    PRs (`prs.get`, the watcher's net), the clock and the wait."""

    def recorded(self, git_dir: Path) -> tuple[dict[str, Any], str] | None:
        return state.live_board(git_dir)

    def probe(self, host: str, port: int, key: str) -> dict[str, Any] | str | None:
        return address.probe(host, port, key)

    def register(self, entry: dict[str, Any], key: str, project: str, session: str) -> bool:
        return address.register_seat(entry["host"], entry["port"], key, project, session)

    def link(self, entry: dict[str, Any], key: str, project: str, after: int) -> Feed:
        base = address.loopback_base(str(entry["host"]), int(entry["port"]))
        link = Link(base, key)
        link.client = CLIENT
        return LinkFeed(link, project, after)

    def spawn(self, argv: list[str], cwd: Path) -> int | None:
        return spawn(argv, cwd)

    def stop(self, git_dir: Path, entry: dict[str, Any], key: str) -> bool:
        """The take-over of a seatless watcher's server: its clean stop, and its end. False when
        another start stopped it."""
        return restart.take_over(git_dir, entry, key)

    def reader(self, git_dir: Path) -> dict[str, Any] | None:
        """The live `forge` entry of `board.json` (the forge reader's last reads), else None."""
        return state.live_entry(git_dir, state.FORGE)

    def prs(
        self, entry: dict[str, Any], key: str, project: str, timeout: float
    ) -> tuple[int, dict[str, Any]]:
        """The server's `prs.get` for this project's batch in `4-batch/` (no batch id), over
        HTTP, with this wait: the HTTP status and the answer's body. One ask, no retry; an OSError
        or a ValueError when nothing answers in `timeout` or the answer is not JSON."""
        args = {"project": project}
        return address.call_op(entry["host"], entry["port"], key, "prs.get", timeout, args)

    def clock(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def passed_on(repo: Repo, entry: dict[str, Any], started: bool = False) -> list[str]:
    """The lines of the board's start that the Site Manager passes on, which a board started
    detached cannot print itself: its exposure beyond this machine, or the local network it did
    not find, then its file watch's mode and, when this run `started` the board, the progress
    link."""
    host = str(entry.get("host"))
    lines: list[str] = []
    if not address.is_loopback(host):
        lines.append(BEYOND.format(host=host))
    elif load_board(repo)[0].get("host") == address.NETWORK:
        lines.append(NO_NETWORK)
    if found := files_line(entry.get("files")):
        lines.append(found)
    if started:
        port, read_key = int(entry["port"]), public_key(repo)
        lines += progress_lines(host, port, read_key, project_name(repo))
    return lines
