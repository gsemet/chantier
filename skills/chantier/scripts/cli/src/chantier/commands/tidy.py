"""The end-of-batch cleanup: the merged CRs' worktrees and branches, removed without `--force`.
One function for every caller (the end of the batch's last CR, `pause`, `agents set stack -`);
it imports neither `endpause` nor `closing`, which both use it."""

from __future__ import annotations

from pathlib import Path

from chantier.core.git import branch_exists, refusal
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo

__all__ = ["KEPT", "clean_merged"]

KEPT = (
    "kept: remove them once their Driver has ended, or on the user's word at "
    "`close`, which names them"
)


def _cleanup(repo: Repo, c: CrEntry) -> tuple[str, bool]:
    """One merged CR's worktree and branch, removed without `--force`; its line, and whether
    something was left."""
    if c.agent:
        return f"cleanup: {c.id} kept: agent {c.agent} still held", True
    cwd = repo.clone if repo.external else repo.root
    gone: list[str] = []
    if c.worktree and Path(c.worktree).exists():
        why = refusal("worktree", "remove", c.worktree, cwd=cwd)
        if why:
            return f"cleanup: {c.id} worktree {c.worktree} not removed: {why}", True
        gone.append(f"worktree {c.worktree}")
    if c.branch and branch_exists(c.branch, cwd):
        why = refusal("branch", "-D", c.branch, cwd=cwd)
        if why:
            return f"cleanup: {c.id} branch {c.branch} not removed: {why}", True
        gone.append(f"branch {c.branch}")
    if gone:
        return f"cleanup: {c.id} {' and '.join(gone)} removed", False
    return f"cleanup: {c.id} worktree and branch already gone", False


def clean_merged(repo: Repo, d: BatchRecord) -> tuple[list[str], list[str]]:
    """Each merged CR of `d` cleaned: the `cleanup:` lines, and the one `kept:` line when
    something stayed (else none)."""
    done = [_cleanup(repo, c) for c in d.crs if c.status == "merged"]
    return [t for t, _ in done], [KEPT] if any(left for _, left in done) else []
