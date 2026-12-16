"""The board's Timeline: the lanes of the Driver runs, the stack driver and the QA drivers, the
pauses, and the slots used over time (`core/slot_series.py`). A CR's own times (`cr_times`) are
derived in `core/cr_times.py`, which `close` also writes into the batch record."""

from __future__ import annotations

from typing import Any

from chantier.core.cr_times import close_run, driver_runs, is_agent_lane
from chantier.core.cr_times import ended as _ended
from chantier.core.records import CrEntry, EventRecord
from chantier.core.slot_series import SlotInputs, series


def _agent_runs(own: list[EventRecord]) -> list[dict[str, Any]]:
    """The runs of the stack driver or a QA driver: an `agent` event sets one, the next ends it."""
    runs: list[dict[str, Any]] = []
    for e in own:
        if e.kind != "agent":
            continue
        open_ = runs[-1] if runs and runs[-1]["end"] is None else None
        if e.agent and not open_:
            runs.append({"start": e.t, "end": None, "result": None, "steps": []})
        elif not e.agent and open_:
            close_run(open_, e.t)
    return runs


def _pauses(events: list[EventRecord]) -> list[dict[str, Any]]:
    pauses: list[dict[str, Any]] = []
    for e in events:
        open_ = pauses[-1] if pauses and pauses[-1]["to"] is None else None
        if e.kind == "pause" and not open_:
            pauses.append({"from": e.t, "to": None})
        elif e.kind == "reopen" and open_:
            open_["to"] = e.t
    return pauses


def timeline(
    events: list[EventRecord], crs: list[CrEntry], slots: SlotInputs | None = None
) -> dict[str, Any]:
    """The Timeline tab's data: one lane per CR taken, the stack driver and each QA driver, in the
    order of their first start, each with its runs and steps; the batch's pauses; and its slots
    over time (`project`, and `surface` with a limit). Nothing but times, kinds, a step's detail
    and the counts of workers and slots (the batch's, the surface's and the other projects'
    total) leaves here: no agent, session, path or other project's name."""
    lanes: list[dict[str, Any]] = []
    for c in crs:
        own = [e for e in events if e.cr == c.id]
        runs = driver_runs(own, _ended(own, c), "study" if c.study_pr else "coder")
        if runs:
            lanes.append({"unit": c.id, "runs": runs, "ended": _ended(own, c)})
    units = dict.fromkeys(
        e.cr for e in events if e.kind == "agent" and e.cr and is_agent_lane(e.cr)
    )
    for unit in units:
        runs = _agent_runs([e for e in events if e.cr == unit])
        if runs:
            lanes.append({"unit": unit, "runs": runs, "ended": None})
    lanes.sort(key=lambda lane: lane["runs"][0]["start"])
    return {"lanes": lanes, "pauses": _pauses(events), "slots": series(events, slots)}
