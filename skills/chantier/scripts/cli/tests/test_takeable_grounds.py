"""The take line of a blocked CR the Foreman can take back at once: one test per ground
(`status/takeable.ground`), its `--note`, and its place before the queued CRs."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest
from test_stack_first_ready import READY, back
from test_stack_first_ready import batch as stack

from chantier.core import surface_words
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.stack_final import holds
from chantier.stack_words import FINAL
from chantier.status.due import _takes
from chantier.status.words import takeable

REPO = cast(Repo, SimpleNamespace(config={"default_branch": "main"}))
T0, T1, T2 = "2026-12-01T10:00:00Z", "2026-12-01T10:10:00Z", "2026-12-01T10:20:00Z"
WAIT = {"id": "W-1", "type": "merge", "ref": "PR 9", "since": T0}


def ev(kind: str, t: str, cr: str = "CR-2", **kw: Any) -> EventRecord:
    return EventRecord(t=t, actor="foreman", kind=kind, cr=cr, **kw)


def blocked(t: str, note: str | None = None) -> EventRecord:
    return ev("handback", t, result="blocked", note=note)


def rounds(t: str, n: str = "5") -> EventRecord:
    return ev("order", t, order_kind="rounds", note=n)


def batch(second: dict[str, Any], *more: CrEntry, **kw: Any) -> BatchRecord:
    crs = [
        CrEntry(id="CR-1", status="working", order=1),
        CrEntry(id="CR-2", status="blocked", order=2, **second),
        *more,
    ]
    return BatchRecord(id="batch-01", mode="parallel", status="running", slots=2, crs=crs, **kw)


def line(d: BatchRecord, events: list[EventRecord], monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(surface_words, "take_held_back", lambda *a, **k: None)
    items = _takes(REPO, d, events)
    assert len(items) == 1 and items[0].kind == "take"
    return items[0].text


GRANTED = (
    {"round": 3, "rounds": 5},
    [blocked(T0), rounds(T1)],
    "round granted",
    "escalate: rounds",
)
EXCEPTION = (
    {"round": 3, "rounds": 5},
    [ev("order", T0, order_kind="note", note="rounds exception: x"), blocked(T1), rounds(T2)],
    "round granted",
    "escalate: rounds",  # an exception note older than the hand-back no longer counts
)
LIVE_EXCEPTION = (
    {"round": 3, "rounds": 5},
    [blocked(T0), ev("order", T1, order_kind="note", note="rounds exception: x"), rounds(T2)],
    "round granted",
    "rounds exception: x",
)
CLEARED = (
    {"waits": [{**WAIT, "cleared_at": T2}], "blocked_reason": "parked: PR"},
    [blocked(T1)],
    "wait cleared",
    "wait cleared: W-1 merge on PR 9 since 10:00",
)
UNHELD = ({"blocked_reason": "unheld: user"}, [blocked(T0)], "unheld", "unhold: user")
CONTEXT = (
    {"blocked_reason": "context: window full"},
    [blocked(T0, "context: window full")],
    "out of context",
    "resume: context",
)


@pytest.mark.parametrize(
    ("fields", "events", "ground", "note"),
    [GRANTED, EXCEPTION, LIVE_EXCEPTION, CLEARED, UNHELD, CONTEXT],
    ids=["granted", "old exception", "live exception", "cleared", "unheld", "context"],
)
def test_each_ground_gives_one_take_line_with_its_note(
    fields: dict[str, Any],
    events: list[EventRecord],
    ground: str,
    note: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = line(batch(fields), events, monkeypatch)
    assert f"CR-2 (cleared: {ground})" in text and f'--note "{note}"' in text
    assert "`take CR-2 --note" in text


@pytest.mark.parametrize(
    ("fields", "events"),
    [
        ({"round": 5, "rounds": 5}, [blocked(T0), rounds(T1)]),  # the grant is spent
        ({"round": 3, "rounds": 5, "held": "O-1"}, [blocked(T0), rounds(T1)]),  # held
        ({"waits": [{**WAIT}], "blocked_reason": "parked: PR"}, [blocked(T0)]),  # wait open
        ({"waits": [{**WAIT, "cleared_at": T0}]}, [blocked(T1)]),  # cleared before the hand-back
        ({"blocked_reason": "context: x"}, [blocked(T0, "context: x"), blocked(T1, "context: x")]),
        ({"blocked_reason": "question: which?"}, [blocked(T0)]),  # nobody's word is given
    ],
    ids=["spent", "held", "open wait", "old clear", "second context end", "question"],
)
def test_a_blocked_cr_without_a_ground_is_not_taken_back(
    fields: dict[str, Any], events: list[EventRecord]
) -> None:
    assert takeable(batch(fields), events) == []


def test_a_cleared_cr_comes_before_the_queued_ones() -> None:
    queued = CrEntry(id="CR-3", status="queued", order=0)
    d = batch({"blocked_reason": "unheld: user"}, queued)
    assert [(t.cr, t.why) for t in takeable(d, [blocked(T0)])] == [
        ("CR-2", "unheld"),
        ("CR-3", "queued"),
    ]


def story(*more: EventRecord) -> list[EventRecord]:
    """CR-1 working, CR-2 taken then handed back blocked, CR-3 queued, then `more`."""
    return [
        ev("add", T0, "CR-1"),
        ev("add", T0, "CR-2"),
        ev("add", T0, "CR-3"),
        ev("take", T0, "CR-1"),
        ev("take", T0, "CR-2"),
        ev("round", T0, "CR-2", round=1),
        ev("round", T0, "CR-2", round=2),
        ev("round", T0, "CR-2", round=3),
        blocked(T1, None),
        *more,
    ]


REPLAYED = [
    ({"round": 3, "rounds": 5}, [rounds(T2)], {}),
    ({"round": 3}, [rounds(T2, "x")], {}),  # a grant with no number: the batch's limit
    (
        {"waits": [{**WAIT, "cleared_at": T2}]},
        [
            ev("wait", T1, "CR-2", action="add", wait="W-1"),
            ev("wait", T2, "CR-2", action="clear", wait="W-1"),
        ],
        {},
    ),
    ({"waits": [WAIT]}, [ev("wait", T1, "CR-2", action="add", wait="W-1")], {}),
    (
        {"held": "O-1"},
        [ev("hold", T2, "CR-2", **{"from": "blocked"})],
        {},
    ),
    ({"blocked_reason": "unheld: user"}, [ev("unhold", T2, "CR-2")], {}),
    ({"blocked_reason": "context: x"}, [], {}),
    ({}, [], {"after": ["CR-2"]}),  # CR-3 waits for the blocked CR-2
    ({"blocked_reason": "question: x"}, [], {}),
]


@pytest.mark.parametrize(("fields", "more", "third"), REPLAYED)
def test_the_replay_of_the_events_agrees_with_the_live_list(
    fields: dict[str, Any], more: list[EventRecord], third: dict[str, Any]
) -> None:
    """`idle_slots.takeable_now`, the derived list of the retro and the watcher, equals
    `takeable`, over the prepared states of the grounds."""
    from chantier.core.idle_slots import takeable_now  # noqa: PLC0415
    from chantier.status.takeable import tracks_of  # noqa: PLC0415

    events = story(*more)
    if third.get("after"):
        events.append(ev("depends", T1, "CR-3", after=third["after"]))
    if fields.get("blocked_reason", "").startswith("context:"):
        events[8] = blocked(T1, "context: x")
    d = batch(fields, CrEntry(id="CR-3", status="queued", order=3, **third))
    live = [t.cr for t in takeable(d, events)]
    assert takeable_now(d, tracks_of(events)) == live


def test_a_held_queued_cr_no_longer_moves_the_final_delivery_and_a_cleared_cr_does() -> None:
    last = {"status": "queued", "pr": None}
    kept: dict[str, Any] = {"slots": 1, "delivery": FINAL}
    held = stack([READY, {**last, "held": "O-1"}], **kept)
    free = stack([READY, last], **kept)
    assert holds(held, [back(1, T0)]) and not holds(free, [back(1, T0)])
    waiting = {
        "status": "blocked",
        "pr": None,
        "blocked_reason": "question: which?",
        "waits": [{**WAIT, "cleared_at": T2}],
    }
    cleared = stack([READY, waiting], **kept)
    events = [back(1, T0), blocked(T1)]
    assert not holds(cleared, events)  # a cleared CR comes back: the batch still moves
    assert holds(cleared, [back(1, T0), blocked(T2)])  # a hand-back after the clear: no ground
