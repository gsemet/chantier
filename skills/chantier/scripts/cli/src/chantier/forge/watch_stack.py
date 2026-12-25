"""The watcher's reading of the open batch (`watch.py`): whether a batch is in flight, for its idle
end, and, for the Chief of Staff's watcher only, whether the project listens to issues (no idle end
then) and a stack left overdue (`stack_upkeep.overdue`), told once per CR and run, and a slot
left idle (`stack_upkeep.idle`), told once per episode and run, in any batch mode. It reads the
record, the events and `issues.json` only: no git, no forge, no journal file, no server; it writes
nothing and messages no agent."""

from __future__ import annotations

from chantier import stack_upkeep
from chantier.board.seats import SEAT_CHECK_S
from chantier.core import clock, environment_slots, records
from chantier.core.errors import ChantierError
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.forge import batch_prs, listening
from chantier.forge import times as forge_times
from chantier.forge.watch_lines import (
    IDLE_DIRECT,
    IDLE_FOREMAN,
    OVERDUE_DIRECT,
    OVERDUE_FOREMAN,
    SLOT_IDLE,
    STACK_OVERDUE,
)


class Look:
    """The batch in flight and the stack overdue lines held for the next block."""

    def __init__(self) -> None:
        self.batch_at: float | None = None  # the last read of the batch
        self.in_flight = False  # a batch in flight at that read (`batch_prs.followed_batch`)
        self.listening = False  # at that read, the Chief of Staff's watcher of a listening project
        self.flight_at: float | None = None  # the last moment it saw either
        self.told: set[str] = set()  # the CRs this run has told as overdue
        self.told_idle: set[str] = set()  # the episodes (their start) this run has told as idle
        self.was_stopped = False  # at the last read, a hold-back or stop kept a slot unfilled
        self.gone_at: str | None = None  # the moment it saw such a stop gone
        self.freed_at: dict[str, str] = {}  # each waiting CR, since it saw a slot freed for it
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
                if d is None or d.status != "running":
                    self.freed_at = {}  # a pause or an end: a freed slot is timed again
            except ChantierError:
                d, self.in_flight = None, True
            if steering:
                self.listening = listening.listening(repo)
            if steering and d is not None:
                held = self._overdue(repo, d)
                held = self._idle(repo, d) or held
        if self.in_flight or self.listening:
            self.flight_at = now
        return held

    def _idle(self, repo: Repo, d: BatchRecord) -> bool:
        """One line for a slot left idle, once per episode; a stop (the surface's hold-back, the
        budget or an amount) seen gone times `IDLE_MIN` again from then. Any batch mode."""
        from chantier.rails import slot_free  # noqa: PLC0415 - lazy pydantic

        if d.status != "running":
            self.was_stopped = False
            return False
        try:
            events = records.read_events(repo.store, repo.batches)
            stop = stack_upkeep.stopped(repo, d, events)
            if self.was_stopped and not stop:
                self.gone_at = clock.now()
            self.was_stopped = stop
            freed = environment_slots.freed(repo, d) if slot_free(d) else set()
            self.freed_at = {x: self.freed_at.get(x) or clock.now() for x in freed}
            late = stack_upkeep.idle(repo, d, events, clock.now(), self.gone_at, self.freed_at)
        except (OSError, ValueError, ChantierError):
            return False
        if late is None or late[1] in self.told_idle:
            return False
        tail = IDLE_DIRECT if d.steering == "direct" else IDLE_FOREMAN
        self.held.append(SLOT_IDLE.format(words=stack_upkeep.idle_words(*late), tail=tail))
        self.told_idle.add(late[1])
        return True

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
