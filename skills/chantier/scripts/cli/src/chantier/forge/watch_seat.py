"""What a watcher reads of the seat: the seat rule (with no server running, the seat's session it
starts a board for), that board's start, the seat this session holds and its registration on a
board already running, its take-over of a seatless watcher's server, and whether a seat of the
surface names a session."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from chantier.board.projects import project_name
from chantier.board.restart import takes_over
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo, surface_projects
from chantier.core.seat import read_seat
from chantier.forge import autostart
from chantier.forge.feed import Board, board_argv
from chantier.forge.watch_confirm import started_board
from chantier.forge.watch_lines import (
    NO_KEY,
    NO_SEAT,
    NO_TRANSCRIPT,
    NOT_STARTED,
    SEAT_LINE,
    UNREADABLE_SEAT,
    Ended,
)
from chantier.plugin_files import cli_command
from chantier.store.folder import FolderStore

START_S = 20.0  # a board the watcher starts answers within this, else the watcher ends
Found = tuple[dict[str, Any], str]  # a recorded board: its `board.json` entry and its key
Plan = tuple[list[str], str]  # a board to start: its command, and the line when it does not start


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


def plan_start(repo: Repo, session: str, build: str, texts: dict[str, str]) -> Plan | None:
    """With no server running: the board to start for the seat's session, the end when the seat
    rule gives none, or None while a chantier dev session of the surface holds its seat with
    another build than `build`: that build serves the surface, and the watcher links when its
    board runs."""
    seated = seat_rule(repo, session, texts)
    if autostart.other_dev_build(repo, build) is not None:
        return None
    return board_argv(repo, seated), NOT_STARTED.format(cli=cli_command(repo), session=seated)


def start_board(
    repo: Repo, board: Board, plan: Plan, texts: dict[str, str], ends: dict[str, str]
) -> tuple[int | None, Found]:
    """Start the planned board, detached, and wait for it (`watch_confirm.started_board`): the
    PID spawned and the board."""
    argv, not_started = plan
    spawned = board.spawn(argv, repo.root)
    return spawned, started_board(board, repo.git_dir, texts, not_started, START_S, ends)


def register_seat(repo: Repo, board: Board, session: str, found: Found) -> None:
    """On a board already running: this session's seat registered, so it follows it too."""
    if held := held_session(repo, session):
        board.register(*found, project_name(repo), held)


def taken_over(
    repo: Repo, board: Board, session: str, entry: dict[str, Any], key: str
) -> tuple[bool, int | None]:
    """For a run that holds the seat and a seatless watcher's server: whether that server has
    ended, so the record is read again, and its PID when this run's stop ended it."""
    if held_session(repo, session) is None or not takes_over(repo, entry):
        return False, None
    try:
        stopped = board.stop(repo.git_dir, entry, key)
    except ChantierError as e:
        raise Ended(f"watch: {e}") from None
    return True, entry.get("pid") if stopped else None


def held_session(repo: Repo, session: str) -> str | None:
    """The seat's session when this run holds the seat (its transcript is `session`'s), else
    None: never with the key `none`, an unreadable or no seat."""
    if session == autostart.NONE:
        return None
    try:
        seat = read_seat(repo)
    except ChantierError:
        return None
    if seat is None or not seat.session or not autostart.holds_seat(seat.transcript):
        return None
    return seat.session


def seat_named(repo: Repo) -> bool:
    """Whether a seat of the surface (this project's, in-project) names a session, alive or not:
    another project's Chief of Staff serves the same surface. An unreadable one counts as naming
    one."""
    if not repo.external:
        return _names(repo.changes)
    base = repo.surface_root / "projects"
    names = surface_projects(repo.surface_root)
    return any(_names(base / n / "changes") for n in names)


def _names(changes: Path) -> bool:
    """`seat_named` for one project's planning folder, read through a store of its own: a sibling
    project's is outside this one's."""
    store = FolderStore(changes)
    if not store.is_file("seat.json"):
        return False
    try:
        data = json.loads(store.read_text("seat.json"))
    except (OSError, ValueError):
        return True
    return not isinstance(data, dict) or bool(data.get("session"))
