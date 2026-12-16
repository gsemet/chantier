"""The idle slots of a batch, replayed from its events (`core/idle_slots`): prepared event lists,
no repository. `retro draft` prints them, the Chief of Staff's watcher times the open one."""

from __future__ import annotations

from typing import Any

import pytest

from chantier.commands.retro_draft import idle_lines
from chantier.core.idle_slots import Episode, episodes
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.slot_series import SlotInputs

D = "2026-12-01T"
NOW = f"{D}12:00:00Z"


def at(hhmm: str) -> str:
    return f"{D}{hhmm}:00Z"


def ev(hhmm: str, kind: str, cr: str | None = None, **kw: Any) -> EventRecord:
    return EventRecord(t=at(hhmm), actor="foreman", kind=kind, cr=cr, **kw)


def record(**kw: Any) -> BatchRecord:
    crs = [CrEntry(id=f"CR-{n}", status="queued", order=n) for n in (1, 2)]
    return BatchRecord(id="batch-01", mode="parallel", status="running", slots=2, crs=crs, **kw)


START = [ev("10:00", "open", slots=2), ev("10:00", "add", "CR-1"), ev("10:00", "add", "CR-2")]
TAKES = [ev("10:20", "take", "CR-1"), ev("10:40", "take", "CR-2")]
FREE = [ev("10:00", "take", "CR-1"), ev("10:30", "take", "CR-2")]


def run(events: list[EventRecord], given: SlotInputs | None = None, **kw: Any) -> list[Episode]:
    return episodes(record(), events, given or SlotInputs(total=2), NOW, **kw)


def spans(found: list[Episode]) -> list[tuple[str, str]]:
    return [(e.start[11:16], e.end[11:16]) for e in found]


def test_an_episode_runs_while_a_slot_is_free_and_a_cr_takeable() -> None:
    found = run([*START, *TAKES])
    assert spans(found) == [("10:00", "10:40")] and found[0].crs == ["CR-1", "CR-2"]
    assert found[0].all_free == 20 * 60  # the first 20 minutes, no slot used
    assert [(e.start[11:16], e.all_free) for e in run([*START, *FREE])] == [("10:00", 0)]


@pytest.mark.parametrize(
    ("extra", "want"),
    [
        ([ev("10:10", "pause"), ev("10:30", "reopen")], [("10:00", "10:10"), ("10:30", "10:40")]),
        ([ev("10:10", "order", order_kind="slots", note="0")], [("10:00", "10:10")]),
        ([], [("10:00", "10:40")]),
    ],
    ids=["a pause", "slots set to 0", "none"],
)
def test_a_pause_and_zero_slots_are_not_idle_time(
    extra: list[EventRecord], want: list[tuple[str, str]]
) -> None:
    events = sorted([*START, *TAKES, *extra], key=lambda e: e.t)
    assert spans(run(events)) == want


def test_an_unknown_slot_total_is_not_idle_time() -> None:
    events = [ev("10:00", "open"), *START[1:], *TAKES]
    assert episodes(record(), events, SlotInputs(total=None), NOW) == []


def test_a_slot_the_surface_holds_back_is_not_idle_time() -> None:
    other = [
        ev("10:00", "open", slots=1),
        ev("10:00", "add", "CR-9"),
        ev("10:00", "take", "CR-9"),
    ]
    given = SlotInputs(total=2, limit=1, others=[other])
    assert run([*START, *TAKES], given) == []


def test_a_window_starting_inside_an_episode_cuts_it_and_its_free_time_exactly() -> None:
    found = run([*START, *TAKES], since=at("10:10"))
    assert spans(found) == [("10:10", "10:40")]
    assert found[0].all_free == 10 * 60  # 10:10 to 10:20: the part of the free stretch inside
    assert run([*START, *TAKES], since=at("10:30"))[0].all_free == 0
    assert run([*START, *TAKES], since=at("10:40")) == []


def test_no_episode_says_none_and_the_total_is_given_with_the_free_part() -> None:
    assert idle_lines([]) == ["idle slots: none"]
    found = run([*START, *TAKES], since=at("10:10"))
    assert (
        idle_lines(found)[0]
        == "idle slots: 30 min, 10 min of it with every slot free, in 1 episode"
    )
    assert idle_lines(found)[1] == "- 2026-12-01 10:10 UTC, 30 min: CR-1, CR-2"
