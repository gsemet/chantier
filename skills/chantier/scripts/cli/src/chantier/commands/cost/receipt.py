"""The figures of the Chantier Web's cost receipt, as data: what `cost_summary` and `chief_line`
print as text, from the same priced rows."""

from __future__ import annotations

from typing import Any

from chantier.commands.cost.breakdown import (
    _steers,
    apportion,
    breakdown,
    split_parts,
    wake_figures,
)
from chantier.commands.cost.chief import _Chief, chief_outside
from chantier.commands.cost.pricing import left_out, sum_unpriced, unpriced_of
from chantier.commands.cost.shares import chief_share, orchestration_share, share, shares
from chantier.core.records import BatchRecord
from chantier.core.steering import NO_SESSION, never_steered
from chantier.rails import NOT_MODELS, UNKNOWN_PART


def _shares(
    d: BatchRecord,
    rows: list[dict[str, Any]],
    chief: _Chief | str,
    units: dict[str, str] | None,
    cause: str | None = None,
) -> dict[str, Any]:
    """The receipt's `shares`: each one's figure, or its cause when nothing can be told."""
    out = chief_outside(chief)
    if cause:  # no figure for the batch's spend: neither share has a base
        return shares(
            orchestration_share(d, rows, units, cause),
            share(None, cause=out.get("outside_unknown") or cause),
        )
    total = sum(r["usd"] for r in rows)
    return shares(
        orchestration_share(d, rows, units),
        chief_share(
            out["outside"],
            out.get("outside_unknown"),
            total,
            not left_out(sum_unpriced(rows)),
            isinstance(chief, _Chief) and bool(chief.missed),
        ),
    )


def unread_receipt(d: BatchRecord, chief: _Chief | str, cause: str) -> dict[str, Any]:
    """The receipt of a batch closed with `close --unpriced --yes`, its final cost unknown on any
    host: `unknown`, with its cause (no path or id), never a $0.00."""
    return {**_unsteered(d, chief, cause), "unknown": [cause]}


def _unsteered(d: BatchRecord, chief: _Chief | str, none: str = NO_SESSION) -> dict[str, Any]:
    """The receipt of a batch no session steered: steering has no figure, only its cause."""
    steering: dict[str, Any] = {"label": "Foreman", "usd": None, "calls": 0, "unpriced": {}}
    steering.update(wakes=0, context_avg=None, none=none)
    return {
        "steering": steering,
        "drivers": [],
        "split": [],
        "models": [],
        **chief_outside(chief),
        "shares": _shares(d, [], chief, None, none),
    }


def cost_receipt(
    d: BatchRecord,
    rows: list[dict[str, Any]],
    by_driver: dict[str, list[Any]],
    chief: _Chief | str,
    units: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Steering, Drivers, the split and what is outside the budget. `split` adds up to the
    rows' total in cents. `drivers` is empty where a Driver cannot be told from a worker (no
    parent link). `chief` is `chief_read`'s: a string (the cause) when the Chief of Staff's
    session cannot be measured, then `outside` is `None` beside `outside_unknown`; `outside`
    holds the grill and the Chief of Staff's steering outside its claim windows,
    as the text's line. `units` is each agent's unit (`driver_units`), for `shares`."""
    if not rows and never_steered(d):  # nothing steered it: no figure, never a $0.00
        return _unsteered(d, chief)
    total = sum(r["usd"] for r in rows)
    un = sum_unpriced(rows)
    mains = [r for r in rows if r["agent"] == "main"]
    steer = _steers(mains)
    measured = all("parent" in r for r in rows if r["agent"] != "main")
    parts = split_parts(rows, steer, total, un)
    foreman = [e for e in breakdown(rows) if e["kind"] == "Foreman"]
    line = next((p for p in parts if p["part"] == "steering"), None)
    wakes = wake_figures(mains)
    return {
        "steering": {
            "label": steer,
            "usd": line["usd"] if line else 0.0,
            "calls": sum(e["calls"] for e in foreman),
            "unpriced": line["unpriced"] if line else {},
            "wakes": wakes["wakes"] if wakes else 0,
            "context_avg": wakes["context_avg"] if wakes else None,
        },
        "drivers": [
            {"type": k, "usd": round(v[1], 4), "calls": v[0], "unpriced": v[2]}
            for k, v in sorted(by_driver.items(), key=lambda kv: -kv[1][1])
            if k != "foreman" and measured
        ],
        "split": [
            {"part": p["part"], "usd": p["usd"], "calls": p["calls"], "unpriced": p["unpriced"]}
            for p in parts
        ],
        "models": _models(rows, total),
        **({"unknown": unread} if (unread := _unread(un)) else {}),
        **chief_outside(chief),
        "shares": _shares(d, rows, chief, units),
    }


def _unread(un: dict[str, Any]) -> list[str]:
    """The parts that could not be read (T3 Code), each `<whose thread>: <cause>`."""
    return [m.removeprefix(UNKNOWN_PART) for m in un if m.startswith(UNKNOWN_PART)]


def _models(rows: list[dict[str, Any]], total: float) -> list[dict[str, Any]]:
    """One entry per model of the rows, by dollars then id; the dollars apportioned in cents to
    add up to the rows' total. A model with only calls not priced comes last, with no dollars."""
    found: dict[str, dict[str, Any]] = {}
    for r in rows:
        for m, v in (r.get("by_model") or {}).items():
            e = found.setdefault(m, {"calls": 0, "usd": 0.0, "unpriced": 0})
            e["calls"] += v["calls"]
            e["usd"] += v["usd"]
        for m, n in unpriced_of(r).items():
            if m.startswith(NOT_MODELS):  # a part not read is no model: under `unknown`
                continue
            found.setdefault(m, {"calls": 0, "usd": 0.0, "unpriced": 0})["unpriced"] += n
    ids = sorted(found, key=lambda m: (not found[m]["calls"], -found[m]["usd"], m))
    cents = apportion([found[m]["usd"] for m in ids], round(total * 100))
    return [
        {
            "model": m,
            "calls": found[m]["calls"],
            "usd": c / 100,
            "unpriced": found[m]["unpriced"],
        }
        for m, c in zip(ids, cents, strict=True)
    ]
