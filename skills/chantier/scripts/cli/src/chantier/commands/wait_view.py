"""What `status`, `handoff`, `take` and `wait` print of a CR's open waits: the facts line, the
status segment, and the notes for a wait the forge reader cannot read."""

from __future__ import annotations

from typing import Any

from chantier.core import waits
from chantier.core.no_pr import recorded_study
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.core.waits import open_counted, what

GITLAB_NOTE = " (GitLab approval: cleared by hand until proved)"
OUTSIDE_NOTE = " (not in the batch's repository: cleared by hand)"
UNSEEN_NOTE = " (the forge cannot tell: cleared by hand)"


def unseen_keys(repo: Repo) -> set[str]:
    """The `<cr> <wait id>` keys the live forge reader's entry for this project names as waits the
    forge cannot tell about; none with no forge reader running."""
    from chantier.forge import state  # noqa: PLC0415 - slow import

    record = state.live_entry(repo.git_dir, state.FORGE) or {}
    mine = (record.get("projects") or {}).get((repo.project_dir or repo.root).name) or {}
    found = mine.get("waits_unseen")
    return {str(x) for x in found} if isinstance(found, list) else set()


def _suffix(w: dict[str, Any], key: str, notes: tuple[set[str], set[str]]) -> str:
    from chantier.forge import waits as forge_waits  # noqa: PLC0415 - slow import

    unseen, outside = notes
    if forge_waits.gitlab_unproved(w):
        return GITLAB_NOTE
    if key in outside:
        return OUTSIDE_NOTE
    return UNSEEN_NOTE if key in unseen else ""


def wait_line(repo: Repo, d: BatchRecord, c: CrEntry) -> str | None:
    """`<cr> waits for: w1 answer since HH:MM: "<ref>"; ...` for a CR with open waits, else None."""
    mine = open_counted(c)
    if not mine:
        return None
    notes = _notes(repo, d, mine)
    parts = [what(w) + _suffix(w, f"{c.id} {w['id']}", notes) for w in mine]
    return f"{c.id} waits for: " + "; ".join(parts)


def _notes(repo: Repo, d: BatchRecord, mine: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
    """(the waits the forge cannot tell about, the waits of another repository)."""
    if not any(w["type"] in waits.FORGE_TYPES for w in mine):
        return set(), set()
    from chantier.forge import waits as forge_waits  # noqa: PLC0415 - slow import

    return unseen_keys(repo), forge_waits.outside(repo, d)


def status_segment(repo: Repo, c: CrEntry) -> str:
    """` | waits: <type>[, <type>...]` for a status row, with `(the forge cannot tell...)` after
    a type the forge reader's entry names; empty for a CR with no open wait."""
    mine = open_counted(c)
    if not mine:
        return ""
    unseen = unseen_keys(repo) if any(w["type"] in waits.FORGE_TYPES for w in mine) else set()
    types = [w["type"] + (UNSEEN_NOTE if f"{c.id} {w['id']}" in unseen else "") for w in mine]
    return " | waits: " + ", ".join(types)


def open_keys(d: BatchRecord) -> frozenset[tuple[str, str]]:
    """`(cr, wait id)` of every open wait that counts, for `status`'s `wait-cleared@1` lines,
    which say to take the CR back: none of a study not ready, which only its drop ends."""
    crs = [c for c in d.crs if not recorded_study(c)]
    return frozenset((c.id, w["id"]) for c in crs for w in open_counted(c))
