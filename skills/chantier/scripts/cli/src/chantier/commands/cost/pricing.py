"""The spend of a batch: prices, unpriced calls and the window."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, chief_sessions
from chantier.core.repo import Repo
from chantier.plugin_files import read_playbook
from chantier.rails import NOT_MODELS, SENT_PART, unknown_only, usd_text

TO_DATE = "To date: it grows if the batch runs again; `close` prices the final cost"


def price_table(repo: Repo, host: str) -> dict[str, Any] | None:
    """The project's prices (`prices:` of `chantier.yaml`), read at each pricing and not frozen
    at `open`, so a price added mid-batch prices the next refresh. Not used on Copilot, whose
    records carry the price. On T3 Code the models priced are those of its Claude provider's
    threads, so the same table applies. A file that is not valid refuses, never silently
    ignored."""
    if host == "copilot":
        return None
    resolved, problems = read_playbook(repo, host)
    if problems:
        raise ChantierError(
            "chantier.yaml is not valid, the prices cannot be read:\n"
            + "\n".join(problems)
            + "\nrun `$CHANTIER playbook`",
            EXIT_PRECONDITION,
            "chantier.yaml is not valid, the prices cannot be read",
        )
    return (resolved or {}).get("prices") or None


def unpriced_of(r: dict[str, Any]) -> dict[str, Any]:
    return r.get("unpriced") or {}


def add_unpriced(into: dict[str, Any], un: dict[str, Any]) -> dict[str, Any]:
    for model, n in un.items():
        into[model] = into.get(model, 0) + n
    return into


def sum_unpriced(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Calls of a model with no price, by model, summed over rows."""
    out: dict[str, int] = {}
    for r in rows:
        add_unpriced(out, unpriced_of(r))
    return out


def left_out(un: dict[str, Any]) -> dict[str, Any]:
    """What a figure does not count: calls not priced and parts not read. The time of a machine's
    figures is neither: a share is measured over figures received in full."""
    return {m: n for m, n in un.items() if not m.startswith(SENT_PART)}


def minus(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    return {m: n - b.get(m, 0) for m, n in a.items() if n - b.get(m, 0) > 0}


def spend(usd: float, calls: int, un: dict[str, Any], places: int = 2) -> str:
    """A priced amount, a floor (`at least`) when calls are not priced; no priced call at all
    is `not priced` (`unknown` when nothing could be read), never $0.00."""
    if un and not calls:
        return "unknown" if unknown_only(un) else "not priced"
    return usd_text(usd, un, places)


def hints(models: Iterable[str]) -> list[str]:
    return [
        f"{m} has no price: add it under prices: in chantier.yaml (exact id: {m})"
        for m in models
        if not m.startswith(NOT_MODELS)
    ]


def steering_windows(d: BatchRecord, uuid: str) -> tuple[tuple[str, str], ...]:
    """The parts of a steering transcript that belong to the batch's steering, one per stint: a
    Foreman's first from the batch's opening (its startup is the batch's), the Chief of Staff's
    and every later stint from its claim; each ends where the next claim begins. A batch with no
    recorded claims has no end."""
    claims = d.foreman_claims
    created = d.created or ""
    if uuid not in [c.transcript for c in claims]:
        return ((created, ""),)
    chief = uuid in chief_sessions(d)
    out: list[tuple[str, str]] = []
    for i, c in enumerate(claims):
        if c.transcript != uuid:
            continue
        since = created if not chief and not out else (c.since or "")
        out.append((since, (claims[i + 1].since or "") if i + 1 < len(claims) else ""))
    return tuple(out)
