"""The CR folder a brief of a role of unit `folder` names."""

from __future__ import annotations

from pathlib import Path

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.no_pr import says_study
from chantier.core.repo import Repo
from chantier.lifecycle.stages import STATE_FOLDERS

FOLDERS = ("1-inbox", "2-backlog/P1", "2-backlog/P2", "2-backlog/P3", "2-backlog/P4", "3-ready")


def _is_study_folder(folder: Path) -> bool:
    spec = folder / "03-change-spec.md"
    return spec.is_file() and says_study(spec.read_text(encoding="utf-8"))


def cr_folder(repo: Repo, unit: str) -> Path:
    """The CR folder a role of unit `folder` reads: absolute, or relative to the planning folder
    or the working folder, or a bare name found in the inbox, the backlog or `3-ready`, or, for
    a study's review, among the batch's CRs whose specification says `kind: study`."""
    changes = repo.changes.resolve()
    given = Path(unit)
    options = [given] if given.is_absolute() else [changes / given, Path.cwd() / given]
    prepared = {(changes / place).resolve() for place in FOLDERS}
    batched = [(changes / "4-batch" / stage).resolve() for stage in STATE_FOLDERS]
    options += [changes / place / unit for place in FOLDERS] + [p / unit for p in batched]
    for p in options:
        if p.is_dir():
            found = p.resolve()
            if found.parent in prepared or (found.parent in batched and _is_study_folder(found)):
                return found
    raise ChantierError(
        f"brief: {unit} is not a CR folder of {', '.join(FOLDERS[:2])}..P4 or {FOLDERS[-1]}: "
        "a spec role works on an item of the inbox, the backlog or `3-ready`",
        EXIT_PRECONDITION,
    )
