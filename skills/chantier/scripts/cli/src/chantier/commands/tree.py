"""What `verdict`, `ship`, `handback` and the carries read of a CR's worktree: the worktree on this
machine, or, for a CR whose Driver runs on another, the main clone with what that machine said of
its worktree."""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from chantier.commands.crs import cr_worktree, dirty_files
from chantier.core import places
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.records import CrEntry
from chantier.core.repo import Repo


class Tree(NamedTuple):
    """The folder to run git reads in, the CR's head, `git status --porcelain` of its worktree and
    the remote-tracking head of its branch (empty: never pushed)."""

    folder: Path
    head: str
    dirty: str
    pushed: str


def main_clone(repo: Repo) -> Path:
    return repo.clone if repo.external else repo.root


def read_folder(repo: Repo, c: CrEntry) -> Path:
    """The folder of this machine to run git reads of `c`'s commits in."""
    return main_clone(repo) if places.away(c) else cr_worktree(c)


def tree_of(repo: Repo, c: CrEntry) -> Tree:
    if places.away(c):
        seen = places.seen(c)
        if seen is None:
            raise ChantierError(f"{c.id}: {places.not_seen(c)}", EXIT_PRECONDITION)
        return Tree(main_clone(repo), seen.head, "\n".join(seen.porcelain), seen.pushed)
    wt = cr_worktree(c)
    ref = f"{repo.config['remote']}/{c.branch}"
    return Tree(
        wt,
        git("rev-parse", "HEAD", cwd=wt),
        dirty_files(wt),
        git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False),
    )
