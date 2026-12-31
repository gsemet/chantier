"""A batch's idle slots over time, from its `events.jsonl`: the stretches where a slot stood free
while a CR could have been taken (`status.words.takeable`'s rule, replayed). Pure: it reads no
file, no forge and no git; `retro draft` and the Site Manager's watcher (the alarm's start) read
it.

A moment counts when the batch is running, the slots series (`slot_series.series`) shows a slot
free (`used < total`, the total known and above 0) and the surface does not hold the project back
(`held_back`), and at least one CR is takeable: a queued CR that is not held, with every `after`
met (ready, merged or done, or, for no release, approved and verified at its pushed head), or a
blocked CR cleared on a ground (`takeable.ground`).

Not guessed, since the events do not hold them: a budget or amount stop, a slot another project's
batch reserved, and a past hold-back caused by a project whose batch has since closed (its events
are not read). A stretch with those counts as idle."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from chantier.core import clock
from chantier.core.heads import approved_and_verified
from chantier.core.records import BatchRecord, EventRecord
from chantier.core.rounds import rounds_cap
from chantier.core.slot_series import SlotInputs, series
from chantier.status.takeable import Track, ground

DONE = {"ready", "merged", "done"}  # the states in which a CR no longer holds its dependents


@dataclass
class Episode:
    """One idle stretch: when it began and ended, the CRs takeable during it, and the part of it
    (in seconds) with every slot free."""

    start: str
    end: str
    crs: list[str] = field(default_factory=list)
    all_free: int = 0

    def seconds(self) -> int:
        return int((clock.parse(self.end) - clock.parse(self.start)).total_seconds())


def _met(t: Track | None, early: bool) -> bool:
    """The `after` wait for `t`'s CR is over; `early`, as `rails.proven` says for a CR."""
    if t is None:
        return False
    if t.status in DONE:
        return True
    if not early or t.status not in {"working", "blocked"} or t.held or t.parked or t.handed:
        return False
    return any(e.kind == "ship" for e in t.events) and approved_and_verified(t.events)


def takeable_now(d: BatchRecord, tracks: dict[str, Track]) -> list[str]:
    """The takeable CRs after the events fed to `tracks`: cleared CRs first, then the queued ones,
    each group in batch order. A CR the record does not know is left out."""
    back: list[str] = []
    queued: list[str] = []
    for c in sorted(d.crs, key=lambda x: x.order):
        t = tracks.get(c.id)
        if t is None or t.waiting:
            continue
        if t.status == "queued" and not t.held and not t.open_waits:
            if all(_met(tracks.get(a), c.kind != "release") for a in t.after):
                queued.append(c.id)
        elif t.status == "blocked" and ground(
            t,
            held=t.held,
            open_waits=len(t.open_waits),
            cleared=t.clears > 0,
            unheld=t.unheld,
            rounds=(t.round, rounds_cap(d, t.limit or c.rounds)),
            context=t.context is not None,
        ):
            back.append(c.id)
    return back + queued


def _stretch_at(rows: list[dict[str, Any]], t: str) -> dict[str, Any] | None:
    for r in rows:
        if r["from"] <= t and (r["to"] is None or t < r["to"]):
            return r
    return None


def _groups(events: list[EventRecord]) -> list[tuple[str, list[EventRecord]]]:
    """The events grouped by their time, in order."""
    groups: list[tuple[str, list[EventRecord]]] = []
    for e in events:
        if groups and groups[-1][0] == e.t:
            groups[-1][1].append(e)
        else:
            groups.append((e.t, [e]))
    return groups


def _feed(state: dict[str, bool], tracks: dict[str, Track], group: list[EventRecord]) -> None:
    """Feed one moment's events: whether the batch runs, and each CR's track."""
    for ev in group:
        state["running"] = {"open": True, "reopen": True, "pause": False}.get(
            ev.kind, state["running"]
        )
        if ev.cr and ev.cr != "stack":
            tracks.setdefault(ev.cr, Track(ev.cr)).feed(ev)


def _free(row: dict[str, Any] | None) -> bool:
    """A slot stands free in this stretch and the surface does not hold the project back."""
    return bool(row and row["total"] and row["used"] < row["total"] and not row["held_back"])


def episodes(
    d: BatchRecord,
    events: list[EventRecord],
    given: SlotInputs | None,
    now: str,
    since: str | None = None,
) -> list[Episode]:
    """The idle episodes, oldest first; the last is open (its `end` is `now`, or the last event's
    time for a batch not running). One begun before `since` is cut there."""
    if not events:
        return []
    rows = series(events, given)["project"]
    stop = now if d.status == "running" else events[-1].t
    groups = _groups(events)
    marks = sorted({g[0] for g in groups} | {r["from"] for r in rows})
    tracks: dict[str, Track] = {}
    state = {"running": False}
    out: list[Episode] = []
    fed = 0
    for i, t in enumerate(marks):
        while fed < len(groups) and groups[fed][0] <= t:
            _feed(state, tracks, groups[fed][1])
            fed += 1
        end = marks[i + 1] if i + 1 < len(marks) else stop
        row = _stretch_at(rows, t)
        ids = takeable_now(d, tracks) if state["running"] and _free(row) and t < stop else []
        if not ids or row is None:
            continue
        if out and out[-1].end == t:
            last = out[-1]
            last.end = end
            last.crs += [x for x in ids if x not in last.crs]
        else:
            last = Episode(t, end, list(ids))
            out.append(last)
        if row["used"] == 0:  # only the part of the stretch inside the window counts
            inside = clock.parse(end) - clock.parse(max(t, since or t))
            last.all_free += max(0, int(inside.total_seconds()))
    return _cut(out, since)


def _cut(found: list[Episode], since: str | None) -> list[Episode]:
    """The episodes from `since`: one begun before it starts there (its `all_free` already counts
    only the part inside the window), one ended before it is out."""
    if not since:
        return found
    out = []
    for ep in found:
        if ep.end <= since:
            continue
        out.append(Episode(max(ep.start, since), ep.end, ep.crs, ep.all_free))
    return out


def open_since(found: list[Episode], now: str) -> Episode | None:
    """The episode still open at `now`, else None."""
    return found[-1] if found and found[-1].end == now else None
