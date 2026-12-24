"""The CR folder a brief of a role of unit `folder` names."""

from __future__ import annotations

from pathlib import Path

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo

FOLDERS = ("1-inbox", "2-backlog/P1", "2-backlog/P2", "2-backlog/P3", "2-backlog/P4", "3-ready")


def cr_folder(repo: Repo, unit: str) -> Path:
    """The CR folder a role of unit `folder` reads: absolute, or relative to the planning folder
    or the working folder, or a bare name found in the inbox, the backlog or `3-ready`."""
    changes = repo.changes.resolve()
    given = Path(unit)
    options = [given] if given.is_absolute() else [changes / given, Path.cwd() / given]
    prepared = {(changes / place).resolve() for place in FOLDERS}
    options += [changes / place / unit for place in FOLDERS]
    for p in options:
        if p.is_dir():
            found = p.resolve()
            if found.parent in prepared:
                return found
    raise ChantierError(
        f"brief: {unit} is not a CR folder of {', '.join(FOLDERS[:2])}..P4 or {FOLDERS[-1]}: "
        "a spec role works on an item of the inbox, the backlog or `3-ready`",
        EXIT_PRECONDITION,
    )
