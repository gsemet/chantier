"""The `newest@1` line of the project's journal. A start that reads a model through a
`newest-<family>` entry compares it with the newest one recorded for its host and family: a newer
model appends a line that wakes a watcher, the first record of a family appends one told to no
one (no watcher prints it), an equal or older model appends nothing. Claude Code picks a family's
version itself: nothing is recorded there. The Configuration page shows the last move of each
family still in use."""

from __future__ import annotations

from typing import Any

from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.forge import journal as forge_journal
from chantier.forge.schemas_newest import newest_text
from chantier.playbook import models

TYPE = "newest@1"
UNTOLD_HOSTS = ("claude",)


def _moves(repo: Repo) -> list[dict[str, Any]]:
    entries = forge_journal.read(repo.store, repo.changes)[0]
    return [e for e in entries if e.get("type") == TYPE and forge_journal.listed(e)]


def _version(ident: str) -> tuple[int, ...]:
    found = models.family_of(ident)
    return found[1] if found else ()


def _recorded(moves: list[dict[str, Any]], host: str, family: str) -> str | None:
    """The newest model recorded for a host and family, None with none."""
    mine = [e["new"] for e in moves if e["host"] == host and e["family"] == family]
    return max(mine, key=_version) if mine else None


def _events(
    moves: list[dict[str, Any]], host: str, role: str, chosen: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in chosen:
        ident = str(entry["id"]).rpartition("/")[2]
        found = models.family_of(ident)
        if not found:
            continue
        family, version = found
        old = _recorded(moves, host, family)
        if old and _version(old) >= version:
            continue
        out.append(
            {
                "type": TYPE,
                "host": host,
                "family": family,
                "old": old,
                "new": ident,
                "role": role,
                "generic": entry.get("mode") == "generic",
                "wakes": old is not None,
            }
        )
    return out


def note(repo: Repo, host: str, role: str, chosen: list[dict[str, Any]]) -> list[str]:
    """Record what a start of `role` reads through `newest-` (`chosen`: the entries its start block
    names) and the lines to tell: one for each newer model, a warning when the journal cannot be
    read or written (a start is never stopped by it)."""
    named = [e for e in chosen if e.get("alias")]
    if host in UNTOLD_HOSTS or not named:
        return []
    try:
        written = forge_journal.append(repo, _events(_moves(repo), host, role, named), "cli")
    except (ChantierError, OSError, ValueError) as e:
        return [f"warning: the newest model was not recorded: {e}"]
    return [newest_text(e) for e in written if e["wakes"]]


def moves_in_use(repo: Repo, hosts: dict[str, Any]) -> list[dict[str, Any]]:
    """The last move of each host and family a role's list still names (`hosts`: the view's)."""
    used = {
        (host, models.family_of(m["id"])[0])  # type: ignore[index]
        for host, one in hosts.items()
        for row in one["roles"]
        for key in ("model", "escalation")
        for m in (row.get(key) or {}).get("list", [])
        if m.get("alias")
    }
    try:
        moves = _moves(repo)
    except (ChantierError, OSError, ValueError):
        return []
    last: dict[tuple[str, str], dict[str, Any]] = {}
    for e in moves:
        key = (e["host"], e["family"])
        if key in used and e["old"] is not None:
            held = last.get(key)
            if held is None or _version(e["new"]) >= _version(held["new"]):
                last[key] = e
    return [
        {
            "host": e["host"],
            "family": e["family"],
            "old": e["old"],
            "new": e["new"],
            "role": e["role"],
            "generic": e["generic"],
            "at": e["t"],
        }
        for e in last.values()
    ]
