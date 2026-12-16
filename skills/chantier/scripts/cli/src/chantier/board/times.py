"""A CR's times as the board's Gantt and time cards draw them,
derived from the batch's `events.jsonl` (already read once per state): nothing is recorded.
The Timeline also gets the slots used over time (`core/slot_series.py`)."""

from __future__ import annotations

from typing import Any

from chantier.core.cr_times import ended as _ended
from chantier.core.cr_times import last_event as _last
from chantier.core.ended import DONE
from chantier.core.no_pr import holds_no_place
from chantier.core.records import CrEntry, EventRecord
from chantier.core.slot_series import SlotInputs, series

END = "end"
STATE_KINDS = {"take", "round", "handback", "pr-draft", "cancel"}
ENDING_ORDERS = {"merged", "accept", "drop", "abandon"}


def _moves(e: EventRecord) -> bool:
    return e.kind in STATE_KINDS or (e.kind == "order" and e.order_kind in ENDING_ORDERS)


def _state_after(e: EventRecord) -> str | None:
    """The state that holds from this event, `END` where the bar ends, `None` if none changes."""
    if e.kind in {"take", "round"}:
        return "working"
    if e.kind == "handback":
        return {"blocked": "blocked", "ready": "draft", "merged": END}.get(e.result or "")
    if e.kind == "pr-draft":
        return "draft" if e.draft is not False else "ready"
    if e.kind == "cancel" or (e.kind == "order" and e.order_kind in ENDING_ORDERS):
        return END
    return None


def _segments(own: list[EventRecord], ended: str | None) -> list[dict[str, Any]]:
    """The periods the CR spent in a state, from its first `take`."""
    taken = [i for i, e in enumerate(own) if e.kind == "take"]
    segments: list[dict[str, Any]] = []
    for e in own[taken[0] :] if taken else []:
        state = _state_after(e)
        if state is None or (state == END and ended):
            continue  # the bar then closes at `ended`, below
        if segments and segments[-1]["to"] is None:
            if state == segments[-1]["state"]:
                continue
            segments[-1]["to"] = e.t
        if state != END:
            segments.append({"state": state, "from": e.t, "to": None})
    if ended and segments and segments[-1]["to"] is None:
        segments[-1]["to"] = ended
    return segments


def _findings(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A CR handed back with no PR waits as `findings` (findings ready), never as a PR in draft."""
    return [{**s, "state": "findings"} if s["state"] == "draft" else s for s in segments]


def _rounds(own: list[EventRecord], study: bool = False) -> list[dict[str, Any]]:
    """One entry per round: its coder time and the first inspector phase before the next round.
    A `study`'s round (with a PR) has no Coder: its entry says so."""
    mark = {"study": True} if study else {}
    rounds: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for e in own:
        if e.kind == "round":
            n = e.round if e.round is not None else (rounds[-1]["n"] + 1 if rounds else 1)
            current = None
            if n not in [r["n"] for r in rounds]:
                current = {"n": n, "coder_at": e.t, "inspector_at": None, **mark}
                rounds.append(current)
        elif (
            e.kind == "phase"
            and e.phase == "inspector"
            and current
            and current["inspector_at"] is None
        ):
            current["inspector_at"] = e.t
    return rounds


def cr_times(events: list[EventRecord], c: CrEntry) -> dict[str, Any]:
    """The CR's started and ended times, last state change, state segments, rounds and verdict."""
    own = [e for e in events if e.cr == c.id]
    take = next((e for e in own if e.kind == "take"), None)
    ended = _ended(own, c)
    moved = [e.t for e in own if _moves(e)]
    if ended and c.status in ("merged", DONE):
        moved.append(ended)
    verifier = _last(own, "phase", phase="verifier")
    verdict = _last(own, "verdict")
    return {
        "started_at": take.t if take else None,
        "ended_at": ended,
        "state_at": max(moved) if moved else None,
        "segments": _findings(_segments(own, ended))
        if holds_no_place(c)
        else _segments(own, ended),
        "rounds": _rounds(own, c.study_pr),
        "verifier_at": verifier.t if verifier else None,
        "verdict": verdict.result if verdict else None,
        "verdict_at": verdict.t if verdict else None,
    }


STEP_DETAIL_KINDS = {"gate", "review"}


def _step(e: EventRecord, round_kind: str) -> dict[str, Any] | None:
    """The step an event starts in a Driver's lane, or `None`: a round is `round_kind`'s."""
    if e.kind == "round":
        return {"kind": round_kind, "round": e.round, "start": e.t, "end": None, "detail": None}
    if e.kind == "phase" and e.phase:
        detail = e.note if e.phase in STEP_DETAIL_KINDS and e.note else None
        return {"kind": e.phase, "round": None, "start": e.t, "end": None, "detail": detail}
    return None


def _close(run: dict[str, Any], at: str, result: str | None = None) -> None:
    """End a run, and the step it holds open, at `at`."""
    run["end"] = at
    run["result"] = result
    if run["steps"] and run["steps"][-1]["end"] is None:
        run["steps"][-1]["end"] = at


def _driver_runs(
    own: list[EventRecord], ended: str | None, round_kind: str = "coder"
) -> list[dict[str, Any]]:
    """A CR's Driver runs: from a `take` to its `handback`, or to the CR's end with none; a step
    lasts until the next one of the run, or its return."""
    runs: list[dict[str, Any]] = []
    for e in own:
        open_ = runs[-1] if runs and runs[-1]["end"] is None else None
        if e.kind == "take":
            if open_:
                _close(open_, e.t)
            runs.append({"start": e.t, "end": None, "result": None, "steps": []})
        elif e.kind == "handback" and open_:
            _close(open_, e.t, e.result)
        elif open_ and (step := _step(e, round_kind)):
            last = open_["steps"][-1] if open_["steps"] else None
            if last and e.kind == "phase" and e.phase == round_kind == last["kind"]:
                continue  # the round event already started this step
            if last and last["end"] is None:
                last["end"] = e.t
            open_["steps"].append(step)
    if ended and runs and runs[-1]["end"] is None:
        _close(runs[-1], ended)
    return runs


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
            _close(open_, e.t)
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
        runs = _driver_runs(own, _ended(own, c), "study" if c.study_pr else "coder")
        if runs:
            lanes.append({"unit": c.id, "runs": runs, "ended": _ended(own, c)})
    units = dict.fromkeys(e.cr for e in events if e.kind == "agent" and e.cr)
    for unit in units:
        runs = _agent_runs([e for e in events if e.cr == unit])
        if runs:
            lanes.append({"unit": unit, "runs": runs, "ended": None})
    lanes.sort(key=lambda lane: lane["runs"][0]["start"])
    return {"lanes": lanes, "pauses": _pauses(events), "slots": series(events, slots)}
