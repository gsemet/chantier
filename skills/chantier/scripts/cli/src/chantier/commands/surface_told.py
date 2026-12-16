"""The line that wakes a project the surface keeps a freed slot for: appended to its journal once
the slot is reserved (`surface_slots.reserve`), outside the surface lock. The batch's save path
(`lifecycle/session.py`) imports it only when a change freed a slot."""

from __future__ import annotations

from typing import Any

from chantier.core import surface_slots
from chantier.core.repo import Repo
from chantier.forge import journal


def freed(repo: Repo, count: int, freed_by: str, tell_own: bool = False) -> list[str]:
    """What follows a saved change that lowered the project's workers by `count`: with a limit
    set, the slots are reserved (under the surface lock) and one `surface-slot@1` line goes to the
    journal of each entitled project other than this one (this one too with `tell_own`: a change
    made on the board has no Foreman to tell it), the lock released first (two projects'
    journals are never held while this lock is). Returns the lines' texts."""
    if not repo.external or surface_slots.cap(repo) is None:
        return []
    with surface_slots.locked(repo):
        made = surface_slots.reserve(repo, f"{surface_slots.project_of(repo)} {freed_by}", count)
    told: list[str] = []
    for r in made:
        if tell_own or not r["own"]:
            told.append(tell(repo, r))
    return told


def tell(repo: Repo, r: dict[str, Any]) -> str:
    """Append the `surface-slot@1` line of a reservation to the journal of its project, which
    wakes that project's watcher; returns its text."""
    other = Repo.find(project=str(repo.surface_root / "projects" / r["project"]), readonly=True)
    event = {
        "type": "surface-slot@1",
        "audience": [journal.PROJECT],
        "project": r["project"],
        "batch": r["batch"],
        "cr": r["cr"],
        "until": r["until"],
        "from": r["from"],
    }
    journal.append(other, [event], "cli")
    return journal.event_text(event)
