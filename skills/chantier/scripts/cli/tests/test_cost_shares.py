"""The orchestration and Chief of Staff shares (`commands/cost/shares.py`), on prepared rows."""

from __future__ import annotations

from typing import Any

import pytest

from chantier.commands.cost.chief import _Chief, _Part
from chantier.commands.cost.receipt import cost_receipt, unread_receipt
from chantier.commands.cost.shares import (
    NO_PARENT_LINK,
    UNTIED_CAUSE,
    chief_share,
    chief_text,
    orchestration_text,
    percent,
    record_units,
)
from chantier.commands.cost.t3rows import unknown
from chantier.core.driver_roles import agent_unit, unit_role
from chantier.core.records import BatchRecord, CrEntry, OrderRecord


def row(agent: str, usd: float, parent: Any = "-", **fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"agent": agent, "type": "t", "usd": usd, "calls": 1, "unpriced": {}}
    if parent != "-":
        base["parent"] = parent
    return {**base, **fields}


def batch(host: str = "claude", steering: str = "foreman") -> BatchRecord:
    return BatchRecord(
        id="batch-01",
        host=host,
        steering=steering,
        crs=[
            CrEntry(id="CR-1", status="started", agent="a1"),
            CrEntry(id="CR-2", status="started", agent="a2"),
            CrEntry(id="CR-3", status="started", kind="release", agent="a3"),
            CrEntry(id="CR-4", status="started", kind="study", agent="a4"),
        ],
        stack_agent="a5",
        orders=[OrderRecord(id="O-1", kind="qa", agent="a6")],
    )


# the steering session 10, its own subagent 5, CR drivers 10 + 10 and the release 5 and the stack 5
# driver, then the QA 8 and study 7 drivers and the workers 40: 100 in all
ROWS = [
    row("main", 10, None),
    row("o1", 5, None, own="Foreman's own subagents"),
    row("a1", 10, None),
    row("a2", 10, None),
    row("a3", 5, None),
    row("a5", 5, None),
    row("a4", 7, None),
    row("a6", 8, None),
    row("w1", 40, "a1"),
]
EMPTY: dict[str, Any] = {"usd": 0.0, "calls": 0, "unpriced": {}}
READ = _Chief(steer=_Part(0, 0.0, {}), grill=_Part(3, 18.0, {}), untimed=0, inside_calls=1)


def test_the_roles_say_which_drivers_are_orchestration() -> None:
    d = batch()
    got = cost_receipt(d, ROWS, {}, READ, record_units(d))["shares"]
    # 10 + 5 steering, 10 + 10 CR drivers, 5 release, 5 stack: 45 of 100; QA, study, workers out
    assert got["orchestration"] == {"pct": 45, "floor": False, "cause": None}


def test_a_replaced_driver_keeps_its_units_role() -> None:
    d = batch()
    rows = [row("main", 50, None), row("old", 50, None)]
    units = {**record_units(d), "old": "CR-3"}  # an earlier Driver of the release CR
    got = cost_receipt(d, rows, {}, READ, units)["shares"]["orchestration"]
    assert got["pct"] == 100  # noqa: PLR2004
    got = cost_receipt(d, rows, {}, READ, {**units, "old": "CR-4"})["shares"]["orchestration"]
    assert got["pct"] == 50  # noqa: PLR2004 - a study's Driver is not orchestration


def test_the_driver_role_of_a_unit_is_one_rule() -> None:
    d = batch()
    assert [unit_role(d, u) for u in ("CR-1", "CR-3", "CR-4", "stack", "O-1", "CR-9")] == [
        "cr-driver",
        "release-driver",
        "study-driver",
        "stack-driver",
        "qa-driver",
        None,
    ]
    assert agent_unit(d, "a3")[0] == "release-driver" and agent_unit(d, None) == (
        "cr-driver",
        None,
    )


def test_rounding_is_half_up_from_the_dollars() -> None:
    assert [percent(1, 8), percent(3, 8), percent(1, 3)] == [13, 38, 33]  # 12.5 -> 13


