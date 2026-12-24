"""The texts of the planning sync (the spec's C.10 and C.8), written once: the `planning sync:`
line by state,
the refusal of a write with no planning sync, and the line a command adds when its write is not
pushed
yet or is made unpublished. It imports no module that imports `core.repo`, so the store can use
it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier import __version__
from chantier.board import running
from chantier.core import clock
from chantier.forge import state
from chantier.forge.plansync_text import WAY_OUT, files_shown

START = (
    'start the watcher, which starts the Chantier Board (the "watch: not running" line\'s '
    "command), or, on a host that cannot run the watcher, $CHANTIER board --seat <session id> "
    "--forge-always"
)
REFUSED = (  # what a `planning sync:` line says while no planning sync runs
    "writes to the surface are refused (but the inbox's and the backlog's, written with "
    "`--unpublished`, and what `init` creates, kept on this machine unpublished; for an "
    "isolated Griller: `help griller-offline`)"
)
HINT = "; an isolated Griller: add `--unpublished` (`help griller-offline`)"
LIVE_STATES = ("synced", "pending", "syncing")  # the planning sync publishes: P13 is `ok`
FAILING_STATES = ("blocked", "stopped")  # P13 `FAIL`s; offline, conflict and off `warn`


def older_board(git_dir: Path) -> dict[str, Any] | None:
    """A live `server` entry of another version than this one, when no live `plansync` entry
    exists: an older board that serves the surface with no planning sync."""
    if state.live_entry(git_dir, state.PLANSYNC) is not None:
        return None
    server = state.live_entry(git_dir, state.BOARD)
    return server if state.other_version(server, __version__) else None


def older_text(server: dict[str, Any]) -> str:
    return (
        f"chantier board {server.get('version')} (PID {server.get('pid')}) serves this surface "
        f"with no planning sync"
    )


def _then(server: dict[str, Any]) -> str:
    stop = running.stop_command(int(server["pid"]))
    return f"ask the user to stop it ({stop}), then {START}"


def refused(git_dir: Path) -> bool:
    """No live planning sync, or one that died (`stopped`): a published write is refused."""
    entry = state.live_entry(git_dir, state.PLANSYNC)
    return entry is None or entry.get("state") == "stopped"


def stopped_text(entry: dict[str, Any]) -> str:
    return (
        f"the planning sync is stopped: {entry.get('text') or 'unknown'}; "
        f"for the Chief of Staff: restart: {START}"
    )


def refusal(command: str, git_dir: Path, hint: bool = False) -> str:
    """The error text of a published write with no live planning sync (C.8), without `error: `;
    `hint`
    for a write `--unpublished` would have let through."""
    return _refusal(command, git_dir) + (HINT if hint else "")


def _refusal(command: str, git_dir: Path) -> str:
    entry = state.live_entry(git_dir, state.PLANSYNC)
    if entry is not None and entry.get("state") == "stopped":
        return f"{command}: {stopped_text(entry)}: nothing written"
    server = older_board(git_dir)
    if server is None:
        return (
            f"{command}: the planning sync is not running: nothing written; "
            f"for the Chief of Staff: {START}"
        )
    return (
        f"{command}: the planning sync is not running: {older_text(server)}: nothing written; "
        f"for the Chief of Staff: {_then(server)}"
    )


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _synced(entry: dict[str, Any]) -> str:
    push = (entry.get("last_push") or {}).get("at")
    if not push:
        return "planning sync: synced, never pushed"
    return f"planning sync: synced, pushed {clock.local_hhmm(push)}"


def _pending(entry: dict[str, Any]) -> str:
    since = clock.local_hhmm(entry.get("pending_since") or entry.get("unpushed_since"))
    return (
        f"planning sync: pending, {_count(entry.get('pending'))} paths changed since {since}, "
        f"{_count(entry.get('ahead'))} commits to push"
    )


def _offline(entry: dict[str, Any]) -> str:
    return (
        f"planning sync: offline since {clock.local_hhmm(entry.get('since'))}, "
        f"{_count(entry.get('ahead'))} commits not pushed: retries every 30 s"
    )


def _conflict(entry: dict[str, Any]) -> str:
    files = files_shown(list((entry.get("conflict") or {}).get("files") or []))
    return (
        f"planning sync: conflict with the remote on {files}: for the Chief of Staff: integrate by "
        "rebase in the surface's checkout, resolve each file to your best guess or ask the "
        "user; the planning sync pushes once integrated"
    )


COUNTED = ("git-error", "path-too-long")  # the failed steps: since when and how many cycles


def _blocked(entry: dict[str, Any]) -> str:
    """`blocked (<reason>): <text>`; a failed step whose `failure` holds `since` and `cycles` says
    since when it fails and for how many cycles: `blocked (git-error) since 09:10, 38 cycles`."""
    reason = str(entry.get("reason") or "")
    way = WAY_OUT.get(reason, "read the text")
    failure = entry.get("failure") or {}
    cycles = _count(failure.get("cycles"))
    head = f"planning sync: blocked ({reason})"
    if reason in COUNTED and failure.get("since") and cycles:
        unit = "cycle" if cycles == 1 else "cycles"
        head += f" since {clock.local_hhmm(failure['since'])}, {cycles} {unit}"
    return f"{head}: {entry.get('text')}; for the Chief of Staff: {way}"


def state_line(entry: dict[str, Any], older: dict[str, Any] | None = None) -> str:
    """The `planning sync:` line of an entry as `record.read` gives it (`{"state": "off"}` for
    none);
    `older` is the older board serving with no planning sync, when there is one."""
    kind = entry.get("state")
    lines = {
        "synced": _synced,
        "pending": _pending,
        "offline": _offline,
        "conflict": _conflict,
        "blocked": _blocked,
    }
    if kind == "syncing":
        return "planning sync: syncing"
    if kind == "stopped":
        return (
            f"planning sync: stopped: {entry.get('text') or 'unknown'}; {REFUSED}; "
            f"for the Chief of Staff: restart: {START}"
        )
    if kind in lines:
        return lines[kind](entry)
    if older is not None:
        return (
            f"planning sync: not running: {older_text(older)}; {REFUSED}; "
            f"for the Chief of Staff: {_then(older)}"
        )
    return f"planning sync: not running: {REFUSED}; for the Chief of Staff: {START}"


def pending_why(entry: dict[str, Any]) -> str | None:
    """Why a write is not pushed yet (the blocked reason, else the ahead count, else the paths
    changed); None for `synced`, `syncing` and no planning sync."""
    kind = entry.get("state")
    if kind not in ("pending", "offline", "blocked", "conflict"):
        return None
    if kind == "blocked":
        return str(entry.get("reason") or "")
    if _count(entry.get("ahead")):
        return f"{_count(entry.get('ahead'))} commits"
    return f"{_count(entry.get('pending'))} paths"


def note(entry: dict[str, Any]) -> str | None:
    """The line a command adds when it did a published write and the planning sync has not pushed
    it:
    `planning sync: <state>: not pushed yet (<reason or ahead count>)`; None for `synced`, `syncing`
    and no planning sync."""
    why = pending_why(entry)
    return None if why is None else f"planning sync: {entry.get('state')}: not pushed yet ({why})"


_WROTE: set[Path] = set()  # the git folders of the surfaces this command wrote to (published)
_UNPUBLISHED: set[Path] = set()  # and those it wrote to with no planning sync (`--unpublished`)


def wrote(git_dir: Path) -> None:
    """A published write passed the store's check: the command's output will say whether the
    planning sync has pushed it."""
    _WROTE.add(git_dir)


def wrote_unpublished(git_dir: Path) -> None:
    """A write passed the store's check with no live planning sync: the command's output says so."""
    _UNPUBLISHED.add(git_dir)


def unpublished_line(entry: dict[str, Any] | None) -> str:
    """The line of a write kept on this machine: `entry` is the stopped planning sync's, or None."""
    kind = "not running" if entry is None else f"stopped: {entry.get('text') or 'unknown'}"
    return (
        f"planning sync: {kind}: written on this machine, not published; a Chantier Board started "
        "later publishes it"
    )


def forget() -> None:
    _WROTE.clear()
    _UNPUBLISHED.clear()


def notes() -> list[str]:
    """The `not published` and `not pushed yet` lines of the surfaces this command wrote to,
    then forgotten."""
    found = [unpublished_line(state.live_entry(g, state.PLANSYNC)) for g in sorted(_UNPUBLISHED)]
    found += [
        n
        for g in sorted(_WROTE)
        if (n := note(state.live_entry(g, state.PLANSYNC) or {})) is not None
    ]
    forget()
    return found
