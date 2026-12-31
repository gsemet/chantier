"""What the surface watch tells beside the four `needs_you` kinds: the end of a batch, a budget
exceeded and a new ask that needs the user. Each has a key, so an occurrence is told once. The
Board serves them in their own field of a project's line, never inside `needs_you`."""

from __future__ import annotations

import re
from typing import Any

from chantier.core import releases
from chantier.core.ended import ENDED
from chantier.core.ids import normalize_cr
from chantier.core.records import AskRecord, BatchRecord
from chantier.rails import over_budget
from chantier.stack_final import marked_not_due

END, BUDGET, ASK = "end", "budget", "ask"
ENDED_BATCH = ("paused", "closed")
# The closed batches a line still names: a watch reads the Board at each change, so a batch closed
# between two reads is among the newest.
CLOSED_KEPT = 3
# The asks that only inform: no one has to answer them.
INFORMING = ("merged", "released", "started")
# The ask's first word and the `needs_you` kinds it repeats.
REPEATS = {
    "ready-to-merge": ("merge",),
    "stack-ready-to-merge": ("merge",),
    "blocked": ("blocked",),
    "question": ("question", "approval"),
}
CR_WORD = re.compile(r"(?:cr-)?(\d+)(?:-\S*)?", re.I)


def _event(kind: str, key: str, batch: str, **facts: Any) -> dict[str, Any]:
    return {"kind": kind, "key": key, "batch": batch, **facts}


def _end(batch: str, crs: list[str], closed: bool = False) -> dict[str, Any]:
    """One key for a batch and its CRs, paused or closed: told at its pause, not at its close,
    and told again once it ends with other CRs."""
    return _event(END, f"{END}:{batch}:{','.join(sorted(crs))}", batch, closed=closed)


def _budgets(d: BatchRecord) -> list[dict[str, Any]]:
    out = []
    if over_budget(d):
        out.append(
            _event(
                BUDGET,
                f"{BUDGET}:{d.id}:{d.budget_usd}",
                d.id,
                amount=d.budget_usd,
                spent=d.spent_usd,
            )
        )
    for c in d.crs:
        if (found := releases.over_amount(d, c)) is None:
            continue
        release, spent, amount = found
        key = f"{BUDGET}:{d.id}:{release.id}:{amount}"
        if key not in [e["key"] for e in out]:
            out.append(_event(BUDGET, key, d.id, cr=release.id, amount=amount, spent=spent))
    return out


def _named(word: str) -> str | None:
    """`CR-12` when `word` names a CR (`12`, `CR-12`, `12-its-slug`)."""
    match = CR_WORD.fullmatch(word.rstrip(":,"))
    return normalize_cr(match.group(1)) if match else None


def informing(text: str) -> bool:
    words = text.split()
    return bool(words) and (words[0] in INFORMING or words[1:3] == ["waits", "for"])


def _asks(batch: str, asks: list[AskRecord]) -> list[dict[str, Any]]:
    out = []
    for a in asks:
        if informing(a.text) or marked_not_due(a.text):
            continue
        words = a.text.split()
        cr = next((c for w in words[:2] if (c := _named(w))), None)
        key = f"{ASK}:{batch}:{a.id}"
        out.append(_event(ASK, key, batch, cr=cr, ask=a.id, text=a.text, read=bool(a.read)))
    return out


def of_project(d: BatchRecord | None, history: list[Any]) -> list[dict[str, Any]]:
    """A project's events beside `needs_you`, from its batch's record and its closed ones."""
    out: list[dict[str, Any]] = []
    if d is not None:
        if d.crs and d.status in ENDED_BATCH and all(c.status in ENDED for c in d.crs):
            out.append(_end(d.id, [c.id for c in d.crs]))
        out += [*_budgets(d), *_asks(d.id, d.asks)]
    closed = [
        r
        for r in history
        if isinstance(r, dict)
        and r.get("state") == "closed"
        and r.get("crs")
        and (d is None or r.get("batch") != d.id)
    ]
    for record in closed[:CLOSED_KEPT]:
        crs = [str(c.get("cr")) for c in record["crs"] if isinstance(c, dict)]
        out.append(_end(str(record.get("batch")), crs, closed=True))
    return out


def marked(events: list[dict[str, Any]], needs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`events`, each ask that says again what another event says marked `repeat`: a watch keeps
    it as told and prints nothing, so it stays untold once that other event is gone."""
    open_by_kind: dict[str, set[str]] = {}
    for n in needs:
        open_by_kind.setdefault(n["kind"], set()).add(n["cr"])
    budget = any(e["kind"] == BUDGET for e in events)

    def repeats(e: dict[str, Any]) -> bool:
        words = e["text"].split()
        word = words[0] if words else ""
        if word == BUDGET:
            return budget
        found = set().union(*(open_by_kind.get(k, set()) for k in REPEATS.get(word, ())))
        if word == "stack-ready-to-merge":
            return bool(found)
        named = [cr for w in words[1:] if (cr := _named(w))]
        if word != "ready-to-merge":
            named = named[:1]
        return bool(named) and all(cr in found for cr in named)

    return [{**e, "repeat": repeats(e)} if e["kind"] == ASK else e for e in events]
