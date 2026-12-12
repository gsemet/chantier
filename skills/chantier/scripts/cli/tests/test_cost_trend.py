"""The trend of the cost shares against the previous closed batch (`board/cost_trend.py`)."""

from __future__ import annotations

from typing import Any

from chantier.board.cost_trend import live_with_trend, trend_of, with_trends
from chantier.board.dashboard_records import shares_of


def sh(orch: int | None, chief: int | None, floor: bool = False) -> dict[str, Any]:
    def one(pct: int | None) -> dict[str, Any]:
        return {"pct": pct, "floor": floor and pct is not None, "cause": "c" if floor else None}

    return {"orchestration": one(orch), "chief": one(chief)}


def rec(n: int, shares: dict[str, Any] | None, **fields: Any) -> dict[str, Any]:
    receipt: dict[str, Any] = {} if shares is None else {"shares": shares}
    return {
        "batch": f"batch-{n:02d}",
        "number": n,
        "state": "closed",
        "cost_receipt": {**receipt, **fields.pop("receipt", {})},
        **fields,
    }


def test_a_delta_in_points_with_the_previous_batch_and_a_floor_on_either_side() -> None:
    history = [rec(35, sh(30, 20)), rec(34, sh(28, 23, True))]
    got = trend_of(sh(30, 20), "batch-35", history)
    assert got["orchestration"] == {"delta": 2, "since": "batch-34", "floor": True}
    assert got["chief"] == {"delta": -3, "since": "batch-34", "floor": True}
    same = trend_of(sh(30, 20), "batch-35", [rec(34, sh(30, 20))])["chief"]
    assert same is not None and same["delta"] == 0
    assert trend_of(sh(None, 20), "batch-35", history)["orchestration"] is None
    assert trend_of(sh(30, 20), "batch-34", [rec(34, sh(1, 1))]) == {
        "orchestration": None,
        "chief": None,
    }  # no previous closed batch


def test_an_older_record_gives_no_orchestration_and_a_chief_share_told_from_its_outside() -> None:
    outside = {"grill": {"usd": 10.0, "calls": 1, "unpriced": {}}, "steering": None}
    older = rec(34, None, cost_usd=100.0, receipt={"outside": outside})
    got = trend_of(sh(30, 25), "batch-35", [older])
    assert got["orchestration"] is None
    assert got["chief"] == {"delta": 15, "since": "batch-34", "floor": False}
    floor = {**older, "cost_unpriced": {"m": 1}}  # batch-34's case: its total is a floor
    assert trend_of(sh(30, 25), "batch-35", [floor]) == {"orchestration": None, "chief": None}


def test_the_records_and_the_live_figure_carry_their_trend_and_a_bad_shares_none() -> None:
    history = [rec(35, sh(30, 20)), rec(34, sh(28, 23)), rec(33, None)]
    got = with_trends(history)
    assert got[0]["cost_trend"]["orchestration"]["delta"] == 2  # noqa: PLR2004
    assert "cost_trend" not in got[2]
    live = {"receipt": {"shares": sh(31, 18)}}
    kept = live_with_trend(live, {"id": "batch-36"}, history)
    assert kept is not None and kept["trend"]["chief"]["delta"] == -2  # noqa: PLR2004
    assert live_with_trend({"receipt": None}, {"id": "batch-36"}, history) == {"receipt": None}
    bad = {"cost_receipt": {"shares": {"orchestration": {"pct": "3"}, "chief": {}}}}
    assert shares_of(bad) is None and shares_of({}) is None
