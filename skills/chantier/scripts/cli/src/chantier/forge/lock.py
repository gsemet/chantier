"""The Chantier Board's election and the watchers' locks, in the git folder next to its
`board.json` (`state.py`).

`board-forge.lock` is taken with `core.files.try_lock` and never waited on: the OS releases it when
the holder exits or dies, so no stale lock exists. The holder is the Chantier Board
(`chantier board`), and no other process; a watcher never takes it. The forge reader's record is
the `forge` entry of `board.json`, written by the holder only.

The planning sync holds `board-sync.lock` the same way, and `board-sync.wake` is the file that
`sync now` and Chantier Web's button touch to start a cycle at once.

The guard of an older build: builds before this one named these files `hub.lock`, `writer.lock`
and `writer.wake` (and `server.json`), and read only those. So the Board's claim (`ForgeLock`)
also takes `hub.lock` and `writer.lock` for its whole life, and a start of this build that finds
either held by an older build's Board finds a Board running. An older build then starts no Board
and no planning sync while this one runs. These old files are never removed while it runs.

`issues.lock` is held while `issues.json` is read, changed and written (`issues_file.py`).

Each watcher also holds `watch-<project>/<session>.lock`, the same way: `watchers` lists the
sessions whose watcher of a project runs now. A seatless watcher (`watch --no-seat`) also holds
`<session>.noseat` beside it: it is no Site Manager's and no Foreman's, so `watchers` skips it
unless asked. The surface watch (`watch --surface`) is no project's watcher: it holds
`surface-watch/<session>.lock`, which no reader of `watchers` sees."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
from typing import IO

from chantier.core.files import try_lock, unlock

LOCK = "board-forge.lock"
SYNC_LOCK = "board-sync.lock"
SYNC_WAKE = "board-sync.wake"
OLD_LOCK = "hub.lock"  # an older build's election, held with `LOCK` as the guard
OLD_SYNC_LOCK = "writer.lock"  # an older build's planning sync lock, held with `LOCK` too
OLD_SYNC_WAKE = "writer.wake"
ISSUES_LOCK = "issues.lock"
WATCHER_SUFFIX = ".lock"
SEATLESS_SUFFIX = ".noseat"


def folder(git_dir: Path) -> Path:
    return git_dir / "chantier"


def migrate_files(git_dir: Path) -> None:
    """Once the Board holds its claim (no older build runs): `writer.wake` becomes
    `board-sync.wake` and `server.json.lock`, which no build holds now, goes. A file another
    process still holds stays (best effort)."""
    here = folder(git_dir)
    old_wake, new_wake = here / OLD_SYNC_WAKE, here / SYNC_WAKE
    with contextlib.suppress(OSError):
        if old_wake.exists() and not new_wake.exists():
            old_wake.replace(new_wake)
        elif old_wake.exists():
            old_wake.unlink()
    with contextlib.suppress(OSError):
        (here / "server.json.lock").unlink(missing_ok=True)


class _FileLock:
    """One handle on a lock file: `acquire` wins it or not, at once; `release` lets it go."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._file: IO[str] | None = None

    @property
    def held(self) -> bool:
        return self._file is not None

    def acquire(self) -> bool:
        if self._file is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        f = self.path.open("a+")
        if try_lock(f):
            self._file = f
            return True
        f.close()
        return False

    def release(self) -> None:
        f, self._file = self._file, None
        if f is not None:
            try:
                unlock(f)
            finally:
                f.close()


class _Guarded(_FileLock):
    """A lock and the older build's lock beside it, taken together or not at all."""

    def __init__(self, path: Path, *old: Path) -> None:
        super().__init__(path)
        self._old = [_FileLock(p) for p in old]

    def acquire(self) -> bool:
        if self.held:
            return True
        if not super().acquire():
            return False
        taken: list[_FileLock] = []
        for old in self._old:
            if not old.acquire():
                for got in taken:
                    got.release()
                super().release()
                return False
            taken.append(old)
        return True

    def release(self) -> None:
        for old in self._old:
            old.release()
        super().release()


class ForgeLock(_Guarded):
    """The Board's claim: `board-forge.lock`, with an older build's `hub.lock` and `writer.lock`
    held beside it. Its holder is the Board's forge reader loop, one per surface and machine."""

    def __init__(self, git_dir: Path) -> None:
        super().__init__(
            folder(git_dir) / LOCK, folder(git_dir) / OLD_LOCK, folder(git_dir) / OLD_SYNC_LOCK
        )


class PlanSyncLock(_FileLock):
    """The planning sync's lock: its holder is the Board's planning sync thread."""

    def __init__(self, git_dir: Path) -> None:
        super().__init__(folder(git_dir) / SYNC_LOCK)


class IssuesLock(_FileLock):
    """The lock of `issues.json`, held for one read, change and write."""

    def __init__(self, git_dir: Path) -> None:
        super().__init__(folder(git_dir) / ISSUES_LOCK)


def wake_path(git_dir: Path) -> Path:
    return folder(git_dir) / SYNC_WAKE


def wake(git_dir: Path) -> None:
    """Ask the planning sync for a cycle at once: touch `board-sync.wake`."""
    target = wake_path(git_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.touch()
    os.utime(target)


Own = _FileLock  # a watch's own lock, of any kind


class WatcherLock(_FileLock):
    """A watcher's lock, one file per project and session; its name is the record, nothing is
    written in it, and it is left in place when the watcher ends."""

    def __init__(self, git_dir: Path, project: str, session: str) -> None:
        super().__init__(watcher_folder(git_dir, project) / f"{session}{WATCHER_SUFFIX}")


class SeatlessLock(WatcherLock):
    """A seatless watcher's locks: its watcher's lock, and the mark that says it is seatless,
    taken before it and let go after it, so it never reads as another watcher's."""

    def __init__(self, git_dir: Path, project: str, session: str) -> None:
        super().__init__(git_dir, project, session)
        self._mark = _FileLock(watcher_folder(git_dir, project) / f"{session}{SEATLESS_SUFFIX}")

    def acquire(self) -> bool:
        self._mark.acquire()
        return super().acquire()

    def release(self) -> None:
        super().release()
        self._mark.release()


def surface_watch_folder(git_dir: Path) -> Path:
    return folder(git_dir) / "surface-watch"


class SurfaceLock(_FileLock):
    """The surface watch's: beside what it has told (`<session>.json`)."""

    def __init__(self, git_dir: Path, session: str) -> None:
        super().__init__(surface_watch_folder(git_dir) / f"{session}{WATCHER_SUFFIX}")


def watcher_folder(git_dir: Path, project: str) -> Path:
    return folder(git_dir) / f"watch-{project}"


def watchers(git_dir: Path, project: str, seatless: bool = False) -> list[str]:
    """The sessions that hold a watcher's lock of this project now, a seatless watcher's only
    with `seatless` (the planning sync's audience). It creates no file and no folder."""
    here = watcher_folder(git_dir, project)
    if not here.is_dir():
        return []
    return [
        path.stem
        for path in sorted(here.glob(f"*{WATCHER_SUFFIX}"))
        if _taken(path) and (seatless or not _taken(path.with_suffix(SEATLESS_SUFFIX)))
    ]


def _taken(path: Path) -> bool:
    """Whether a process holds this lock file now: the probe opens it and tries the lock; taken
    means none holds it, so it lets go at once. False with no file."""
    try:
        f = path.open("r+")
    except OSError:
        return False
    try:
        if not try_lock(f):
            return True
        unlock(f)
        return False
    finally:
        f.close()
