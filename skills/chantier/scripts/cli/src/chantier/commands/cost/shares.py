"""The two shares the cost shows first, computed once from dollars: what orchestration (the
steering session and the Drivers of the roles `roles.yaml` marks `orchestration`) and what the
Chief of Staff (outside the budget) cost, each over the batch's spend. Every reader, the `cost`
text, the receipt, the closed record and the board, reads this figure."""

from __future__ import annotations

import math
from typing import Any

from chantier.commands.cost.breakdown import cost_kind
from chantier.commands.cost.pricing import left_out, sum_unpriced
from chantier.core.driver_roles import unit_role
from chantier.core.records import BatchRecord, read_events
from chantier.core.repo import Repo
from chantier.core.stints import stint_hosts
from chantier.roles_data import load_roles

NO_PARENT_LINK = "no parent link on this host"
NOT_PRICED = "calls not priced"
NO_TIME = "calls without a time"
UNTIED_CAUSE = "agents not tied to a CR may hold a Driver's spend"
NOT_READ = "a part of the Chief of Staff's thread was not read"
NO_SPEND = "nothing spent yet"


def share(pct: int | None, floor: bool = False, cause: str | None = None) -> dict[str, Any]:
    """One share: `pct` a whole percentage or `None`; `floor` only with a number; `cause` the
    one line that says why it is a floor or not measured (`None` for a plain number)."""
    return {"pct": pct, "floor": floor and pct is not None, "cause": cause}


def percent(part: float, whole: float) -> int:
    """Whole percent, half up, from the dollars."""
    return math.floor(part * 100 / whole + 0.5)


def record_units(d: BatchRecord) -> dict[str, str]:
    """Each agent the record holds now, with its unit (`stack`, a CR or a QA order)."""
    found = {c.agent: c.id for c in d.crs if c.agent}
    if d.stack_agent:
        found[d.stack_agent] = "stack"
    found.update({o.agent: o.id for o in d.orders if o.agent})
    return found


def driver_units(repo: Repo, d: BatchRecord) -> dict[str, str]:
    """Each agent the batch ever recorded on a unit, from the log's `agent` events (a replaced
    Driver keeps its unit), then the record's own."""
    found = {
        e.agent: e.cr
        for e in read_events(repo.store, repo.batch_dir(d.id))
        if e.kind == "agent" and e.cr and e.agent
    }
    return {**record_units(d), **found}


def _orchestrating(d: BatchRecord, units: dict[str, str]) -> set[str]:
    """The agents whose Driver role `roles.yaml` marks `orchestration`."""
    marked = {r.name for r in load_roles() if r.orchestration}
    return {a for a, unit in units.items() if unit_role(d, unit) in marked}


def orchestration_share(
    d: BatchRecord,
    rows: list[dict[str, Any]],
    units: dict[str, str] | None = None,
    steering_unknown: str | None = None,
) -> dict[str, Any]:
    """Orchestration over the batch's spend: the steering rows (the Foreman's, or the Chief of
    Staff's in a direct batch, with their own subagents) and the own rows of the orchestrating
    Drivers, not their workers. Not measured where no Driver can be told (Copilot) or a call is
    not priced; a floor where untied agents of T3 Code hold spend."""
    if steering_unknown:
        return share(None, cause=steering_unknown)
    if "copilot" in stint_hosts(d):
        return share(None, cause=NO_PARENT_LINK)
    if left_out(sum_unpriced(rows)):
        return share(None, cause=NOT_PRICED)
    total = sum(r["usd"] for r in rows)
    if total <= 0:
        return share(None, cause=NO_SPEND)
    # a Driver elsewhere is also known by the CR its figures came for: its store may hold no task
    sent = {r["agent"]: r["cr"] for r in rows if r.get("cr") and not r.get("parent")}
    held = {**sent, **(record_units(d) if units is None else units)}
    orch = _orchestrating(d, held)
    mine = sum(r["usd"] for r in rows if cost_kind(r) == "Foreman" or r["agent"] in orch)
    untied = [r for r in rows if r.get("untied")]
    floor = any(r["usd"] or r["calls"] for r in untied)
    return share(percent(mine, total), floor, UNTIED_CAUSE if floor else None)


def chief_share(
    outside: dict[str, Any] | None,
    unknown: str | None,
    total: float | None,
    priced: bool,
    not_read: bool = False,
) -> dict[str, Any]:
    """The Chief of Staff's share: its grill and its steering outside the budget over the batch's
    spend. `outside` is the receipt's (`None` with the cause in `unknown`). A steering of `None`
    counts as zero; a part with calls not priced, a steering with calls without a time or a
    thread part not read makes it a floor, the batch's spend being priced."""
    if not isinstance(outside, dict):
        return share(None, cause=unknown or NOT_PRICED)
    if not priced or total is None:
        return share(None, cause=NOT_PRICED)
    if total <= 0:
        return share(None, cause=NO_SPEND)
    usd, causes = 0.0, []
    for key in ("grill", "steering"):
        part = outside.get(key)
        if not isinstance(part, dict):
            continue  # a steering that is all in the spend: zero
        if isinstance(part.get("usd"), int | float):
            usd += part["usd"]
        if part.get("unknown"):
            causes.append(NO_TIME)
        if part.get("unpriced"):
            causes.append(NOT_PRICED)
    if not_read:
        causes.append(NOT_READ)
    causes = list(dict.fromkeys(causes))
    return share(percent(usd, total), bool(causes), "; ".join(causes) or None)


def shares(orchestration: dict[str, Any], chief: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {"orchestration": orchestration, "chief": chief}


def _text(label: str, s: dict[str, Any]) -> str:
    if s["pct"] is None:
        cause = s["cause"] or ""
        return (
            f"{label} {cause}"
            if cause.startswith("not measured")
            else f"{label} not measured ({cause})"
        )
    if s["floor"]:
        return f"{label} at least {s['pct']}% of the batch's spend ({s['cause']})"
    return f"{label} {s['pct']}% of the batch's spend"


def orchestration_text(d: BatchRecord, s: dict[str, Any]) -> str:
    """The `cost` line of the orchestration share; a direct batch's steering is the Chief of
    Staff's, inside the batch."""
    who = "steering" if d.steering == "direct" else "Foreman"
    return _text(f"Orchestration ({who} + CR Drivers):", s)


def chief_text(s: dict[str, Any]) -> str:
    """The `cost` line of the Chief of Staff's share."""
    return _text("Chief of Staff (outside the budget):", s)
