"""A planning surface as a whole, with no project named: what the Chief of Staff's commands work
on. They ignore `--project`: it only says which surface, for a folder that is in none."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

from chantier.core import repo as repos
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git

NO_SURFACE = (
    "no planning surface here: this command works on a whole surface, so run it at the surface's "
    "root; a project with no surface has its Site Manager, /chantier:site-manager"
)


def _at(folder: Path) -> Path | None:
    """The root of the surface `folder` is in (a project's folder inside it too), else None."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=folder, check=False)
    if not common:
        return None
    root = Path(common).resolve().parent
    if (root / repos.CHANGES).is_dir():  # direct: no store yet
        return None
    return root if repos.surface_projects(root) else None


def _of_option(cwd: Path) -> Path | None:
    """The surface of the project `--project` names, None with none or a folder that is not one."""
    if not repos.PROJECT:
        return None
    try:
        found = repos.Repo.find(cwd, readonly=True)
    except ChantierError:
        return None
    return found.surface_root if found.external else None


def session_folder() -> Path:
    return Path(os.environ.get("CHANTIER_ROOT") or os.getcwd())


def found_root(cwd: Path | None = None) -> Path | None:
    cwd = cwd or session_folder()
    return _at(cwd) or _of_option(cwd)


def root_of(cwd: Path | None = None) -> Path:
    if (root := found_root(cwd)) is None:
        raise ChantierError(NO_SURFACE, EXIT_PRECONDITION)
    return root


def projects(root: Path) -> dict[str, repos.Repo]:
    """Each project of the surface by its folder, read only."""
    return {
        name: repos.Repo.find(project=str(root / "projects" / name), readonly=True)
        for name in repos.surface_projects(root)
    }


def home(root: Path) -> repos.Repo:
    """The project a command of the whole surface starts from, for what needs one (the surface's
    git folder, the Board's start): chantier's own, so its checkout runs its own code, else the
    first."""
    names = repos.surface_projects(root)
    name = "chantier" if "chantier" in names else names[0]
    return repos.Repo.find(project=str(root / "projects" / name), readonly=True)


def as_a_whole(of: repos.Repo) -> repos.Repo:
    """`of` seen as the surface itself: its configuration is the surface's own file alone, never
    a project's."""
    root = of.surface_root
    return replace(of, root=root, project_dir=root)