def test_a_direct_batch_counts_the_chiefs_steering_and_names_it() -> None:
    d = batch(steering="direct")
    out = {"grill": {"usd": 18.0, "calls": 3, "unpriced": {}}, "steering": None}
    got = cost_receipt(d, ROWS, {}, READ, record_units(d))["shares"]
    assert got["orchestration"]["pct"] == 45  # noqa: PLR2004
    assert orchestration_text(d, got["orchestration"]) == (
        "Orchestration (steering + CR Drivers): 45% of the batch's spend"
    )
    assert chief_share(out, None, 100, True)["pct"] == 18  # noqa: PLR2004 - a steering of None is 0
    assert orchestration_text(batch(), got["orchestration"]).startswith(
        "Orchestration (Foreman + CR Drivers)"
    )


T3_ROWS = [
    row("main", 10, None),
    row("a1", 30, None),
    row("x1", 20, None, untied=True),
    row("w1", 40, "a1"),
]


@pytest.mark.parametrize(
    ("rows", "pct", "floor", "cause"),
    [
        (T3_ROWS, 40, True, UNTIED_CAUSE),  # an untied task with spend: not counted, a floor
        ([r for r in T3_ROWS if r["agent"] != "x1"], 50, False, None),
        (
            [{**r, "unpriced": {"mystery": 2}} if r["agent"] == "a1" else r for r in T3_ROWS],
            None,
            False,
            "calls not priced",
        ),
    ],
)
def test_t3code_has_a_share_a_floor_with_untied_spend_and_none_when_not_priced(
    rows: list[dict[str, Any]], pct: int | None, floor: bool, cause: str | None
) -> None:
    d = batch("t3code")
    got = cost_receipt(d, rows, {}, READ, record_units(d))["shares"]["orchestration"]
    assert got == {"pct": pct, "floor": floor, "cause": cause}


def test_copilot_and_the_unread_cases_are_not_measured_with_their_cause() -> None:
    d = batch("copilot")
    got = cost_receipt(d, ROWS, {}, READ)["shares"]["orchestration"]
    assert got == {"pct": None, "floor": False, "cause": NO_PARENT_LINK}
    read = unread_receipt(batch(), READ, "the final cost cannot be read")["shares"]
    assert read["orchestration"]["pct"] is None and read["chief"]["pct"] is None
    assert read["orchestration"]["cause"] == "the final cost cannot be read"


def part(usd: float | None, **fields: Any) -> dict[str, Any]:
    return {"usd": usd, "calls": 1, "unpriced": {}, **fields}


@pytest.mark.parametrize(
    ("outside", "total", "priced", "missed", "want"),
    [
        ({"grill": part(10), "steering": part(8)}, 100.0, True, False, (18, False, None)),
        ({"grill": part(10), "steering": None}, 100.0, True, False, (10, False, None)),
        ({"grill": part(150), "steering": None}, 100.0, True, False, (150, False, None)),
        (
            {"grill": part(10, unpriced={"m": 1}), "steering": None},
            100.0,
            True,
            False,
            (10, True, "calls not priced"),
        ),
        (
            {"grill": part(10), "steering": part(None, unknown="calls without a time")},
            100.0,
            True,
            False,
            (10, True, "calls without a time"),
        ),
        (
            {"grill": part(10), "steering": None},
            100.0,
            True,
            True,
            (10, True, "a part of the Chief of Staff's thread was not read"),
        ),
        (
            {"grill": part(10), "steering": None},
            100.0,
            False,
            False,
            (None, False, "calls not priced"),
        ),
        (
            {"grill": part(10), "steering": None},
            0.0,
            True,
            False,
            (None, False, "nothing spent yet"),
        ),
        (None, 100.0, True, False, (None, False, "no Chief of Staff transcript recorded")),
    ],
)
def test_the_chiefs_share_is_grill_and_steering_over_the_spend(
    outside: dict[str, Any] | None,
    total: float,
    priced: bool,
    missed: bool,
    want: tuple[int | None, bool, str | None],
) -> None:
    got = chief_share(outside, "no Chief of Staff transcript recorded", total, priced, missed)
    assert (got["pct"], got["floor"], got["cause"]) == want


def test_a_chief_thread_part_not_read_is_a_floor_in_the_receipt() -> None:
    d = batch("t3code")
    read = _Chief(grill=_Part(3, 18.0, {}), missed=unknown("the Chief of Staff's thread", "gone"))
    rows = [row("main", 82, None)]
    got = cost_receipt(d, rows, {}, read, record_units(d))["shares"]["chief"]
    assert got["pct"] == 22 and got["floor"] and "not read" in got["cause"]  # noqa: PLR2004
    assert chief_text(got).startswith("Chief of Staff (outside the budget): at least 22% of")
