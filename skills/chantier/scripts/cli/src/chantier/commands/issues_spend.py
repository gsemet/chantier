"""What an issue's Griller sessions spent: each recorded session priced by its host's own id,
with the readers `cost` uses (a Claude Code transcript and its subagents, the thread in T3 Code's
store, a Copilot session). A part that cannot be read is named, never counted as $0.00; a cause
holds no path and no id."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from chantier.commands.cost.pricing import add_unpriced, price_table, sum_unpriced
from chantier.commands.cost.t3rows import claude_paths, unknown
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.costs.copilot import copilot_session_costs
from chantier.costs.sessions import Scope, session_costs
from chantier.costs.t3code import open_store
from chantier.costs.transcripts import found_transcript
from chantier.rails import UNKNOWN_PART, not_priced

WHO = "the issue Griller's session"
Rows = tuple[list[dict[str, Any]], dict[str, int]]
Prices = dict[str, Any] | None


class Spent(NamedTuple):
    usd: float
    unread: str  # why a part of it is not counted; empty when all of it is


def _transcript_rows(path: Path, prices: Prices) -> list[dict[str, Any]]:
    scope = Scope("driver", allow_empty=True, prices=prices, whose="the issue Griller's")
    return session_costs(path, scope=scope)


def _claude(repo: Repo, ident: str, prices: Prices) -> Rows:
    path = found_transcript(repo.session_root, ident)
    if path is None:
        return [], unknown(WHO, "its Claude transcript is gone")
    return _transcript_rows(path, prices), {}


def _t3code(repo: Repo, ident: str, prices: Prices) -> Rows:
    with open_store() as store:
        paths, un = claude_paths(store, repo.session_root, ident, WHO)
    return [row for path in paths for row in _transcript_rows(path, prices)], un


def _copilot(repo: Repo, ident: str, prices: Prices) -> Rows:
    return copilot_session_costs(ident), {}


READERS: dict[str, Callable[[Repo, str, Prices], Rows]] = {
    "claude": _claude,
    "t3code": _t3code,
    "copilot": _copilot,
}


def _session(repo: Repo, session: dict[str, Any]) -> Rows:
    """One recorded session's rows and what of it was not read."""
    host, ident = str(session.get("host")), session.get("id")
    if host not in READERS or not ident:
        return [], unknown(WHO, "recorded with no id to price it by")
    try:
        return READERS[host](repo, str(ident), price_table(repo, host))
    except ChantierError as e:
        return [], unknown(WHO, e.public or "cannot be read")
    except (OSError, ValueError):
        return [], unknown(WHO, "cannot be read")


def spent(repo: Repo, held: dict[str, Any]) -> Spent:
    """The spend of every session of an issue's entry."""
    usd = 0.0
    un: dict[str, int] = {}
    for session in held.get("sessions") or []:
        rows, missing = _session(repo, session)
        usd += sum(r["usd"] for r in rows)
        add_unpriced(un, add_unpriced(sum_unpriced(rows), missing))
    return Spent(usd, not_priced(un).replace(UNKNOWN_PART, "") if un else "")


def limit(budget: float, held: dict[str, Any]) -> float:
    """The issue's limit: one `issues.budget`, and one more for each yes."""
    return budget * (1 + int(held.get("raised") or 0))
