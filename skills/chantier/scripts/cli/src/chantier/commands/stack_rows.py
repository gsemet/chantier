"""The stack as it stands, one row per CR: what `take stack` and `stack` with no CR print."""

from __future__ import annotations

from chantier.commands.crs import short_head
from chantier.commands.forge_stack_gitlab import GITLAB_LINK
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.stack_apart import parked_lines
from chantier.stacks import chain, held_lines, off_place, stack_base
from chantier.status.gate import pr_number


def branch_ref(repo: Repo, branch: str) -> str:
    """A branch as an agent names it: the default branch on the remote."""
    return (
        f"{repo.config['remote']}/{branch}" if branch == repo.config["default_branch"] else branch
    )


def _stack_ref(d: BatchRecord, c: CrEntry, repo: Repo) -> str:
    """The ref under the CR's PR in the stack, which the stack driver sets."""
    return branch_ref(repo, stack_base(d, c, repo, planned=True))


def shown_pr(c: CrEntry) -> str:
    """The CR's PR for an agent: the link, marked `(merged)` when it is the release PR its merge
    recorded, else `none`."""
    shown = c.shown_pr()
    if not shown:
        return "none"
    return shown if c.pr else f"{shown} (merged)"


def stack_lines(repo: Repo, batch: str, d: BatchRecord) -> list[str]:
    """The chain line, then one line per CR."""
    crs = chain(d)
    return (
        [f"the stack of batch {batch}: {' → '.join(x.id for x in crs)}"]
        + [
            f"{x.id} {stack_label(x)} worktree {x.worktree} branch {x.branch} "
            f"base {_stack_ref(d, x, repo)} PR {shown_pr(x)} head {short_head(x.head) or '-'} "
            f"{_last_restack(x)}{_off_place_tail(d, x, repo)}"
            for x in crs
        ]
        + held_lines(d, repo)
        + parked_lines(d)
    )


def stack_label(c: CrEntry) -> str:
    """A stack row's label: the CR's recorded status, then, with a PR, its draft flag as last
    recorded and its number (`ready, PR draft (#251)`)."""
    if not c.pr:
        return c.status
    flag = "draft not read" if c.pr_draft is None else "draft" if c.pr_draft else "out of draft"
    gl = GITLAB_LINK.match(c.pr)
    ref = f"!{gl[3]}" if gl else pr_number(c.pr)
    return f"{c.status}, PR {flag}" + (f" ({ref})" if ref else "")


def _off_place_tail(d: BatchRecord, c: CrEntry, repo: Repo) -> str:
    """The end of a stack row for a working CR whose PR is not on its place: it is to come."""
    off = off_place(d, c, repo)
    if off is None:
        return ""
    return (
        f" not on its place: its PR is on {off[0]}; to come until its Driver rebases "
        f"(note rebase: stacked on {off[1]})"
    )


def _last_restack(c: CrEntry) -> str:
    """The CR's last note that starts with `restack:`, whole; `restack: none` with no such note."""
    found = [n for n in c.notes if n.startswith("restack:")]
    return found[-1] if found else "restack: none"
