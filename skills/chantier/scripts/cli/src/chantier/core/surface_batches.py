"""The other batches of a planning surface, read from the projects' folders: no lock, no git
call, nothing written. A session sees them, with the Drivers each runs; none is refused."""

from __future__ import annotations

from typing import TYPE_CHECKING

from chantier.core.errors import ChantierError
from chantier.core.files import rel_in
from chantier.core.repo import Repo, surface_projects
from chantier.store import SurfaceStore

if TYPE_CHECKING:
    from chantier.core.records import BatchRecord


def open_record(name: str, repo: Repo) -> tuple[BatchRecord | None, bool]:
    """The open batch of another project of the surface, read with no lock: `(record, False)`,
    `(None, False)` when the project has none, `(None, True)` when its `batch.json` is
    unreadable."""
    from chantier.core.records import read_batch_json  # noqa: PLC0415

    store = project_store(name, repo)
    path = store.root / "4-batch" / "batch.json"
    if not store.is_file(rel_in(store.root, path)):
        return None, False
    try:
        return read_batch_json(store, path), False
    except (ChantierError, OSError, ValueError):
        return None, True


def project_store(name: str, repo: Repo) -> SurfaceStore:
    """The planning folder of a project of the surface, as a store (building creates no file)."""
    folder = repo.surface_root / "projects" / name
    return SurfaceStore(folder / "changes", folder, repo.git_dir)


def _one(name: str, repo: Repo) -> str | None:
    from chantier import rails  # noqa: PLC0415 - lazy pydantic
    from chantier.status.words import steering_word  # noqa: PLC0415

    d, unreadable = open_record(name, repo)
    if unreadable:
        return f"{name}: batch.json unreadable"
    if d is None:
        return None
    state = "closing" if d.closing else d.status
    drivers = len(rails.held(d)) + (1 if d.stack_agent else 0)
    return (
        f"{name} {d.id} {state}, steering {steering_word(d.steering)}, "
        f"{drivers} Driver{'' if drivers == 1 else 's'}"
    )


def other_batches(repo: Repo) -> str | None:
    """`other batches on this surface: ...`, one line, by project; None in-project or when no
    other project holds a batch."""
    if not repo.external:
        return None
    own = repo.project_folder.name
    found = [
        line
        for name in surface_projects(repo.surface_root)
        if name != own and (line := _one(name, repo))
    ]
    return f"other batches on this surface: {'; '.join(found)}" if found else None
