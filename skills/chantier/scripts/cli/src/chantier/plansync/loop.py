"""The planning sync's loop: the election of `board-sync.lock` (never waited on), then
`PlanSync.cycle` whenever `PlanSync.due` says so or `board-sync.wake` is newer than the last cycle's
start.
`PlanSyncLoop.poll(now)` takes the monotonic time, so a test drives it with no sleep and no thread.
At the end, one final cycle limited to 30 s, then the entry goes and the lock is let go."""

from __future__ import annotations

import sys
import threading
import time

from chantier import __version__
from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import lock
from chantier.plansync import record, times
from chantier.plansync.cycle import PlanSync

JOIN_S = times.FINAL_S + 5.0


class PlanSyncLoop:
    def __init__(self, repo: Repo, version: str = __version__) -> None:
        self.repo, self.version = repo, version
        self.lock = lock.PlanSyncLock(repo.git_dir)
        self.plansync: PlanSync | None = None
        self.failed: PlanSync | None = None  # a planning sync that died: its `stopped` entry stays
        self._busy = threading.Lock()  # a cycle runs: the final one waits for it
        self._cycle_wall = 0.0  # the wall time of the last cycle's start

    def start(self) -> str | None:
        """Take the lock and write the entry; None on success, else why this process is not the
        planning sync (the lock is held by another process on this machine)."""
        if self.plansync is not None:
            return None
        try:
            held = self.lock.acquire()
        except OSError as e:
            return f"{self.lock.path}: {e}"
        if not held:
            return (
                "another process on this machine holds the planning sync's lock "
                f"({self.lock.path.name})"
            )
        self._cycle_wall = time.time()
        self.plansync = PlanSync(self.repo, self.version)
        return None

    def _asked(self) -> bool:
        try:
            return lock.wake_path(self.repo.git_dir).stat().st_mtime > self._cycle_wall
        except OSError:
            return False

    def poll(self, now: float) -> None:
        """One look: the election while the lock is not held, then the cycle when due or asked."""
        if self.plansync is None and self.start() is not None:
            return
        plansync = self.plansync
        if plansync is None:
            return
        asked = self._asked()
        if asked or plansync.due(now):
            with self._busy:
                self._cycle_wall = time.time()
                plansync.cycle(now, asked=asked)

    def note_error(self, e: Exception) -> None:
        if self.plansync is not None:
            self.plansync.note_error(e)

    def _final(self) -> None:
        plansync = self.plansync
        if plansync is None:
            return
        with self._busy:
            try:
                plansync.cycle(time.monotonic(), final=True)
            except Exception as e:  # the entry says why; the stop goes on
                plansync.note_error(e)

    def stop(self) -> None:
        """The final cycle, limited to `FINAL_S`; then remove the `plansync` entry that names this
        process and release the lock. What the cycle did not push stays committed."""
        if self.plansync is None:
            self.abort()  # a dead planning sync's `stopped` entry goes with the server
            return
        if self.plansync is not None:
            runner = threading.Thread(target=self._final, name="plansync-final", daemon=True)
            runner.start()
            runner.join(times.FINAL_S)
            self.abort()

    def abort(self) -> None:
        """No more cycle: remove the entry and release the lock."""
        for plansync in (self.plansync, self.failed):
            if plansync is not None:
                plansync.close()
        self.plansync = self.failed = None
        self.lock.release()

    def fail(self, why: str) -> None:
        """The loop died: no more cycle, the lock is let go, and the entry stays, `stopped`, with
        the reason, until the server's end (`abort`), so reads say why writes are refused."""
        plansync = self.plansync
        if plansync is not None:
            plansync.record.update(
                state=record.STOPPED,
                reason="plansync-stopped",
                text=record.cut(why),
                since=clock.now(),
            )
            plansync.publish()
            self.failed, self.plansync = plansync, None
        self.lock.release()


class PlanSyncThread:
    """`PlanSyncLoop` in a daemon thread. A loop that dies leaves the server serving: its entry is
    turned `stopped` with its reason (so writes are refused) after an error line on stderr."""

    def __init__(self, loop: PlanSyncLoop) -> None:
        self.loop = loop
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, name="planning-sync", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        try:
            while True:
                try:
                    self.loop.poll(time.monotonic())
                except Exception as e:  # one bad cycle does not end the planning sync
                    self.loop.note_error(e)
                if self._done.wait(times.poll_s()):
                    return
        except Exception as e:
            why = " ".join(str(e).split()) or type(e).__name__
            print(f"board: the planning sync stopped: {why}", file=sys.stderr, flush=True)
            self.loop.fail(why)

    def stop(self) -> None:
        """Stop the thread, then run the final cycle, remove the entry and release the lock."""
        self._done.set()
        if self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(JOIN_S)
        self.loop.stop()
