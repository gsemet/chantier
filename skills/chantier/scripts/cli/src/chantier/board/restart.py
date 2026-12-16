"""`chantier board --restart`: the guard of a surface a chantier dev session holds, the clean stop
of the board that runs (the private-key op `board.stop`), and the wait for its process to end.
Then `board` goes on as it does with no board. Nothing is killed or signalled.

The same stop takes over the server a seatless watcher started (`watch --no-seat`, its `server`
entry marked `seatless`): a start that holds the seat (the Chief of Staff's watcher, or its
`board --seat`) stops it, then starts its own."""

from __future__ import annotations

import time
from http import HTTPStatus
from pathlib import Path
from typing import Any

from chantier import procs
from chantier.board import claim, running
from chantier.board.address import call_op, probe
from chantier.board.projects import Projects
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo
from chantier.forge import autostart, lock, state

ASK_S = 20.0  # the board answers `board.stop` within this, else it is silent
# the stopped process ends within this (its planning sync's last cycle may fetch and push)
WAIT_S = 120.0
LOOK_S = 0.5
NONE_RUNNING = "board: none was running"
NOT_RESTARTED, NOT_TAKEN = "board not restarted", "board not taken over"
SEATLESS = "seatless"  # the `server` entry's mark of a seatless watcher's server
SEATED = "seated"  # the `server` entry's mark of a server a seat holder started (`--seat`)
TOOK_OVER = "; took over the server a seatless watcher started (PID {pid})"


class _CommandRuns(ChantierError):
    """`board.stop` refused while a client's command runs."""


class _Silent(ChantierError):
    """`board.stop` got no answer: a hung server, or one already stopping, its port closed."""


def refused(reason: str, head: str = NOT_RESTARTED) -> ChantierError:
    return ChantierError(f"{head}: {' '.join(reason.split())}", EXIT_PRECONDITION)


def guard(projects: Projects) -> None:
    """Refuse while a chantier dev session of the surface holds its seat with another build than
    this process's: that build serves the surface."""
    found = autostart.other_dev_build(projects.home, state.build_source())
    if found is not None:
        session, build = found
        raise refused(
            f"a chantier dev session ({session}) holds its seat; its build ({build}) serves "
            "this surface"
        )


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _clock() -> float:
    return time.monotonic()


def _target(projects: Projects, key: str, host: str, port: int) -> dict[str, Any] | None:
    """The board to stop: the live `server` entry, else a board of this folder that answers at the
    configured address (its PID from its answer); None when none runs."""
    entry = state.live_entry(projects.home.git_dir, state.BOARD)
    if entry is not None:
        return entry
    found = probe(host, port, key) if port else None
    if isinstance(found, dict) and found.get("served") == projects.served.as_posix():
        return {
            "host": host,
            "port": port,
            "pid": found.get("pid"),
            "version": found.get("version"),
            "source": state.UNKNOWN,
        }
    return None


def _ask(
    entry: dict[str, Any],
    key: str,
    why: str,
    head: str = NOT_RESTARTED,
    then: str = "run board --restart again",
) -> None:
    """Send `board.stop` (`server.stop` to an older Board); a refusal of any kind raises, with
    nothing stopped."""
    by_hand = (
        f"chantier board {entry.get('version')} (PID {entry.get('pid')}) {{what}}; the user "
        f"stops it by hand ({running.stop_command(entry['pid']) if entry.get('pid') else why}), "
        f"then {then}"
    )
    try:
        status, body = call_op(entry["host"], entry["port"], key, "board.stop", ASK_S)
        if status == HTTPStatus.NOT_FOUND:
            # A Board of an older build knows only `server.stop`: ask once more by that name.
            status, body = call_op(entry["host"], entry["port"], key, "server.stop", ASK_S)
    except (OSError, ValueError):
        silent = refused(by_hand.format(what="does not answer"), head)
        raise _Silent(str(silent), EXIT_PRECONDITION) from None
    if status == HTTPStatus.OK and (body.get("data") or {}).get("stopping") is True:
        return
    if status == HTTPStatus.CONFLICT and body.get("error"):
        raise _CommandRuns(str(body["error"]), EXIT_PRECONDITION)
    if status == HTTPStatus.NOT_FOUND:
        raise refused(by_hand.format(what="has no clean stop"), head)
    if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
        raise refused(by_hand.format(what="refused the key"), head)
    raise refused(by_hand.format(what="does not answer"), head)


