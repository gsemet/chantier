"""The board's per-CR times (Gantt segments, rounds), derived from events."""

from __future__ import annotations

from typing import Any

import pytest

from chantier.board.times import timeline
from chantier.core.cr_times import cr_times
from chantier.core.records import CrEntry, EventRecord


def ev(t: str, kind: str, **fields: Any) -> EventRecord:
    return EventRecord(t=f"2026-06-18T{t}Z", actor="x", kind=kind, cr="CR-1", **fields)


OPENED = 3


def at(t: str) -> str:
    return f"2026-06-18T{t}Z"


def seg(state: str, a: str, b: str | None) -> dict[str, Any]:
    return {"state": state, "from": at(a), "to": at(b) if b else None}


MERGED_FULL = [
    ev("09:00:00", "add", origin="x/1-inbox/a"),
    ev("09:01:00", "take"),
    ev("09:02:00", "round", round=1),
    ev("09:10:00", "phase", phase="inspector"),
    ev("09:20:00", "handback", result="blocked"),
    ev("09:30:00", "take"),
    ev("09:31:00", "round", round=2),
    ev("09:40:00", "handback", result="ready"),
    ev("09:41:00", "pr-draft", draft=False),
    ev("09:50:00", "phase", phase="verifier"),
    ev("09:55:00", "verdict", result="pass"),
    ev("10:00:00", "order", order_kind="merged"),
]

