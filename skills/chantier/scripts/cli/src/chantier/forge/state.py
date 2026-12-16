"""The Chantier Board's state file: `<git common dir>/chantier/board.json`, never in a working
tree, never pushed, mode 0600 because it holds the Board's two keys (private, and public read-only).

It holds the `key` and `created` (kept across starts), the `board` entry (the process that runs
`chantier board`: `pid`, `host`, `port`, `version`, `source`, `served`, `started`, and its `files`,
`stop_idle` and `forge` when it has them) and the `forge` entry (the process that holds
`board-forge.lock`, the Board alone: `pid`, `version`, `source`, `started`, `idle` while no client
observes it and, per project, `read_at`, `error`, `error_at`, `waits_unseen`, `issues_error` and
`issues_error_at` (the last failed read of the labelled issues, while it listens) and `merged`:
one `{"batch", "cr", "pr", "merged_at", "into_cr", "landed_with"}` per PR of the followed batch
that its last read showed merged on the forge, replaced at each successful read and emptied when
no batch is followed; an entry an older build wrote holds none, read as an empty list). `source` is
the resolved folder of the loaded `chantier` package; the forge reader's is for the record only. An
entry whose process has not been alive since `started` is no entry. The `plansync` entry (the
planning sync, `plansync/record.py`) is written by the planning sync only: `pid`, `version`,
`started`, its `state` and the facts of the last cycle.

Every write reads the file, changes one entry and replaces the file atomically, under a short OS
lock on `board.json.lock` (taken without waiting, retried for up to a second). Readers take no
lock: the replace is atomic. A failed write raises `StateError`, an `OSError`.

Before this build the file was `server.json` (lock `server.json.lock`) and its entries `server`,
`hub` and `writer`. A reader that finds `board.json` absent, or older than `server.json` (an older
build still wrote it), reads `server.json`, the old entries read under the new names; the next
write puts `board.json` and the new names only. `server.json` is never changed or removed here:
it serves the guard (`lock.py`) and an older build that reads it finds only a stale record."""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import chantier
from chantier import procs
from chantier.core import clock
from chantier.core.files import read_text, try_lock, unlock, write_json

FILE = "board.json"
LOCK = "board.json.lock"
OLD_FILE = "server.json"
OLD_LOCK = "server.json.lock"
WAIT_S = 1.0  # how long a write waits for the write lock
STEP_S = 0.02
READ_WIN_S = 5.0  # how long a write tries a read again on Windows
BOARD, FORGE, PLANSYNC = "board", "forge", "plansync"
OLD_ENTRIES = {"server": BOARD, "hub": FORGE, "writer": PLANSYNC}  # their names before this build
UNKNOWN = "unknown"  # the `source` of an entry that holds none
_asserted: dict[Path, dict[str, Any]] = {}  # this process's `board` entry, by git folder


class StateError(OSError):
    """A write of `board.json` that failed: its message is `<path>: <reason>`."""


def folder(git_dir: Path) -> Path:
    return git_dir / "chantier"


def path(git_dir: Path) -> Path:
    """The file a write goes to."""
    return folder(git_dir) / FILE


def source(git_dir: Path) -> Path:
    """The file a read goes to: `board.json`, or `server.json` of an older build when `board.json`
    is absent or older than it (an older build that still ran wrote it after)."""
    new, old = path(git_dir), folder(git_dir) / OLD_FILE
    try:
        older = old.stat().st_mtime_ns
    except OSError:
        return new
    try:
        return old if older > new.stat().st_mtime_ns else new
    except OSError:
        return old


def read(git_dir: Path) -> dict[str, Any]:
    """The file's content for a reader (the entries under their new names); empty when it is
    missing or unreadable."""
    try:
        return _read(source(git_dir))
    except StateError:
        return {}


def _read(file: Path) -> dict[str, Any]:
    """The file's content: empty only when it is missing or empty. Any other failure to read it
    (a Windows sharing violation that outlasted the retries, a half-written file) raises
    `StateError`: a write that began from `{}` would drop the other entries."""
    try:
        text = read_text(file)
    except FileNotFoundError:
        return {}
    except OSError as e:
        raise StateError(f"{file}: {e}") from e
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except ValueError as e:
        raise StateError(f"{file}: not JSON: {e}") from e
    return _renamed(data) if isinstance(data, dict) else {}