def _ended(git_dir: Path, entry: dict[str, Any], key: str) -> bool:
    """The stopped process is gone, and its `server` entry with it (or naming another PID)."""
    pid = entry.get("pid")
    if isinstance(pid, int):
        if procs.alive(pid):
            return False
        now = state.read(git_dir).get(state.BOARD)
        return not (isinstance(now, dict) and now.get("pid") == pid)
    return probe(entry["host"], entry["port"], key) is None


def _wait_ended(git_dir: Path, entry: dict[str, Any], key: str, head: str, then: str) -> None:
    """Wait for the stopped server's end, its planning sync's last cycle included."""
    deadline = _clock() + WAIT_S
    while not _ended(git_dir, entry, key):
        if _clock() >= deadline:
            raise refused(
                f"chantier board {entry.get('version')} (PID {entry.get('pid')}) is still "
                f"stopping after {int(WAIT_S)} s (its planning sync's last cycle); {then}",
                head,
            )
        _sleep(LOOK_S)


def takes_over(home: Repo, entry: dict[str, Any]) -> bool:
    """Whether a start that holds the seat takes this recorded server over: a seatless watcher
    started it, and no chantier dev session of another build holds the surface."""
    if not entry.get(SEATLESS):
        return False
    return autostart.other_dev_build(home, state.build_source()) is None


def take_over(git_dir: Path, entry: dict[str, Any], key: str) -> bool:
    """The seatless watcher's server stopped cleanly, asked again while a client's command runs,
    and its end waited for: True. False when it gave no answer and ended, another start having
    stopped it."""
    deadline = _clock() + WAIT_S
    while True:
        try:
            _ask(entry, key, "end the process that listens on its port", NOT_TAKEN, "start again")
            break
        except _Silent as silent:
            try:
                _wait_ended(git_dir, entry, key, NOT_TAKEN, "start again later")
            except ChantierError:
                raise silent from None
            return False
        except _CommandRuns:
            if _clock() >= deadline:
                raise
            _sleep(LOOK_S)
    _wait_ended(git_dir, entry, key, NOT_TAKEN, "start again later")
    return True


def take_over_at_start(home: Repo, key: str, held: lock.ForgeLock) -> int | None:
    """`board --seat`: the server that runs, taken over when a seatless watcher started it (its
    PID), else None and it is joined as before. A start that did not win the claim waits for the
    winner's server first."""
    git_dir = home.git_dir
    won = held.acquire()
    run = state.live_entry(git_dir, state.BOARD)
    if run is None and not won:
        run = claim.wait_for_board(git_dir, key)
    if run is None or not takes_over(home, run) or not take_over(git_dir, run, key):
        return None
    return int(run["pid"])


def restart_with_key(projects: Projects, host: str, port: int) -> None:
    """`restart` with the old board's own key, read before any new key is written."""
    old = state.read(projects.home.git_dir).get("key")
    restart(projects, old if isinstance(old, str) else "", host, port)


def restart(projects: Projects, key: str, host: str, port: int) -> None:
    """The board that runs, stopped cleanly, and its end waited for; its stop line printed. With
    none running: the line that says so. The caller then starts as `board` does."""
    guard(projects)
    entry = _target(projects, key, host, port)
    if entry is None:
        print(NONE_RUNNING, flush=True)
        return
    _ask(entry, key, "end the process that listens on its port")
    git_dir = projects.home.git_dir
    _wait_ended(git_dir, entry, key, NOT_RESTARTED, "run board --restart again later")
    print(
        f"board stopped: chantier {entry.get('version')} (PID {entry.get('pid')}, "
        f"{entry.get('source') or state.UNKNOWN})",
        flush=True,
    )
