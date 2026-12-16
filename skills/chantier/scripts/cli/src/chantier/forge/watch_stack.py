"""The watcher's reading of the open batch (`watch.py`): whether a batch is in flight, for its idle
end, and, for the Chief of Staff's watcher only, whether the project listens to issues (no idle end
then) and a stack left overdue (`stack_upkeep.overdue`), told once per CR and run. It reads the
record, the events and `issues.json` only: no git, no forge, no journal file, no server; it writes
nothing and messages no agent."""

from __future__ import annotations

from chantier import stack_upkeep
from chantier.board.seats import SEAT_CHECK_S
from chantier.core import clock, records
from chantier.core.errors import ChantierError
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.forge import batch_prs, listening
from chantier.forge import times as forge_times
from chantier.forge.watch_lines import OVERDUE_DIRECT, OVERDUE_FOREMAN, STACK_OVERDUE


class Look:
    """The batch in flight and the stack overdue lines held for the next block."""

    def __init__(self) -> None:
        self.batch_at: float | None = None  # the last read of the batch
        self.in_flight = False  # a batch in flight at that read (`batch_prs.followed_batch`)
        self.listening = False  # at that read, the Chief of Staff's watcher of a listening project
        self.flight_at: float | None = None  # the last moment it saw either
        self.told: set[str] = set()  # the CRs this run has told as overdue
        self.held: list[str] = []  # the lines waiting for the next block

    def read(self, repo: Repo, now: float, steering: bool) -> bool:
        """The batch in flight, read at most every `SEAT_CHECK_S`; the last moment it was seen.
        For the Chief of Staff's watcher (`steering`), at the same read, whether the project
        listens, and one line held for a stack overdue with a CR not told yet: True when it held
        one."""
        held = False
        if self.batch_at is None or now - self.batch_at >= SEAT_CHECK_S:
            self.batch_at = now
            try:  # a record it cannot read keeps it up: never "no batch"
                d = batch_prs.read_followed(repo)
                self.in_flight = d is not None
            except ChantierError:
                d, self.in_flight = None, True
            if steering:
                self.listening = listening.listening(repo)
            if steering and d is not None:
                held = self._overdue(repo, d)
        if self.in_flight or self.listening:
            self.flight_at = now
        return held

    def _overdue(self, repo: Repo, d: BatchRecord) -> bool:
        """One line for every overdue CR when one is not told yet; an unreadable record holds
        none, and the next look tries again."""
        if d.mode != "stack" or d.status != "running" or d.stack_agent:
            return False
        try:
            events = records.read_events(repo.store, repo.batches)  # the open batch's folder
            late = stack_upkeep.overdue(d, events, clock.now())
        except (OSError, ValueError, ChantierError):
            return False
        if late is None or not {x.id for x in late[0]} - self.told:
            return False
        tail = OVERDUE_DIRECT if d.steering == "direct" else OVERDUE_FOREMAN
        self.held.append(STACK_OVERDUE.format(words=stack_upkeep.overdue_words(*late), tail=tail))
        self.told |= {x.id for x in late[0]}
        return True

    def idle(
        self, now: float, started: float, last_new: float | None, woke_at: float | None
    ) -> bool:
        """No batch in flight, no listening, and `idle_end_s()` passed since the latest of its
        start, its last line that wakes and the last moment it saw a batch in flight or the
        listening."""
        if self.in_flight or self.listening or last_new is not None:
            return False
        since = max(started, woke_at or started, self.flight_at or started)
        return now - since >= forge_times.idle_end_s()

    def take(self) -> list[str]:
        """The held lines, emptied."""
        out, self.held = self.held, []
        return out
