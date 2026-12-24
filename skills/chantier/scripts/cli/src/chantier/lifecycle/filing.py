"""Filing a request: a path as shown to the user, a slug from a title, a new inbox folder; the
empty stage folders `init` creates."""

from __future__ import annotations

import re
from pathlib import Path

from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo
from chantier.lifecycle.stages import stage_layout


def shown(repo: Repo, path: Path) -> str:
    try:
        return path.relative_to(repo.session_root).as_posix()
    except ValueError:
        return path.as_posix()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "cr"


def new_request(
    repo: Repo, slug: str, raw: bytes, hint: str = "file it again with --slug <other>"
) -> Path:
    """A new inbox folder, the request kept as received. The caller holds `changes_lock`."""
    folder = stage_layout(repo)["inbox"] / slug
    repo.check_publish([folder, folder / "intake" / "request.md"])
    try:
        repo.store.make_folder(repo.rel(folder), False)
    except FileExistsError as e:
        raise ChantierError(
            f"CR folder already exists: {shown(repo, folder)}; {hint}", EXIT_PRECONDITION
        ) from e
    try:
        repo.store.make_folder(repo.rel(folder / "intake"), True)
        repo.store.write_bytes(repo.rel(folder / "intake" / "request.md"), raw)
    except OSError as e:
        raise ChantierError(
            f"could not finish filing {folder}; preserve it for recovery: {e}", EXIT_EXTERNAL
        ) from e
    return folder


def stage_folders(repo: Repo) -> list[Path]:
    """The folders `init` creates: `batches` is the parent of the three state folders, made with
    them."""
    return [f for k, f in stage_layout(repo).items() if k != "batches"]


def make_stages(repo: Repo, stages: list[Path]) -> list[str]:
    lines = []
    for folder in stages:
        existed = repo.store.is_dir(repo.rel(folder))
        repo.store.make_folder(repo.rel(folder), True)
        lines.append(f"{'exists ' if existed else 'created'} {shown(repo, folder)}")
    return lines
