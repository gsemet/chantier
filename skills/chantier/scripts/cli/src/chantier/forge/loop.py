"""The Chantier Board's forge reader loop: a thread of `chantier board` that tries
`board-forge.lock` (never
waiting) every `poll_s()` until it holds it, then runs `ForgeReader.cycle` whenever
`ForgeReader.due` says so and
a client observes the server (`observed`: the push loop's, or always for `--forge-always`); with
none, the forge reader keeps its lock and its entry, marked idle, and reads nothing.
`ForgeLoop.poll(now, observed)` takes the monotonic time, so a test drives it with no sleep and no
thread."""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable

from chantier import __version__
from chantier.core.repo import Repo
from chantier.forge import lock
from chantier.forge import times as forge_times
from chantier.forge.cycle import ForgeReader

JOIN_S = 5.0


class ForgeLoop:
    def __init__(
        self, repo: Repo, version: str = __version__, held: lock.ForgeLock | None = None
    ) -> None:
        """`held`: the lock the Board took at its start (the surface's claim), kept for life."""
        self.repo, self.version = repo, version
        self.lock = held or lock.ForgeLock(repo.git_dir)
        self.reader: ForgeReader | None = None

    def poll(self, now: float, observed: Callable[[], bool]) -> None:
        """One look: the election while the lock is not held, then the cycle when due and a
        client observes; idle otherwise (the first observer then gets a cycle at once)."""
        if self.reader is None and self.lock.acquire():
            self.reader = ForgeReader(self.repo, self.version)
        if self.reader is None:
            return
        if not observed():
            self.reader.set_idle(True)
        elif self.reader.due(now):
            self.reader.cycle(now)

    def note_error(self, e: Exception) -> None:
        """A cycle that raised: the error goes in the forge reader entry as a failed forge read's
        does."""
        if self.reader is not None:
            self.reader.note_error(e)

    def stop(self) -> None:
        """Remove the `forge` entry that names this process and release the lock."""
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        self.lock.release()


class ForgeThread:
    """`ForgeLoop` in a daemon thread. A loop that dies ends the server: `on_death` is called after
    an error line on stderr."""

    def __init__(
        self, loop: ForgeLoop, on_death: Callable[[], None], observed: Callable[[], bool]
    ) -> None:
        self.loop, self.on_death, self.observed = loop, on_death, observed
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, name="forge-reader", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        try:
            while True:
                try:
                    self.loop.poll(time.monotonic(), self.observed)
                except Exception as e:  # one bad cycle does not end the server
                    self.loop.note_error(e)
                if self._done.wait(forge_times.poll_s()):
                    return
        except Exception as e:
            print(
                f"board: the forge reader stopped: {' '.join(str(e).split()) or type(e).__name__}",
                file=sys.stderr,
                flush=True,
            )
            self.on_death()

    def stop(self) -> None:
        """Stop the thread, then release the lock and remove the `forge` entry."""
        self._done.set()
        if self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(JOIN_S)
        self.loop.stop()
