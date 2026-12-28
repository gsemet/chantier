"""`chantier web`: the Chantier Web's link with its key; the Chantier Board started, detached,
when none runs. It asks nothing, takes no seat and opens no browser: typing it is the yes."""

from __future__ import annotations

import argparse
import shlex
from typing import Any

from chantier.board import running
from chantier.board.address import is_loopback, local_url, url
from chantier.board.command import BEYOND, _own_project, _running_lines, read_only_lines
from chantier.board.key import public_key
from chantier.board.projects import open_projects
from chantier.board.start_lines import progress_lines
from chantier.clients.remote import profile_for
from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.forge.feed import Board
from chantier.forge.watch_confirm import STEP_S
from chantier.forge.watch_seat import START_S
from chantier.plugin_files import cli_command

STOPS_IDLE = "board: stops by itself after 30 min with no client (web started it)"
NOT_STARTED = (
    "web: the Chantier Board did not start within 20 s: run {cli} board and read its error"
)


def _answering(board: Board, found: tuple[dict[str, Any], str] | None) -> bool:
    return found is not None and isinstance(
        board.probe(found[0]["host"], found[0]["port"], found[1]), dict
    )


def webui(args: argparse.Namespace, board: Board | None = None) -> list[str]:
    if taken := profile_for(args):  # a profile's server: its link, nothing started, no network
        name, profile = taken
        kind = "private" if profile.access == "write" else "read-only"
        return [f"board at {profile.url}?k={profile.key} (profile {name}, {kind})"]
    board = board or Board()
    projects = open_projects()
    repo = projects.home
    found = board.recorded(repo.git_dir)
    if found is not None:
        if not _answering(board, found):
            raise ChantierError(f"web: {running.silent_text(found[0])}", EXIT_EXTERNAL)
        entry, key = found
        return _running_lines(
            (entry["host"], entry["port"]),
            key,
            False,
            entry,
            read_key=public_key(repo),
            project=_own_project(projects),
        )
    cli = cli_command(repo)
    board.spawn([*shlex.split(cli), "board", "--stop-idle"], projects.surface or repo.root)
    deadline = board.clock() + START_S
    while True:
        found = board.recorded(repo.git_dir)
        if _answering(board, found):
            break
        if board.clock() >= deadline:
            raise ChantierError(NOT_STARTED.format(cli=cli), EXIT_EXTERNAL)
        board.sleep(STEP_S)
    assert found is not None
    entry, key = found
    host, port = entry["host"], entry["port"]
    lines = [f"board on {url(host, port, key)} over {entry.get('served')}"]
    if local := local_url(host, port, key):
        lines.append(f"on this machine: {local}")
    lines.extend(read_only_lines(host, port, public_key(repo)))
    lines.extend(progress_lines(host, port, public_key(repo), _own_project(projects)))
    if not is_loopback(host):
        lines.append(BEYOND.format(host=host))
    lines.append(STOPS_IDLE)
    return lines
