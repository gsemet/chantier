"""A batch's workers over time, from its `events.jsonl`: the slots the Timeline draws, and the
surface's sum of them.

A worker counts as `rails.held` counts it: a CR in `working` (from its `take`, to its hand-back,
`hold`, `park`, `cancel` or end) and an open QA order (from `order qa`, to its `order-done`). The
stack driver holds none, and `order drop` frees nothing: the `cancel` that follows does. The batch's
own slots are the `open` event's `slots`, then each `order slots <n>` at the order itself; with
no `open` slots and no `order slots` they are the batch's current slots, else unknown (None).

Times are the events' own ISO strings and compare as text."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from typing import Any

from chantier.core.records import EventRecord

FREEING = {"handback", "hold", "park", "cancel", "handover"}
ENDING_ORDERS = {"merged", "accept", "abandon"}
Step = tuple[str, int, int | None]  # the time a change took effect, then workers and own slots
Line = tuple[str, int | None, int | None]  # a `config@1` line of `surface.slots`: time, old, new


@dataclass
class SlotInputs:
    """What `timeline` needs beyond this batch's events: its current slots, and the surface's."""

    total: int | None = None  # the batch's slots now
    limit: int | None = None  # `surface.slots` now, None: no cap
    others: list[list[EventRecord]] = field(default_factory=list)  # the other open batches' events
    lines: list[Line] = field(default_factory=list)  # the limit's history, oldest first


def whole(value: Any) -> int | None:
    """A whole number from an event field (`1`, `"1"`), else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _ends(e: EventRecord) -> bool:
    return e.kind == "order" and e.order_kind in ENDING_ORDERS


def steps(events: list[EventRecord], slots_now: int | None) -> list[Step]:
    """A batch's workers and slots at each event that moves them (the first event always)."""
    ordered = [e for e in events if e.kind == "order" and e.order_kind == "slots"]
    opened = next((e for e in events if e.kind == "open"), None)
    total = whole(opened.slots) if opened else None
    if total is None and not ordered:
        total = slots_now
    held: set[str] = set()
    out: list[Step] = []
    for e in events:
        if e.kind == "take" and e.cr:
            held.add(e.cr)
        elif e.cr and (e.kind in FREEING or _ends(e)):
            held.discard(e.cr)
        elif e.kind == "order" and e.order_kind == "qa" and e.order:
            held.add(f"qa:{e.order}")
        elif e.kind == "order-done" and e.order:
            held.discard(f"qa:{e.order}")
        elif e.kind == "order" and e.order_kind == "slots" and (n := whole(e.note)) is not None:
            total = n
        if not out or out[-1][1:] != (len(held), total):
            out.append((e.t, len(held), total))
    return out


def _at(points: list[Step], t: str) -> tuple[int, int | None]:
    """The workers and slots that hold at `t`: the last step at or before it, none before them."""
    i = bisect.bisect_right([p[0] for p in points], t)
    return (points[i - 1][1], points[i - 1][2]) if i else (0, None)


def _limit_at(t: str, lines: list[Line], now: int | None) -> int | None:
    """The surface's limit at `t`: the `new` of the latest line at or before it, the first line's
    `old` before them all, the current limit with no line."""
    if not lines:
        return now
    done = [x for x in lines if x[0] <= t]
    return done[-1][2] if done else lines[0][1]


def _merge(rows: list[tuple[str, dict[str, Any] | None]]) -> list[dict[str, Any]]:
    """The stretches `rows` (a start, and the values that hold from it, None: nothing served) make:
    each ends where the next starts, the last is open; neighbours with the same values are one."""
    out: list[dict[str, Any]] = []
    for i, (t, values) in enumerate(rows):
        if values is None:
            continue
        to = rows[i + 1][0] if i + 1 < len(rows) else None
        last = out[-1] if out else None
        if last and last["to"] == t and all(last[k] == v for k, v in values.items()):
            last["to"] = to
        else:
            out.append({"from": t, "to": to, **values})
    return out


def _rows(
    own: list[Any], others: list[list[Any]], now: SlotInputs, times: list[str]
) -> list[dict[str, Any]]:
    """The figures at each moment: this batch's `used` and `total`, the others' `others`, the
    surface's `limit` and whether it `capped` the project; the last moment is the open stretch."""
    rows: list[dict[str, Any]] = []
    for i, t in enumerate(times):
        used, total = _at(own, t)
        last = i == len(times) - 1
        if last and now.total is not None:
            total = now.total
        elsewhere = sum(_at(o, t)[0] for o in others)
        limit = now.limit if last else _limit_at(t, now.lines, now.limit)
        full = limit is not None and used + elsewhere >= limit
        capped = full and total is not None and used < total
        rows.append(
            {"t": t, "used": used, "total": total, "others": elsewhere, "limit": limit}
            | {"capped": capped}
        )
    return rows


def _surface_stretch(r: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    """The surface's figures of a moment, None where no limit was set."""
    if r["limit"] is None:
        return r["t"], None
    figures = {"used": r["used"] + r["others"], "total": r["limit"], "others": r["others"]}
    return r["t"], figures | {"capped": r["capped"]}


def series(events: list[EventRecord], given: SlotInputs | None = None) -> dict[str, Any]:
    """`{"project": [...], "surface": [...] | None}`: this batch's slots over time, and the
    surface's. The last stretch of each is open and shows the current slots and limit."""
    now = given or SlotInputs()
    own = steps(events, now.total)
    if not own:
        return {"project": [], "surface": None}
    others = [steps(x, None) for x in now.others]
    times = sorted(
        {p[0] for p in own}
        | {p[0] for o in others for p in o if p[0] > own[0][0]}
        | {x[0] for x in now.lines if x[0] > own[0][0]}
    )
    rows = _rows(own, others, now, times)
    project = _merge(
        [(r["t"], {"used": r["used"], "total": r["total"], "held_back": r["capped"]}) for r in rows]
    )
    surface = _merge([_surface_stretch(r) for r in rows])
    return {"project": project, "surface": surface or None}