def _renamed(data: dict[str, Any]) -> dict[str, Any]:
    """The entries of an older build's file under their new names (a new name already there
    stays)."""
    for old, new in OLD_ENTRIES.items():
        if old in data:
            moved = data.pop(old)
            data.setdefault(new, moved)
    return data


def _read_again(file: Path) -> dict[str, Any]:
    """`_read` for a write: on Windows a sharing violation is tried again for up to `READ_WIN_S`
    (the reader's own retry is one second)."""
    deadline = time.monotonic() + (READ_WIN_S if sys.platform == "win32" else 0)
    while True:
        try:
            return _read(file)
        except StateError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(STEP_S)


def _epoch(started: object) -> float | None:
    try:
        return datetime.strptime(str(started), clock.FORMAT).replace(tzinfo=UTC).timestamp()
    except ValueError:
        return None


def live_entry(git_dir: Path, name: str) -> dict[str, Any] | None:
    """The `board`, `forge` or `plansync` entry when its process is alive and is the recorded one,
    else None."""
    entry = read(git_dir).get(name)
    if not isinstance(entry, dict):
        return None
    pid, when = entry.get("pid"), _epoch(entry.get("started"))
    if not isinstance(pid, int) or isinstance(pid, bool) or when is None:
        return None
    if name == BOARD and (
        not isinstance(entry.get("port"), int) or not isinstance(entry.get("host"), str)
    ):
        return None
    return entry if procs.alive_since(pid, when, unreadable=True) else None


def live_board(git_dir: Path) -> tuple[dict[str, Any], str] | None:
    """The live `board` entry and the key of the file, as a client of this machine reaches the
    board (`chantier live`, a watcher); None with no live server or no key."""
    entry = live_entry(git_dir, BOARD)
    key = read(git_dir).get("key")
    if entry is None or not isinstance(key, str) or not key:
        return None
    return entry, key


def modify(git_dir: Path, change: Callable[[dict[str, Any]], None]) -> None:
    """Read the file, apply `change` to its content, replace it atomically, under the write lock.
    Raises `StateError` on an `OSError` or when the lock is not taken within `WAIT_S`."""
    target = path(git_dir)
    try:
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        handle = (target.parent / LOCK).open("a+")
    except OSError as e:
        raise StateError(f"{target}: {e}") from e
    try:
        deadline = time.monotonic() + WAIT_S
        while not try_lock(handle):
            if time.monotonic() >= deadline:
                raise StateError(f"{target}: the write lock ({LOCK}) is held by another process")
            time.sleep(STEP_S)
        try:
            data = _read_again(source(git_dir))
            change(data)
            write_json(target, data)
            os.chmod(target, 0o600)
        except OSError as e:
            raise StateError(f"{target}: {e}") from e
        finally:
            unlock(handle)
    finally:
        handle.close()


def check_writable(git_dir: Path) -> None:
    """Write the file as it is: raises `StateError` when a write would fail."""
    modify(git_dir, lambda _data: None)


def set_key(git_dir: Path, key: str, read_key: str | None = None) -> None:
    """Record a new private key and when it was made, and with it the public read-only key when
    one is given (both in one write); the entries stay."""

    def put(data: dict[str, Any]) -> None:
        data["key"], data["created"] = key, clock.now()
        if read_key:
            data["read_key"] = read_key

    modify(git_dir, put)


def set_read_key(git_dir: Path, read_key: str) -> None:
    """Record the public read-only key when the file holds none (under the lock of `set_key`:
    a key made by another process meanwhile stays)."""

    def put(data: dict[str, Any]) -> None:
        if not data.get("read_key"):
            data["read_key"] = read_key

    modify(git_dir, put)


def migrate(git_dir: Path) -> None:
    """Once, at a Board's start: with `server.json` of an older build and no `board.json` (or an
    older one), write `board.json` from it, the entries under their new names, in one write.
    `server.json` stays (it serves the guard of `lock.py`). Raises `StateError` when the write
    fails."""
    if source(git_dir) != path(git_dir):
        check_writable(git_dir)


