"""Whether each cost share went up or down since the previous closed batch, computed beside the
figures it compares so the receipt, the Costs page and the Home show the same words. Pure."""

from __future__ import annotations

from typing import Any

from chantier.board.dashboard_records import (
    closed_records,
    number_of,
    receipt_of,
    shares_of,
    unpriced,
)
from chantier.commands.cost.shares import chief_share


def previous_closed(history: list[Any], number: int) -> dict[str, Any] | None:
    """The closed record with the highest `number` below `number`."""
    below = [r for r in closed_records(history) if number_of(r) < number]
    return below[-1] if below else None


def _chief_told(rec: dict[str, Any]) -> dict[str, Any]:
    """A record's Chief of Staff share: the recorded one, else told from its `outside` and
    `cost_usd` by the live rule (an older record), when its total is fully priced."""
    got = shares_of(rec)
    if got is not None:
        return got["chief"]
    receipt = receipt_of(rec)
    total = rec.get("cost_usd")
    ok = isinstance(total, int | float) and not isinstance(total, bool)
    priced = ok and not unpriced(rec) and not receipt.get("unknown")
    outside = receipt.get("outside")
    return chief_share(
        outside if isinstance(outside, dict) else None,
        "not recorded",
        float(total) if ok and total is not None else None,
        bool(priced),
    )


def _delta(now: dict[str, Any], before: dict[str, Any], since: str) -> dict[str, Any] | None:
    if now["pct"] is None or before["pct"] is None:
        return None
    return {
        "delta": now["pct"] - before["pct"],
        "since": since,
        "floor": now["floor"] or before["floor"],
    }


def trend_of(
    now: dict[str, Any] | None, batch: str, history: list[Any]
) -> dict[str, dict[str, Any] | None]:
    """`{orchestration, chief}`, each `{delta, since, floor}` (this share minus the previous
    closed batch's, in points) or `None` when either share is not measured or there is no
    previous batch. `now` is this batch's `shares` (`None`: both `None`)."""
    none: dict[str, dict[str, Any] | None] = {"orchestration": None, "chief": None}
    prior = previous_closed(history, number_of({"batch": batch}))
    if now is None or prior is None:
        return none
    since = prior["batch"] if isinstance(prior.get("batch"), str) else ""
    before = shares_of(prior)
    return {
        "orchestration": _delta(now["orchestration"], before["orchestration"], since)
        if before is not None
        else None,  # an older record's split cannot tell its orchestration
        "chief": _delta(now["chief"], _chief_told(prior), since),
    }


def with_trends(history: list[Any]) -> list[Any]:
    """Each closed record with its `cost_trend`; a record with no `shares` has none."""
    out: list[Any] = []
    for rec in history:
        got = shares_of(rec) if isinstance(rec, dict) and rec.get("state") == "closed" else None
        if got is None or not isinstance(rec.get("batch"), str):
            out.append(rec)
        else:
            out.append({**rec, "cost_trend": trend_of(got, rec["batch"], history)})
    return out


def live_with_trend(
    live: dict[str, Any] | None, batch: dict[str, Any] | None, history: list[Any]
) -> dict[str, Any] | None:
    """The live figure with `trend` beside its receipt's `shares`."""
    receipt = live.get("receipt") if isinstance(live, dict) else None
    if not isinstance(live, dict) or not isinstance(receipt, dict) or batch is None:
        return live
    found = shares_of({"cost_receipt": receipt})
    return {**live, "trend": trend_of(found, batch["id"], history)}
