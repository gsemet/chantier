"""What a batch's events say of one CR, for the rule of the takeable CRs (`words.takeable`) and for
its replay over time (`core/idle_slots.py`): one `Track` per CR, fed event by event, and the one
`ground` function that tells a blocked CR the Foreman can take back at once (a cleared CR).

The grounds, in the table's order: an `order return` of a CR the user had taken over, a round left
after a `rounds:` hand-back or granted after the latest blocked one, a wait cleared after it, an
`order unhold` of a CR held while working, a `context:` end (a second end of the same kind with
nothing new since the first is a question to the Site Manager, not a take). A CR still handed over
is never cleared."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

from chantier.core.records import EventRecord

ROUND, WAIT, UNHELD, CONTEXT = "round granted", "wait cleared", "unheld", "out of context"
ROUNDS_LEFT = "rounds left"  # a `rounds:` hand-back below the CR's limit
RETURNED = "returned by the user"
GONE = {"cancel"}  # the events that end a CR with no other word
ORDER_ENDS = {"merged": "merged", "accept": "done", "abandon": "cancelled", "drop": "cancelled"}
NEWS = {"round", "ship", "push", "verdict", "gate", "carry"}  # a head or a round: something new


class Ground(NamedTuple):
    word: str  # `RETURNED`, `ROUND`, `ROUNDS_LEFT`, `WAIT`, `UNHELD` or `CONTEXT`
    note: str  # the `--note` of the take, without the wait's words (the caller adds them)


def end_kind(note: str | None) -> tuple[str | None, bool]:
    """A blocked hand-back's context end: its kind (`context`, `closing`, None) and whether it
    counts as a real end (a `host asked the hand-back` does not, for the twice rule)."""
    text = " ".join((note or "").lower().split())
    if text.startswith("context: closing"):
        return "closing", True
    if text.startswith("context:"):
        return "context", not text.startswith("context: host asked")
    return None, False


@dataclass
class Track:
    """One CR's facts, from its own events and the batch's order events about it."""

    cr: str
    status: str = "queued"
    after: list[str] = field(default_factory=list)
    held: bool = False
    parked: bool = False
    handed: bool = False  # the user has taken it over (`order handover`)
    waiting: bool = False  # it waits for an environment (`take --later`), not taken since
    returned: str | None = None  # the handover an `order return` ended, not taken since
    unheld: bool = False  # an `order unhold` of a CR held while working, not taken since
    open_waits: set[str] = field(default_factory=set)
    clears: int = 0  # waits cleared since the latest blocked hand-back
    hb_t: str = ""  # the latest blocked hand-back's time, "" with none
    granted: bool = False  # `order rounds` since that hand-back
    spent: bool = False  # that hand-back was `rounds:`, while the block is its own
    limit: int | None = None  # the rounds the user granted
    round: int = 0
    context: str | None = None  # the kind of the latest hand-back, while the block is its own
    repeated: bool = False  # that end repeats the one before with nothing new
    events: list[EventRecord] = field(default_factory=list)  # all fed to it, in order
    _last_end: str | None = None
    _news: bool = False
    _note: bool = False

    def feed(self, e: EventRecord) -> None:
        """Take one event of the CR (or an order about it) into account."""
        self.events.append(e)
        k = e.kind
        if k == "add":
            self.status = "queued"
        elif k == "take":
            self.status, self.granted = "working", False
            self.parked = self.unheld = self.waiting = self.spent = False
            self.context = self.returned = None
        elif k == "handback":
            self._handback(e)
        elif k in {"hold", "unhold", "park"}:
            self._held(e)
        elif k in {"handover", "return"}:
            self._handed(e)
        elif k in {"wait", "environment-wait"}:
            self._wait(e)
        elif k == "order":
            self._order(e)
        elif k in GONE:
            self.status = "cancelled"
        elif k == "depends":
            self.after = [str(x) for x in (e.after or [])]
        else:
            self._news_of(e)

    def _held(self, e: EventRecord) -> None:
        if e.kind == "hold":
            self.held, self.context, self.spent = True, None, False
            if getattr(e, "from") == "working":
                self.status = "blocked"
        elif e.kind == "unhold":
            self.held, self.context = False, None
            self.unheld = self.status == "blocked"
        else:
            self.status, self.parked, self.context, self.spent = "blocked", True, None, False
            self.open_waits = {str(x) for x in (e.waits or [])}

    def _handed(self, e: EventRecord) -> None:
        self.status, self.context, self.spent = "blocked", None, False
        self.handed = e.kind == "handover"
        self.returned = None if self.handed else str(e.handover)

    def _news_of(self, e: EventRecord) -> None:
        """Something new since the latest end: a round, a note, a head."""
        if e.kind == "round":
            self.round = e.round if isinstance(e.round, int) else self.round
            self._news = True
        elif e.kind == "note":
            self._news = self._note = True
        elif e.kind in NEWS:
            self._news = True

    def _handback(self, e: EventRecord) -> None:
        if e.result != "blocked":
            self.status, self._news = "ready", True
            return
        self.status, self.hb_t = "blocked", e.t
        self.clears, self.granted = 0, False
        self.spent = " ".join((e.note or "").lower().split()).startswith("rounds:")
        self.open_waits |= {str(x) for x in (e.waits or [])}
        kind, real = end_kind(e.note)
        self.context = kind
        self.repeated = False
        if real:
            fresh = self._note if kind == "closing" else self._news
            self.repeated = self._last_end == kind and not fresh
            self._last_end = kind
        else:
            self._last_end = None
        self._news = self._note = False

    def _wait(self, e: EventRecord) -> None:
        if e.kind == "environment-wait":  # `take --later`: until a take
            self.waiting = True
        elif e.action == "add" and e.wait:
            self.open_waits.add(str(e.wait))
        elif e.action == "clear" and str(e.wait) in self.open_waits:
            self.open_waits.discard(str(e.wait))
            self.clears += 1

    def _order(self, e: EventRecord) -> None:
        kind = e.order_kind
        if kind in ORDER_ENDS:
            self.status = ORDER_ENDS[kind]
        elif kind == "rounds":
            self.granted = True
            text = str(e.note or "").strip()
            self.limit = int(text) if text.isdigit() else self.limit


def tracks_of(events: list[EventRecord]) -> dict[str, Track]:
    """Every CR's `Track`, from the events that name it, in order."""
    out: dict[str, Track] = {}
    for e in events:
        if e.cr:
            out.setdefault(e.cr, Track(e.cr)).feed(e)
    return out


def ground(  # noqa: PLR0913 - keyword-only reads of the record, named at the call
    t: Track,
    *,
    held: bool,
    open_waits: int,
    cleared: bool,
    unheld: bool,
    rounds: tuple[int, int],
    context: bool,
) -> Ground | None:
    """The ground a blocked CR is cleared on, else None. `held`, `open_waits` (how many), `cleared`
    (a wait cleared after the latest hand-back, from the record or the events), `unheld`, the CR's
    `rounds` (done, limit) and `context` (its block is a context end) are read by the caller; the
    rest is the track's. A CR held, handed over, or with a wait open is never cleared."""
    if held or open_waits or t.handed:
        return None
    if t.returned:  # whatever its rounds: the new Driver starts with the user's commits
        return Ground(RETURNED, f"resume: handover {t.returned} returned")
    if (t.granted or t.spent) and rounds[0] < rounds[1]:
        return Ground(ROUND if t.granted else ROUNDS_LEFT, "escalate: rounds")
    if cleared or unheld:
        return Ground(WAIT, "wait cleared") if cleared else Ground(UNHELD, "unhold")
    if context and t.context and not t.repeated:
        return Ground(CONTEXT, "resume: closing" if t.context == "closing" else "resume: context")
    return None
