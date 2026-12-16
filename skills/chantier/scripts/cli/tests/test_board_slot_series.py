"""The slots over time (`core/slot_series.py`, served as `timeline.slots`): the project's stretches,
the surface's, the limit's history, and the series a real CLI run leaves."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import events, open_batch
from conftest import Chantier

from chantier.board.state import project_state
from chantier.board.times import timeline
from chantier.core import clock
from chantier.core.records import EventRecord
from chantier.core.repo import Repo
from chantier.core.slot_series import SlotInputs

OPENED = 3


def at(t: str) -> str:
    return f"2026-06-18T{t}Z"


def sev(t: str, kind: str, cr: str | None = None, **fields: Any) -> EventRecord:
    return EventRecord(t=at(t), actor="x", kind=kind, cr=cr, **fields)


def proj(a: str, b: str | None, used: int, total: int | None, held: bool = False) -> dict[str, Any]:
    return {
        "from": at(a),
        "to": at(b) if b else None,
        "used": used,
        "total": total,
        "held_back": held,
    }


def surf(
    a: str, b: str | None, figures: tuple[int, int, int], capped: bool = False
) -> dict[str, Any]:
    used, total, others = figures
    return {
        "from": at(a),
        "to": at(b) if b else None,
        "used": used,
        "total": total,
        "others": others,
        "capped": capped,
    }


def opened(slots: int | None = 2) -> EventRecord:
    return sev("09:00:00", "open", slots=slots) if slots is not None else sev("09:00:00", "open")


def slots_order(t: str, n: int, oid: str = "O-1") -> EventRecord:
    return sev(t, "order", order=oid, order_kind="slots", note=str(n))


SLOTS: dict[str, tuple[list[EventRecord], int | None, list[dict[str, Any]]]] = {
    "takes-and-handbacks": (
        [
            opened(),
            sev("09:10:00", "take", "CR-1"),
            sev("09:20:00", "take", "CR-2"),
            sev("09:30:00", "handback", "CR-1", result="ready"),
        ],
        2,
        [
            proj("09:00:00", "09:10:00", 0, 2),
            proj("09:10:00", "09:20:00", 1, 2),
            proj("09:20:00", "09:30:00", 2, 2),
            proj("09:30:00", None, 1, 2),
        ],
    ),
    "reclaim-changes-nothing": (
        [opened(), sev("09:10:00", "take", "CR-1"), sev("09:20:00", "take", "CR-1", restart=True)],
        2,
        [proj("09:00:00", "09:10:00", 0, 2), proj("09:10:00", None, 1, 2)],
    ),
    "hold-park-cancel": (
        [
            opened(),
            sev("09:10:00", "take", "CR-1"),
            sev("09:20:00", "hold", "CR-1", order="O-1", **{"from": "working"}),
            sev("09:30:00", "take", "CR-2"),
            sev("09:40:00", "park", "CR-2", waits=[]),
            sev("09:50:00", "take", "CR-3"),
            sev("10:00:00", "cancel", "CR-3"),
            sev("10:10:00", "hold", "CR-4", order="O-2"),
        ],
        2,
        [
            proj("09:00:00", "09:10:00", 0, 2),
            proj("09:10:00", "09:20:00", 1, 2),
            proj("09:20:00", "09:30:00", 0, 2),
            proj("09:30:00", "09:40:00", 1, 2),
            proj("09:40:00", "09:50:00", 0, 2),
            proj("09:50:00", "10:00:00", 1, 2),
            proj("10:00:00", None, 0, 2),
        ],
    ),
    "order-drop-frees-at-the-cancel": (
        [
            opened(),
            sev("09:10:00", "take", "CR-1"),
            sev("09:20:00", "order", "CR-1", order="O-1", order_kind="drop", note="trash"),
            sev("09:30:00", "cancel", "CR-1"),
        ],
        2,
        [
            proj("09:00:00", "09:10:00", 0, 2),
            proj("09:10:00", "09:30:00", 1, 2),
            proj("09:30:00", None, 0, 2),
        ],
    ),
    "qa-order-until-done": (
        [
            opened(),
            sev("09:10:00", "order", order="O-1", order_kind="qa"),
            sev("09:30:00", "order-done", order="O-1"),
        ],
        2,
        [
            proj("09:00:00", "09:10:00", 0, 2),
            proj("09:10:00", "09:30:00", 1, 2),
            proj("09:30:00", None, 0, 2),
        ],
    ),
    "order-slots-under-used-then-zero": (
        [
            opened(4),
            sev("09:10:00", "take", "CR-1"),
            sev("09:20:00", "take", "CR-2"),
            sev("09:30:00", "take", "CR-3"),
            slots_order("09:40:00", 2),
            slots_order("09:50:00", 0, "O-2"),
            sev("10:00:00", "order-done", order="O-2"),
        ],
        0,
        [
            proj("09:00:00", "09:10:00", 0, 4),
            proj("09:10:00", "09:20:00", 1, 4),
            proj("09:20:00", "09:30:00", 2, 4),
            proj("09:30:00", "09:40:00", 3, 4),
            proj("09:40:00", "09:50:00", 3, 2),
            proj("09:50:00", None, 3, 0),
        ],
    ),
    "opening-total-from-the-open-event": ([opened(3)], 3, [proj("09:00:00", None, 0, 3)]),
    "opening-total-from-the-current-slots": ([opened(None)], 4, [proj("09:00:00", None, 0, 4)]),
    "opening-total-unknown-before-the-first-order-slots": (
        [opened(None), sev("09:10:00", "take", "CR-1"), slots_order("09:30:00", 2)],
        2,
        [
            proj("09:00:00", "09:10:00", 0, None),
            proj("09:10:00", "09:30:00", 1, None),
            proj("09:30:00", None, 1, 2),
        ],
    ),
}


@pytest.mark.parametrize("name", SLOTS)
def test_the_projects_slots_over_time(name: str) -> None:
    events, total, project = SLOTS[name]
    got = timeline(events, [], SlotInputs(total=total))["slots"]
    assert got == {"project": project, "surface": None}


def _others(*groups: list[EventRecord]) -> list[list[EventRecord]]:
    return list(groups)


def _beta(*held_at: tuple[str, str, str | None]) -> list[EventRecord]:
    out = [opened(None)]
    for cr, take, back in held_at:
        out.append(sev(take, "take", cr))
        if back:
            out.append(sev(back, "handback", cr, result="ready"))
    return sorted(out, key=lambda e: e.t)


SURFACE: dict[str, tuple[list[EventRecord], int, SlotInputs, list[Any], list[Any]]] = {
    "two-projects-overlap-sum-used-and-others": (
        [opened(3), sev("09:10:00", "take", "CR-1"), sev("09:30:00", "take", "CR-2")],
        3,
        SlotInputs(3, 4, _others(_beta(("CR-9", "09:20:00", "09:40:00")))),
        [
            proj("09:00:00", "09:10:00", 0, 3),
            proj("09:10:00", "09:30:00", 1, 3),
            proj("09:30:00", None, 2, 3),
        ],
        [
            surf("09:00:00", "09:10:00", (0, 4, 0)),
            surf("09:10:00", "09:20:00", (1, 4, 0)),
            surf("09:20:00", "09:30:00", (2, 4, 1)),
            surf("09:30:00", "09:40:00", (3, 4, 1)),
            surf("09:40:00", None, (2, 4, 0)),
        ],
    ),
    "surface-full-while-the-project-has-a-free-slot": (
        [opened(3), sev("09:10:00", "take", "CR-1")],
        3,
        SlotInputs(
            3, 3, _others(_beta(("CR-8", "09:05:00", "09:40:00"), ("CR-9", "09:05:00", None)))
        ),
        [
            proj("09:00:00", "09:10:00", 0, 3),
            proj("09:10:00", "09:40:00", 1, 3, True),
            proj("09:40:00", None, 1, 3),
        ],
        [
            surf("09:00:00", "09:05:00", (0, 3, 0)),
            surf("09:05:00", "09:10:00", (2, 3, 2)),
            surf("09:10:00", "09:40:00", (3, 3, 2), True),
            surf("09:40:00", None, (2, 3, 1)),
        ],
    ),
    "surface-full-and-the-projects-own-slots-full": (
        [opened(1), sev("09:10:00", "take", "CR-1")],
        1,
        SlotInputs(1, 3, _others(_beta(("CR-8", "09:05:00", None), ("CR-9", "09:05:00", None)))),
        [proj("09:00:00", "09:10:00", 0, 1), proj("09:10:00", None, 1, 1)],
        [
            surf("09:00:00", "09:05:00", (0, 3, 0)),
            surf("09:05:00", "09:10:00", (2, 3, 2)),
            surf("09:10:00", None, (3, 3, 2)),
        ],
    ),
    "the-limit-changed-twice": (
        [opened(3), sev("09:10:00", "take", "CR-1")],
        3,
        SlotInputs(
            3,
            5,
            [],
            [(at("09:20:00"), 3, 4), (at("09:40:00"), 4, 5)],
        ),
        [proj("09:00:00", "09:10:00", 0, 3), proj("09:10:00", None, 1, 3)],
        [
            surf("09:00:00", "09:10:00", (0, 3, 0)),
            surf("09:10:00", "09:20:00", (1, 3, 0)),
            surf("09:20:00", "09:40:00", (1, 4, 0)),
            surf("09:40:00", None, (1, 5, 0)),
        ],
    ),
}


@pytest.mark.parametrize("name", SURFACE)
def test_the_surfaces_slots_over_time(name: str) -> None:
    events, _, given, project, surface = SURFACE[name]
    assert timeline(events, [], given)["slots"] == {"project": project, "surface": surface}


def test_no_limit_at_any_moment_serves_no_surface_line() -> None:
    events = [opened(3), sev("09:10:00", "take", "CR-1")]
    given = SlotInputs(3, None, _others(_beta(("CR-9", "09:20:00", None))))
    assert timeline(events, [], given)["slots"]["surface"] is None


def test_a_limit_removed_keeps_its_history_and_the_open_stretch_is_not_served() -> None:
    events = [opened(3), sev("09:10:00", "take", "CR-1")]
    given = SlotInputs(3, None, [], [(at("09:20:00"), None, 2), (at("09:40:00"), 2, None)])
    got = timeline(events, [], given)["slots"]
    assert got["surface"] == [surf("09:20:00", "09:40:00", (1, 2, 0))]


def test_the_series_follows_the_record_through_the_cli(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Open, two takes, a hand-back and `order slots`: the `open` event holds the slots, and the
    open last stretch is the board's `slots.taken` and `slots.total`."""
    monkeypatch.setattr(clock, "_fixed", [])
    step = iter(f"2030-01-01T09:0{n}:00Z" for n in range(1, 8))
    clock.fix(next(step))
    one, two = open_batch(repo, chantier, monkeypatch, "One", "Two", args=("--slots", OPENED))
    for cmd in (
        ("take", one, "--epoch", 1),
        ("take", two, "--epoch", 1),
        ("handback", one, "blocked", "why"),
        ("order", "slots", "--note", "1"),
    ):
        clock.fix(next(step))
        code, _, err = chantier(*cmd)
        assert code == 0, err
    assert next(e for e in events(repo) if e["kind"] == "open")["slots"] == OPENED
    batch = project_state("p", Repo.find(readonly=True), False, None)["batch"]
    series = batch["timeline"]["slots"]["project"]
    assert batch["slots"]["taken"] == 1 and batch["slots"]["total"] == 1
    assert [(s["used"], s["total"]) for s in series] == [(0, 3), (1, 3), (2, 3), (1, 3), (1, 1)]
    assert series[-1]["to"] is None and series[-1]["used"] == batch["slots"]["taken"]
    assert series[-1]["total"] == batch["slots"]["total"]
    assert batch["slots"]["surface"] is None and batch["timeline"]["slots"]["surface"] is None
