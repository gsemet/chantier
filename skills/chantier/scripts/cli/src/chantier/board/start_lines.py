"""The start lines of `chantier board`: the links, the exposure and the file watch's mode, the
lines of a board that already runs, and the progress link a T3 Code session declares."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote

from chantier.board.address import is_loopback, local_url, url
from chantier.board.key import public_key
from chantier.board.projects import project_name
from chantier.board.watch_files import NOTIFY
from chantier.core.errors import ChantierError
from chantier.core.remote_wire import VIA_SERVER
from chantier.core.repo import Repo
from chantier.forge import state
from chantier.plugin_files import detect_host

NOT_APPLIED = (
    "--ui not applied: a board already serves this surface; stop it to change what it serves"
)
BEYOND = (
    "board: listens on the local network ({host}); the private link acts: give it to the user "
    "only, plain HTTP"
)
READ_ONLY = "read-only: {link} (it shows the board and acts on nothing; it can be shared)"
LOCAL_READ_ONLY = "on this machine, read-only: {link}"
NO_NETWORK = "board: no local network address found; on this machine only"
WATCHES = "board: watches the planning files"
CHECKS = "board: no file notifications here; checks every 5 s"
STOPS_IDLE = "board: stops by itself after 30 min with no client (a watcher started it)"
FORGE_WHEN_OBSERVED = (
    "board: the running board reads the forge only while a client is subscribed (a watcher "
    "started it); the pull path gets no forge event until one is"
)
# the only home of this instruction: no card, topic or host row repeats it
DECLARE = (
    "On its own line in your thread, write the address below alone and bare: copy it, never "
    "retype it, never give one as an example."
)
PROGRESS_LINK = "progress link: {link}&p={project}#t3progress"


def read_only_lines(host: str, port: int, read_key: str) -> list[str]:
    """The public read-only link, and its 127.0.0.1 form when it differs; none for a file with
    no read-only key."""
    if not read_key:
        return []
    lines = [READ_ONLY.format(link=url(host, port, read_key))]
    if local := local_url(host, port, read_key):
        lines.append(LOCAL_READ_ONLY.format(link=local))
    return lines


def _declares() -> bool:
    """Whether this command's session is a T3 Code thread that declares a progress link; not one
    run for a client through the Board or a server, whose environment is not the client's."""
    if os.environ.get(VIA_SERVER):
        return False
    try:
        return detect_host() == "t3code"
    except ChantierError:  # no host known (a bare terminal)
        return False


def progress_lines(host: str, port: int, read_key: str, project: str) -> list[str]:
    """The instruction and the progress link of `project`: the read-only link with the
    project's id, marked `#t3progress`. None off T3 Code, with no read key or with no project."""
    if not read_key or not project or not _declares():
        return []
    link = url(host, port, read_key)
    return [DECLARE, PROGRESS_LINK.format(link=link, project=quote(project, safe=""))]


def recorded_progress_lines(repo: Repo) -> list[str]:
    """`progress_lines` of the board `board.json` records; none with no board or a dead one.
    Off T3 Code the record is not read."""
    if not _declares():
        return []
    entry = state.live_entry(repo.git_dir, state.BOARD)
    if entry is None:
        return []
    return progress_lines(entry["host"], entry["port"], public_key(repo), project_name(repo))


def files_line(mode: object) -> str | None:
    """The start line of the file watch's mode (`board.json`'s `files`); None for none."""
    return WATCHES if mode == NOTIFY else CHECKS if mode else None


def running_lines(  # noqa: PLR0913, PLR0917 - the address, the keys and the running entry
    there: tuple[str, int],
    key: str,
    ui_given: bool,
    entry: dict[str, Any] | None = None,
    forge_always: bool = False,
    read_key: str = "",
    project: str = "",
) -> list[str]:
    """The lines of a board already running: its link, its exposure, its file watch (from its
    `server` entry), what this start could not apply, and last its idle stop."""
    entry = entry or {}
    lines = [f"board already running at {url(*there, key)}"]
    if local := local_url(*there, key):
        lines.append(f"on this machine: {local}")
    lines.extend(read_only_lines(*there, read_key))
    lines.extend(progress_lines(*there, read_key, project))
    if not is_loopback(there[0]):
        lines.append(BEYOND.format(host=there[0]))
    if found := files_line(entry.get("files")):
        lines.append(found)
    if ui_given:
        lines.append(NOT_APPLIED)
    if forge_always and entry.get("forge") != "always":
        lines.append(FORGE_WHEN_OBSERVED)
    if entry.get("stop_idle"):
        lines.append(STOPS_IDLE)
    return lines