CASES: dict[str, tuple[list[EventRecord], CrEntry, dict[str, Any]]] = {
    "merged-at": (
        MERGED_FULL,
        CrEntry(id="CR-1", status="merged", merged_at=at("10:05:00")),
        {
            "started_at": at("09:01:00"),
            "ended_at": at("10:05:00"),
            "state_at": at("10:05:00"),
            "segments": [
                seg("working", "09:01:00", "09:20:00"),
                seg("blocked", "09:20:00", "09:30:00"),
                seg("working", "09:30:00", "09:40:00"),
                seg("draft", "09:40:00", "09:41:00"),
                seg("ready", "09:41:00", "10:05:00"),
            ],
            "rounds": [
                {"n": 1, "coder_at": at("09:02:00"), "inspector_at": at("09:10:00")},
                {"n": 2, "coder_at": at("09:31:00"), "inspector_at": None},
            ],
            "verifier_at": at("09:50:00"),
            "verdict": "pass",
            "verdict_at": at("09:55:00"),
        },
    ),
    "order-merged": (
        [ev("09:01:00", "take"), ev("09:30:00", "order", order_kind="merged")],
        CrEntry(id="CR-1", status="merged"),
        {"ended_at": at("09:30:00"), "segments": [seg("working", "09:01:00", "09:30:00")]},
    ),
    "handback-merged": (
        [ev("09:01:00", "take"), ev("09:30:00", "handback", result="merged")],
        CrEntry(id="CR-1", status="merged"),
        {"ended_at": at("09:30:00"), "segments": [seg("working", "09:01:00", "09:30:00")]},
    ),
    "cancelled": (
        [ev("09:01:00", "take"), ev("09:30:00", "cancel")],
        CrEntry(id="CR-1", status="cancelled"),
        {
            "ended_at": at("09:30:00"),
            "state_at": at("09:30:00"),
            "segments": [seg("working", "09:01:00", "09:30:00")],
        },
    ),
    "dropped": (
        [ev("09:01:00", "take"), ev("09:30:00", "order", order_kind="drop")],
        CrEntry(id="CR-1", status="cancelled"),
        {"ended_at": at("09:30:00"), "segments": [seg("working", "09:01:00", "09:30:00")]},
    ),
    "never-taken": (
        [ev("09:00:00", "add")],
        CrEntry(id="CR-1"),
        {
            "started_at": None,
            "ended_at": None,
            "state_at": None,
            "segments": [],
            "rounds": [],
            "verdict": None,
        },
    ),
    "retake": (
        [ev("09:01:00", "take"), ev("09:20:00", "take", restart=True)],
        CrEntry(id="CR-1", status="working"),
        {"started_at": at("09:01:00"), "segments": [seg("working", "09:01:00", None)]},
    ),
    "blocked-retaken": (
        [
            ev("09:01:00", "take"),
            ev("09:10:00", "handback", result="blocked"),
            ev("09:20:00", "take"),
        ],
        CrEntry(id="CR-1", status="working"),
        {
            "ended_at": None,
            "segments": [
                seg("working", "09:01:00", "09:10:00"),
                seg("blocked", "09:10:00", "09:20:00"),
                seg("working", "09:20:00", None),
            ],
        },
    ),
    "handed-back-open": (
        [
            ev("09:01:00", "take"),
            ev("09:10:00", "handback", result="ready"),
            ev("09:15:00", "phase", phase="pr"),
        ],
        CrEntry(id="CR-1", status="ready"),
        {
            "ended_at": None,
            "state_at": at("09:10:00"),
            "segments": [seg("working", "09:01:00", "09:10:00"), seg("draft", "09:10:00", None)],
        },
    ),
    "pr-draft-state-at": (
        [
            ev("09:01:00", "take"),
            ev("09:10:00", "pr-draft", draft=True),
            ev("09:15:00", "phase", phase="gate"),
        ],
        CrEntry(id="CR-1", status="working"),
        {"state_at": at("09:10:00")},
    ),
    "round-no-inspector": (
        [
            ev("09:01:00", "take"),
            ev("09:02:00", "round", round=1),
            ev("09:30:00", "round", round=2),
        ],
        CrEntry(id="CR-1", status="working"),
        {
            "rounds": [
                {"n": 1, "coder_at": at("09:02:00"), "inspector_at": None},
                {"n": 2, "coder_at": at("09:30:00"), "inspector_at": None},
            ]
        },
    ),
    "study-with-pr": (
        [ev("09:01:00", "take"), ev("09:02:00", "round", round=1)],
        CrEntry(id="CR-1", status="working", kind="study", study_pr=True),
        {"rounds": [{"n": 1, "coder_at": at("09:02:00"), "inspector_at": None, "study": True}]},
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_cr_times(name: str) -> None:
    events, entry, expected = CASES[name]
    times = cr_times(events, entry)
    assert {k: times[k] for k in expected} == expected


def other(t: str, kind: str, cr: str | None, **fields: Any) -> EventRecord:
    return EventRecord(t=at(t), actor="x", kind=kind, cr=cr, **fields)


def step(kind: str, a: str, b: str | None, n: int | None = None, d: str | None = None) -> Any:
    return {"kind": kind, "round": n, "start": at(a), "end": at(b) if b else None, "detail": d}


def run(a: str, b: str | None, result: str | None, steps: list[Any]) -> dict[str, Any]:
    return {"start": at(a), "end": at(b) if b else None, "result": result, "steps": steps}


TIMELINES: dict[str, tuple[list[EventRecord], list[CrEntry], list[Any], list[Any]]] = {
    "start-steps-return": (
        [
            ev("09:00:00", "take"),
            ev("09:02:00", "round", round=1),
            ev("09:02:00", "phase", phase="coder"),
            ev("09:10:00", "phase", phase="gate", note="long"),
            ev("09:20:00", "handback", result="ready"),
        ],
        [CrEntry(id="CR-1", status="ready")],
        [
            {
                "unit": "CR-1",
                "ended": None,
                "runs": [
                    run(
                        "09:00:00",
                        "09:20:00",
                        "ready",
                        [
                            step("coder", "09:02:00", "09:10:00", 1),
                            step("gate", "09:10:00", "09:20:00", d="long"),
                        ],
                    )
                ],
            }
        ],
        [],
    ),
    "study-with-pr-has-no-coder": (
        [
            ev("09:00:00", "take"),
            ev("09:02:00", "round", round=1),
            ev("09:02:00", "phase", phase="study"),
        ],
        [CrEntry(id="CR-1", status="working", kind="study", study_pr=True)],
        [
            {
                "unit": "CR-1",
                "ended": None,
                "runs": [run("09:00:00", None, None, [step("study", "09:02:00", None, 1)])],
            }
        ],
        [],
    ),
    "open-run-open-step": (
        [ev("09:00:00", "take"), ev("09:05:00", "phase", phase="inspector")],
        [CrEntry(id="CR-1", status="working")],
        [
            {
                "unit": "CR-1",
                "ended": None,
                "runs": [run("09:00:00", None, None, [step("inspector", "09:05:00", None)])],
            }
        ],
        [],
    ),
    "second-take-after-blocked": (
        [
            ev("09:00:00", "take"),
            ev("09:10:00", "handback", result="blocked"),
            ev("09:30:00", "take"),
            ev("09:31:00", "phase", phase="rebase"),
        ],
        [CrEntry(id="CR-1", status="working")],
        [
            {
                "unit": "CR-1",
                "ended": None,
                "runs": [
                    run("09:00:00", "09:10:00", "blocked", []),
                    run("09:30:00", None, None, [step("rebase", "09:31:00", None)]),
                ],
            }
        ],
        [],
    ),
    "cancelled-no-handback": (
        [ev("09:00:00", "take"), ev("09:05:00", "phase", phase="coder"), ev("09:30:00", "cancel")],
        [CrEntry(id="CR-1", status="cancelled")],
        [
            {
                "unit": "CR-1",
                "ended": at("09:30:00"),
                "runs": [
                    run("09:00:00", "09:30:00", None, [step("coder", "09:05:00", "09:30:00")])
                ],
            }
        ],
        [],
    ),
    "stack-and-qa-runs": (
        [
            other("09:00:00", "agent", "stack", agent="a1"),
            other("09:07:00", "agent", "stack", agent=None),
            other("09:10:00", "agent", "O-1", agent="q1"),
            other("09:12:00", "agent", "stack", agent="a2"),
        ],
        [],
        [
            {
                "unit": "stack",
                "ended": None,
                "runs": [run("09:00:00", "09:07:00", None, []), run("09:12:00", None, None, [])],
            },
            {"unit": "O-1", "ended": None, "runs": [run("09:10:00", None, None, [])]},
        ],
        [],
    ),
    "a-cr-is-one-lane-beside-the-stack-and-qa": (
        [
            ev("09:00:00", "take"),
            ev("09:02:00", "phase", phase="coder"),
            ev("09:02:00", "agent", agent="d1"),
            other("09:03:00", "agent", "stack", agent="a1"),
            other("09:04:00", "agent", "O-1", agent="q1"),
        ],
        [CrEntry(id="CR-1", status="working")],
        [
            {
                "unit": "CR-1",
                "ended": None,
                "runs": [run("09:00:00", None, None, [step("coder", "09:02:00", None)])],
            },
            {"unit": "stack", "ended": None, "runs": [run("09:03:00", None, None, [])]},
            {"unit": "O-1", "ended": None, "runs": [run("09:04:00", None, None, [])]},
        ],
        [],
    ),
    "a-cr-with-an-agent-and-no-take-has-no-lane": (
        [ev("09:02:00", "agent", agent="d1")],
        [CrEntry(id="CR-1", status="working")],
        [],
        [],
    ),
    "pauses": (
        [
            other("09:00:00", "pause", None),
            other("09:50:00", "reopen", None),
            other("10:00:00", "pause", None),
        ],
        [],
        [],
        [{"from": at("09:00:00"), "to": at("09:50:00")}, {"from": at("10:00:00"), "to": None}],
    ),
    "no-event": ([], [CrEntry(id="CR-1")], [], []),
}


@pytest.mark.parametrize("name", TIMELINES)
def test_timeline(name: str) -> None:
    events, entries, lanes, pauses = TIMELINES[name]
    got = timeline(events, entries)
    got.pop("slots")
    assert got == {"lanes": lanes, "pauses": pauses}
