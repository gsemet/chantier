"""The watcher's seat rule (with no server running, the seat's session it starts a board for),
that board's start, and the seat's registration on a board already running."""

from __future__ import annotations

import re
from typing import Any

from chantier.board import running
from chantier.board.projects import project_name
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.hub import autostart
from chantier.hub.feed import Board, serve_argv
from chantier.hub.watch_lines import (
    BAD_KEY,
    NO_KEY,
    NO_SEAT,
    NO_TRANSCRIPT,
    NOT_STARTED,
    SEAT_LINE,
    UNREADABLE_SEAT,
    Ended,
)
from chantier.plugin_files import cli_command

START_S = 20.0  # a board the watcher starts answers within this, else the watcher ends
STEP_S = 0.5  # the wait between two looks at a starting board
Found = tuple[dict[str, Any], str]  # a recorded board: its `server.json` entry and its key


def seat_rule(repo: Repo, session: str, texts: dict[str, str]) -> str:
    """The seat's session this watcher starts the board for, else the end that says why, in this
    order: no session key, no seat, a seat with no transcript, another's."""
    if session == autostart.NONE:
        raise Ended(NO_KEY.format(**texts))
    try:
        seat = read_seat(repo)
    except ChantierError as e:
        raise Ended(UNREADABLE_SEAT.format(**texts, error=e)) from e
    if seat is None:
        raise Ended(NO_SEAT.format(**texts))
    if not re.sub(r"[^A-Za-z0-9-]", "", seat.transcript or ""):
        raise Ended(NO_TRANSCRIPT.format(**texts))
    if seat.session and autostart.holds_seat(seat.transcript):
        return seat.session
    raise Ended(SEAT_LINE.format(**texts), 0)


def where(texts: dict[str, str], entry: dict[str, Any]) -> dict[str, str]:
    """The texts of an end line that names the board of `entry` and how to stop it."""
    pid = entry.get("pid")
    return {
        **texts,
        "where": f"{entry.get('host')}:{entry.get('port')}",
        "stop": running.stop_command(pid) if isinstance(pid, int) else "its stop command",
    }


def start_board(
    repo: Repo, board: Board, build: str, session: str, texts: dict[str, str]
) -> tuple[int | None, Found] | None:
    """Start the board for the seat's `session`, detached, and wait for `server.json` to name a
    live one that answers the probe with its key: the PID spawned and the board. None, with
    nothing spawned, while a chantier dev session of the surface holds its seat with another
    build than `build`: that build serves the surface, and the watcher links when its board
    runs."""
    if autostart.other_dev_build(repo, build) is not None:
        return None
    spawned = board.spawn(serve_argv(repo, session), repo.root)
    deadline = board.clock() + START_S
    while True:
        found = board.recorded(repo.git_dir)
        if found is not None:
            answer = board.probe(found[0]["host"], found[0]["port"], found[1])
            if isinstance(answer, dict):
                return spawned, found
            if answer == "another-key":
                raise Ended(BAD_KEY.format(**where(texts, found[0])))
        if board.clock() >= deadline:
            if found is not None:
                raise Ended(f"watch: {running.silent_text(found[0])}")
            raise Ended(NOT_STARTED.format(cli=cli_command(repo), session=session))
        board.sleep(STEP_S)


def register(repo: Repo, board: Board, session: str, found: Found) -> None:
    """On a board already running: this session's seat registered, so it follows it too."""
    if session == autostart.NONE:
        return
    try:
        seat = read_seat(repo)
    except ChantierError:
        return
    if seat is not None and seat.session and autostart.holds_seat(seat.transcript):
        board.register(*found, project_name(repo), seat.session)
