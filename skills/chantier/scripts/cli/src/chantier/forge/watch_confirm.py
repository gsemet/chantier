"""The watcher confirms the Board it starts or links to: that a started board answers, and that
the process answering its link is the one `board.json` records, which holds the forge reader. A
link
answered by another process is not a link (`watch.py`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.board import running
from chantier.clients.tui.link import Linked
from chantier.forge.feed import Board
from chantier.forge.watch_lines import LINK_ENDS, Ended

STEP_S = 0.5  # the wait between two looks at a starting board


def where_texts(entry: dict[str, Any], texts: dict[str, str]) -> dict[str, str]:
    """A watcher's texts with the board its entry names: its address and stop command."""
    pid = entry.get("pid")
    return {
        **texts,
        "where": f"{entry.get('host')}:{entry.get('port')}",
        "stop": running.stop_command(pid) if isinstance(pid, int) else "its stop command",
    }


def started_board(  # noqa: PLR0913, PLR0917 - what it waits on and what it says
    board: Board,
    git_dir: Path,
    texts: dict[str, str],
    not_started: str,
    wait_s: float,
    ends: dict[str, str] = LINK_ENDS,
) -> tuple[dict[str, Any], str]:
    """The board just spawned: its entry and key once `board.json` names a live one that answers
    the probe with its key; the watcher's end (`ends`) after `wait_s`."""
    deadline = board.clock() + wait_s
    while True:
        found = board.recorded(git_dir)
        if found is not None:
            answer = board.probe(found[0]["host"], found[0]["port"], found[1])
            if isinstance(answer, dict):
                return found
            if answer == "another-key":
                raise Ended(ends["key"].format(**where_texts(found[0], texts)))
        if board.clock() >= deadline:
            if found is not None:
                silent = running.silent_text(found[0])
                raise Ended(ends["silent"].format(**where_texts(found[0], texts), silent=silent))
            raise Ended(not_started)
        board.sleep(STEP_S)


def silent_end(
    ends: dict[str, str],
    where: dict[str, str],
    entry: dict[str, Any],
    pids: tuple[int | None, int | None],
) -> Ended:
    """The end of a watcher whose recorded server answered no link: silent, or, `pids` being the
    stray process that answered and the recorded one, answered by another (`where`:
    `where_texts` of `entry`)."""
    stray, pid = pids
    if stray is None:
        return Ended(ends["silent"].format(**where, silent=running.silent_text(entry)))
    text = {**where, "stray": stray, "pid": pid, "stop": running.stop_command(stray)}
    return Ended(ends["stray"].format(**text))


def recorded_pid(board: Board, git_dir: Path) -> int | None:
    """The PID of the live recorded server, or None."""
    found = board.recorded(git_dir)
    pid = None if found is None else found[0].get("pid")
    return pid if isinstance(pid, int) else None


def answering_pid(board: Board, entry: dict[str, Any], key: str, item: Linked) -> int | None:
    """The PID of the process that answered the link: the WebSocket's `welcome` says it, an HTTP
    link is probed; None when the server says nothing of itself."""
    pid = item.pid
    if pid is None:
        answer = board.probe(str(entry["host"]), int(entry["port"]), key)
        pid = answer.get("pid") if isinstance(answer, dict) else None
    return pid if isinstance(pid, int) else None


def other_than_recorded(
    board: Board, git_dir: Path, answered: int | None, linked: int | None
) -> int | None:
    """The answering PID when it is known and is not the recorded server (`linked`, the PID this
    watcher linked to, when none is recorded now); else None."""
    want = recorded_pid(board, git_dir) or linked
    return answered if answered is not None and want is not None and answered != want else None


def moved(board: Board, git_dir: Path, linked: int | None) -> bool:
    """The record names another live server than the one this watcher linked to (a restart)."""
    now = recorded_pid(board, git_dir)
    return now is not None and linked is not None and now != linked


def started_by(recorded: int, spawned: int | None) -> bool:
    """The recorded server is the process this watcher spawned, or one of its descendants (a
    launcher starts the server as its child); true when the spawn gave no PID."""
    if spawned is None or recorded == spawned:
        return True
    import psutil

    try:
        return any(p.pid == spawned for p in psutil.Process(recorded).parents())
    except psutil.Error:
        return False
