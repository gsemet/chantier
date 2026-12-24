"""A CR's times, by the one derivation the board's Gantt and time cards and the close's record
share: when it ended, its state periods, its rounds and its Driver runs."""

from __future__ import annotations

import re
from typing import Any

from chantier.core.ended import ABANDONED, DONE
from chantier.core.no_pr import holds_no_place
from chantier.core.records import CrEntry, EventRecord


def last_event(own: list[EventRecord], kind: str, **where: Any) -> EventRecord | None:
    """The latest event of that kind (with those attributes) among a CR's own events."""
    found = [e for e in own if e.kind == kind and all(getattr(e, k) == v for k, v in where.items())]
    return found[-1] if found else None


def _accepted(own: list[EventRecord], c: CrEntry) -> str | None:
    """When a done CR was accepted: its no-PR record's time, else its last `order accept`."""
    if c.no_pr is not None and c.no_pr.accepted:
        return c.no_pr.accepted
    accepted = last_event(own, "order", order_kind="accept")
    return accepted.t if accepted else None


def ended(own: list[EventRecord], c: CrEntry) -> str | None:
    """When the CR finished: merged, done, cancelled or abandoned; `None` for any other state."""
    if c.status == DONE:
        return _accepted(own, c)
    if c.status == "merged":
        if c.merged_at:
            return c.merged_at
        found = [
            e.t
            for e in (
                last_event(own, "handback", result="merged"),
                last_event(own, "order", order_kind="merged"),
            )
            if e
        ]
        return max(found) if found else None
    if c.status == ABANDONED:
        found_one = last_event(own, "order", order_kind="abandon")
        return found_one.t if found_one else None
    if c.status == "cancelled":
        found = [
            e.t
            for e in (last_event(own, "cancel"), last_event(own, "order", order_kind="drop"))
            if e
        ]
        return max(found) if found else None
    return None


END = "end"
STATE_KINDS = {"take", "round", "handback", "handover", "return", "pr-draft", "cancel"}
ENDING_ORDERS = {"merged", "accept", "drop", "abandon"}


def _moves(e: EventRecord) -> bool:
    return e.kind in STATE_KINDS or (e.kind == "order" and e.order_kind in ENDING_ORDERS)


def _state_after(e: EventRecord) -> str | None:
    """The state that holds from this event, `END` where the bar ends, `None` if none changes."""
    if e.kind in {"take", "round", "handover", "return"}:
        return {"handover": "handover", "return": "blocked"}.get(e.kind, "working")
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
    end = ended(own, c)
    moved = [e.t for e in own if _moves(e)]
    if end and c.status in ("merged", DONE):
        moved.append(end)
    verifier = last_event(own, "phase", phase="verifier")
    verdict = last_event(own, "verdict")
    return {
        "started_at": take.t if take else None,
        "ended_at": end,
        "state_at": max(moved) if moved else None,
        "segments": _findings(_segments(own, end)) if holds_no_place(c) else _segments(own, end),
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


def close_run(run: dict[str, Any], at: str, result: str | None = None) -> None:
    """End a run, and the step it holds open, at `at`."""
    run["end"] = at
    run["result"] = result
    if run["steps"] and run["steps"][-1]["end"] is None:
        run["steps"][-1]["end"] = at


def driver_runs(
    own: list[EventRecord], ended: str | None, round_kind: str = "coder"
) -> list[dict[str, Any]]:
    """A CR's Driver runs: from a `take` to its `handback`, or to the CR's end with none; a step
    lasts until the next one of the run, or its return."""
    runs: list[dict[str, Any]] = []
    for e in own:
        open_ = runs[-1] if runs and runs[-1]["end"] is None else None
        if e.kind == "take":
            if open_:
                close_run(open_, e.t)
            runs.append({"start": e.t, "end": None, "result": None, "steps": []})
        elif e.kind == "handback" and open_:
            close_run(open_, e.t, e.result)
        elif open_ and (step := _step(e, round_kind)):
            last = open_["steps"][-1] if open_["steps"] else None
            if last and e.kind == "phase" and e.phase == round_kind == last["kind"]:
                continue  # the round event already started this step
            if last and last["end"] is None:
                last["end"] = e.t
            open_["steps"].append(step)
    if ended and runs and runs[-1]["end"] is None:
        close_run(runs[-1], ended)
    return runs


# The units whose lane comes from `agent` events: the stack driver and the QA orders. A CR's lane
# comes from its Driver runs alone (the web client's `isAgentLane` keeps the same rule).
def is_agent_lane(unit: str) -> bool:
    return unit == "stack" or re.fullmatch(r"O-\d+", unit) is not None


def record_times(events: list[EventRecord], c: CrEntry) -> dict[str, Any]:
    """The CR's times as its batch record keeps them: only times, states, round numbers, step
    kinds, the hand-back word and the verdict word; no note, agent, session, model or path. A step's
    end is the next step's start (or the run's end), so it is not kept."""
    own = [e for e in events if e.cr == c.id]
    found = cr_times(events, c)
    runs = driver_runs(own, found["ended_at"], "study" if c.study_pr else "coder")
    return {
        **{k: found[k] for k in ("segments", "rounds", "verifier_at", "verdict", "verdict_at")},
        "runs": [
            {
                "start": r["start"],
                "end": r["end"],
                "result": r["result"],
                "steps": [
                    {"kind": s["kind"], "round": s["round"], "start": s["start"]}
                    for s in r["steps"]
                ],
            }
            for r in runs
        ],
    }
