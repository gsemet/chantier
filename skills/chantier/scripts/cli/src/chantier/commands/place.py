"""What the main machine reads of a CR's worktree: the worktree itself when the CR's Driver runs
here, else what its machine said of it (`core/observation.py`, kept in `CrEntry.places`), with the
main clone for the commits it has. A command never guesses: with neither, it reads nothing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.commands.carry import base_refs, move_state
from chantier.core import places
from chantier.core.git import git, run
from chantier.core.observation import Observation
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.rails_round import worktree_print


def clone(repo: Repo) -> Path:
    return repo.clone if repo.external else repo.root


def _has(folder: Path, sha: str) -> bool:
    return run("cat-file", "-e", f"{sha}^{{commit}}", cwd=folder)[0] == 0


def holding(repo: Repo, c: CrEntry, sha: str) -> Path | None:
    """The folder of this machine to read `sha` of `c` in: its worktree, or, held elsewhere, the
    main clone when it has the commit."""
    if places.away(c):
        return clone(repo) if _has(clone(repo), sha) else None
    return Path(c.worktree) if c.worktree and Path(c.worktree).is_dir() else None


def at_head(repo: Repo, c: CrEntry) -> tuple[Path, str] | None:
    """The CR's head and a folder of this machine that holds it: the worktree and its `HEAD`, or,
    held elsewhere, the main clone and the head its machine said, once the clone has it."""
    if places.away(c):
        seen = places.seen(c)
        folder = holding(repo, c, seen.head) if seen else None
        return (folder, seen.head) if seen and folder else None
    if not c.worktree or not Path(c.worktree).is_dir():
        return None
    wt = Path(c.worktree)
    head = git("rev-parse", "--verify", "--quiet", "HEAD", cwd=wt, check=False)
    return (wt, head) if head else None


def round_print(c: CrEntry) -> dict[str, Any]:
    """The worktree's head and the fingerprint of its content a round keeps; empty when nothing
    says them."""
    if not places.away(c):
        return worktree_print(Path(c.worktree) if c.worktree else None)
    seen = places.seen(c)
    return {"wt_head": seen.head, "wt_state": seen.wt_state} if seen else {}


def base_told(repo: Repo, d: BatchRecord, c: CrEntry, seen: Observation) -> str:
    """The SHA of the base the head sits on, from the tips its machine said are below it: the
    nearest of the candidates of `carry.head_base`, a tie to the first; "" when none is one."""
    tips = {t.ref: t for t in seen.tips}
    found = [
        (tips[ref].distance, i, tips[ref].sha)
        for i, (_, ref) in enumerate(base_refs(repo, d, c))
        if ref in tips
    ]
    return min(found)[2] if found else ""


def move_state_of(repo: Repo, d: BatchRecord, c: CrEntry) -> dict[str, str]:
    """The head and the base's SHA a `phase <cr> rebase` records (`carry.move_state`)."""
    if not places.away(c):
        wt = Path(c.worktree)
        return move_state(repo, d, c, wt) if wt.is_dir() else {}
    seen = places.seen(c)
    if seen is None or seen.changed:
        return {}
    base = base_told(repo, d, c, seen)
    return {"head": seen.head, "base_sha": base} if base else {}