def build_source() -> str:
    """The build this process runs: the resolved folder of the loaded `chantier` package."""
    return Path(chantier.__file__).resolve().parent.as_posix()


def write_board(
    git_dir: Path,
    host: str,
    port: int,
    version: str,
    served: str,
    **extra: Any,
) -> None:
    """Record this process as the server that serves the folder; `extra`: its `files` mode
    (`notify` or `check`), its `stop_idle` seconds and its `forge: always`, when it has them."""
    entry = {
        "pid": os.getpid(),
        "host": host,
        "port": port,
        "version": version,
        "source": build_source(),
        "served": served,
        "started": clock.now(),
        **extra,
    }
    modify(git_dir, lambda data: data.__setitem__(BOARD, entry))
    _asserted[git_dir] = entry


def reassert_board(git_dir: Path, key: str, read_key: str = "") -> None:
    """From the server's tick: put back this process's `board` entry and the `key` and
    `read_key` if the file lost them (a write that began from a bad read). One cheap read when
    they are there."""
    entry = _asserted.get(git_dir)
    if entry is None or not key:
        return
    now = read(git_dir)
    if (
        now.get("key")
        and (now.get("read_key") or not read_key)
        and isinstance(now.get(BOARD), dict)
    ):
        return

    def put(data: dict[str, Any]) -> None:
        if not data.get("key"):
            data["key"], data["created"] = key, clock.now()
        if read_key and not data.get("read_key"):
            data["read_key"] = read_key
        if not isinstance(data.get(BOARD), dict):  # never over another process's entry
            data[BOARD] = entry

    modify(git_dir, put)


def recorded_other(git_dir: Path) -> int | None:
    """The PID of the live server that `board.json` records when it is not this process, else
    None: this process is then a stray, and never edits that entry."""
    entry = live_entry(git_dir, BOARD)
    pid = None if entry is None else entry.get("pid")
    return pid if isinstance(pid, int) and pid != os.getpid() else None


def set_board_files(git_dir: Path, mode: str) -> None:
    """The server's file watch moved to `mode` (a dying notification watch: `check`)."""

    def put(data: dict[str, Any]) -> None:
        entry = data.get(BOARD)
        if isinstance(entry, dict) and entry.get("pid") == os.getpid():
            entry["files"] = mode

    modify(git_dir, put)


def forge_record(version: str) -> dict[str, Any]:
    return {
        "pid": os.getpid(),
        "version": version,
        "source": build_source(),
        "started": clock.now(),
        "projects": {},
    }


def write_forge(git_dir: Path, record: dict[str, Any]) -> None:
    """Record this process as the forge reader."""
    modify(git_dir, lambda data: data.__setitem__(FORGE, json.loads(json.dumps(record))))


def write_plansync(git_dir: Path, record: dict[str, Any]) -> None:
    """Record this process as the planning sync (the whole entry, replaced)."""
    modify(git_dir, lambda data: data.__setitem__(PLANSYNC, json.loads(json.dumps(record))))


def remove_entry(git_dir: Path, name: str, pid: int) -> None:
    """Remove the entry when it still names this PID (a later process's entry stays)."""

    def drop(data: dict[str, Any]) -> None:
        entry = data.get(name)
        if isinstance(entry, dict) and entry.get("pid") == pid:
            del data[name]

    modify(git_dir, drop)


def other_version(record: dict[str, Any] | None, version: str) -> str | None:
    """The entry's version when it differs from `version`, else None."""
    found = (record or {}).get("version")
    return found if isinstance(found, str) and found != version else None


def other_build(record: dict[str, Any] | None, version: str, source: str) -> str | None:
    """The entry's `source` (or `UNKNOWN` when it holds none) when it is of `version` and runs
    another build than `source`, else None. Another version is `other_version`'s."""
    if record is None or record.get("version") != version:
        return None
    found = record.get("source")
    if found == source:
        return None
    return found if isinstance(found, str) and found else UNKNOWN
