"""The end-of-batch cleanup: the merged and done CRs' worktrees and branches, removed without
`--force`. One function for every caller (the end of the batch's last CR, `pause`, `agents set
stack -`); it imports neither `endpause` nor `closing`, which both use it."""

from __future__ import annotations

from pathlib import Path

from chantier.commands.crs import short_head
from chantier.core import environments, places
from chantier.core.ended import DONE
from chantier.core.git import branch_exists, git, refusal
from chantier.core.heads import same_head
from chantier.core.no_pr import opens_pr
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo

__all__ = ["KEPT", "clean_merged", "done_kept", "elsewhere_line"]

KEPT = (
    "kept: remove them once their Driver has ended, or on the user's word at "
    "`close`, which names them"
)
KEPT_DONE = (
    "kept: a done CR's worktree and branch with commits of their own stay; check that nothing "
    "in them is still wanted before removing them by hand"
)


def _cwd(repo: Repo) -> Path:
    return repo.clone if repo.external else repo.root


def done_kept(repo: Repo, c: CrEntry) -> str | None:
    """Why a done CR's worktree and branch both stay, or None: the hand-back recorded commits of
    its own (or could not count them), or the branch's head is no longer the head it recorded.
    The test is the record's, never the default branch at cleanup time; read before any
    removal. A plain study has no branch: nothing of it is kept."""
    seen = c.no_pr
    if c.status != DONE or seen is None or not opens_pr(c):
        return None
    if seen.commits or seen.uncounted:
        n = len(seen.commits)
        return (
            "own commits not counted at its hand-back"
            if seen.uncounted
            else f"{n} commit{'' if n == 1 else 's'} of its own at its hand-back"
        )
    cwd = _cwd(repo)
    at = f"handed back at {seen.head[:7] or '?'}"
    if c.branch and branch_exists(c.branch, cwd):
        head = git(
            "rev-parse", "--verify", "--quiet", f"refs/heads/{c.branch}", cwd=cwd, check=False
        )
        if not same_head(seen.head, head):
            return f"its branch moved after its hand-back ({head[:7]}, {at})"
    if c.worktree and Path(c.worktree).is_dir():
        head = git("rev-parse", "--verify", "--quiet", "HEAD", cwd=c.worktree, check=False)
        if head and not same_head(seen.head, head):
            return f"its worktree moved after its hand-back ({head[:7]}, {at})"
    return None


def _quoted(path: str) -> str:
    return f'"{path}"' if " " in path else path


def elsewhere_line(repo: Repo, c: CrEntry) -> str:
    """What to do with a CR's worktree and files folder on another machine, which no command here
    reaches. The paths are that machine's: printed to the session, never written in a published
    file. No command for work that the last observation shows as not pushed."""
    place = c.places.get(c.environment or "") or places.Place()
    worktree, files = place.worktree or "?", place.files or "?"
    line = f"cleanup: {c.id} on {c.environment} kept: {worktree} and {files}"
    look = "look at it before removing anything"
    seen = place.seen
    if seen is None:
        return f"{line}; nothing was seen of its worktree: {look}"
    if seen.get("changed") or seen.get("pushed") != seen.get("head"):
        head, changed = short_head(str(seen.get("head", ""))), seen.get("changed", 0)
        return f"{line}; holds work not pushed (head {head}, {changed} files): {look}"
    env = environments.find(repo, c.environment or "")
    if env is None:
        return f"{line}; {c.environment} is logged out: remove them there"
    clone = f"git -C {_quoted(env.clone)}"
    return (
        f"{line}; remove them there: {clone} worktree remove {_quoted(worktree)}, "
        f"{clone} branch -D {c.branch}, then delete {_quoted(files)}"
    )


def _cleanup(repo: Repo, c: CrEntry, kept: str | None) -> tuple[str, bool]:
    """One merged or done CR's worktree and branch, removed without `--force`; its line, and
    whether something was left. `kept`: why a done CR's both stay (`done_kept`)."""
    if c.agent:
        return f"cleanup: {c.id} kept: agent {c.agent} still held", True
    if kept:
        where = places.shown(c)
        return f"cleanup: {c.id} worktree {where} and branch {c.branch} kept: {kept}", True
    cwd = _cwd(repo)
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
    if c.environment:
        here = f"; here {' and '.join(gone)} removed" if gone else ""
        return f"{elsewhere_line(repo, c)}{here}", False
    done = f"{' and '.join(gone)} removed" if gone else "worktree and branch already gone"
    return f"cleanup: {c.id} {done}", False


def clean_merged(repo: Repo, d: BatchRecord) -> tuple[list[str], list[str]]:
    """Each merged or done CR of `d` cleaned: the `cleanup:` lines, and the `kept:` lines when
    something stayed (else none)."""
    lines: list[str] = []
    left = kept_done = False
    for c in (x for x in d.crs if x.status in {"merged", DONE}):
        why = None if c.agent else done_kept(repo, c)  # before any removal
        line, stayed = _cleanup(repo, c, why)
        lines.append(line)
        kept_done = kept_done or bool(why)
        left = left or (stayed and not why)
    return lines, [*([KEPT] if left else []), *([KEPT_DONE] if kept_done else [])]
