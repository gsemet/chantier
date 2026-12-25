"""`push`: chantier's own update of a CR's own recorded branch after a rebase, declared legitimate
by this command: one `git push --force-with-lease=<branch>:<expected>`, from the CR's worktree, by
a caller that holds the lease. Never `--force`, never `--no-verify`, no retry, no forge call."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from chantier.commands.chain_check import off_chain_now
from chantier.commands.crs import batch_cr, cr_worktree, short_head
from chantier.commands.driver_notes import record_own_phase
from chantier.core import handover, leases, places
from chantier.core.errors import EXIT_CONFLICT, EXIT_EXTERNAL, EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.no_pr import refuse_study
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch
from chantier.stacks import chain

ONLY = "push only pushes a CR's recorded chantier/* branch"


def push(args: argparse.Namespace) -> list[str]:
    repo = Repo.find()
    batch, d, c = batch_cr(repo, args.cr, args.batch)
    unit = checked(repo, args, d, c)
    if places.away(c):
        raise ChantierError(f"push {c.id}: held on {c.environment}: push there", EXIT_PRECONDITION)
    wt = cr_worktree(c)
    refuse_worktree(c.id, c.branch, wt)
    claim_push(repo, batch, args, c.id, unit)
    remote = repo.config["remote"]
    expected = remote_head(wt, remote, c.branch)
    run_push(c.id, c.branch, wt, remote, expected)
    head = git("rev-parse", "HEAD", cwd=wt)
    record_push(repo, batch, args, c, unit, head, expected)
    # the CR's own push: whether its head is on the chain, before it opens or ships the PR
    off = off_chain_now(repo, batch, c.id) if args.unit is None else []
    return [pushed_line(c.branch, head, remote, expected), *off]


def checked(repo: Repo, args: argparse.Namespace, d: BatchRecord, c: CrEntry) -> str:
    """The push's refusals read from the record; the unit whose lease it holds."""
    refuse_study(c)
    if args.unit == "stack":
        handover.refuse_stack_push(d, c)
    handover.refuse(c)
    unit = _unit(d, c, args.unit)
    _refuse_branch(repo, c)
    if leases.lease_of(d, unit) is None:
        raise ChantierError(
            f"push needs a held lease; {unit} has none (`help lease`)", EXIT_PRECONDITION
        )
    leases.require(repo, d, unit, args.lease, f"push {c.id}")
    return unit


def claim_push(repo: Repo, batch: str, args: argparse.Namespace, cr: str, unit: str) -> None:
    with RenderedBatch(repo, batch, actor="driver") as b:
        claimed = leases.claim(b, unit, args.lease, what=f"push {cr}", required=True)
        if claimed is not None:
            b.log("lease", unit, lease=args.lease)
        if args.unit is None:  # the CR's own push starts its `pr` step, whatever git answers
            record_own_phase(b, cr, claimed, "pr")


def remote_head(wt: Path, remote: str, branch: str) -> str:
    """The branch's remote-tracking head, the push's expected value; empty for none."""
    ref = f"refs/remotes/{remote}/{branch}"
    return git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False)


def pushed_line(branch: str, head: str, remote: str, expected: str) -> str:
    shown = f"was {short_head(expected)}" if expected else f"new branch on {remote}"
    return f"pushed {branch} at {short_head(head)} ({shown})"


def unrecorded(cr: str, branch: str, head: str, why: str, code: int) -> ChantierError:
    return ChantierError(
        f"push {cr}: pushed {branch} at {short_head(head)} but nothing was recorded: {why}", code
    )


def record_push(  # noqa: PLR0913, PLR0917 - the CR, the unit and the two heads
    repo: Repo,
    batch: str,
    args: argparse.Namespace,
    c: CrEntry,
    unit: str,
    head: str,
    expected: str,
) -> None:
    try:
        with RenderedBatch(repo, batch, actor="driver") as b:
            leases.claim(b, unit, args.lease, what=f"push {c.id}", required=True)
            b.log("push", c.id, unit=unit, branch=c.branch, head=head, expected=expected)
    except ChantierError as e:
        # a lease that ended during the push: `claim lost`, or the stack's number's own refusal
        if e.code not in (EXIT_CONFLICT, EXIT_PRECONDITION):
            raise
        raise unrecorded(c.id, c.branch or "", head, str(e), e.code) from e


def _unit(d: BatchRecord, c: CrEntry, unit: str | None) -> str:
    """The unit whose lease the push needs: the CR's own, the stack's, or a QA order's."""
    if unit is None:
        return c.id
    if unit == "stack":
        if d.mode != "stack" or c.id not in {x.id for x in chain(d)}:
            raise ChantierError(
                f"push --unit stack: {c.id} is not in the chain of a stack batch; "
                "push it with its own lease (no --unit)",
                EXIT_PRECONDITION,
            )
        return unit
    order = next((o for o in d.orders if o.id == unit), None) if leases.is_order(unit) else None
    if order is None or order.kind != "qa" or order.cr != c.id:
        raise ChantierError(
            f"push --unit {unit}: not a QA order of {c.id}; "
            "use --unit stack, an order of this CR, or no --unit",
            EXIT_PRECONDITION,
        )
    return unit


def _refuse_branch(repo: Repo, c: CrEntry) -> None:
    if not c.branch:
        raise ChantierError(
            f"push {c.id}: no branch recorded; `take {c.id}` records it", EXIT_PRECONDITION
        )
    if not c.branch.startswith("chantier/") or c.branch == repo.config["default_branch"]:
        raise ChantierError(f"push {c.id}: {ONLY}, not {c.branch}", EXIT_PRECONDITION)


def refuse_worktree(cr: str, branch: str | None, wt: Path) -> None:
    if git("status", "--porcelain", "--untracked-files=normal", cwd=wt):
        raise uncommitted(cr)
    on = git("symbolic-ref", "--quiet", "--short", "HEAD", cwd=wt, check=False)
    if on != branch:
        raise wrong_branch(cr, branch, str(wt), on)


def uncommitted(cr: str) -> ChantierError:
    return ChantierError(
        f"push {cr}: the worktree has uncommitted work: commit first, then push",
        EXIT_PRECONDITION,
    )


def wrong_branch(cr: str, branch: str | None, wt: str, on: str) -> ChantierError:
    return ChantierError(
        f"push {cr}: check out {branch} in {wt} (HEAD is {on or 'detached'})", EXIT_PRECONDITION
    )


def run_push(cr: str, branch: str | None, wt: Path, remote: str, expected: str) -> None:
    """The one push, outside any lock; git's own text is kept as git printed it."""
    p = subprocess.run(
        [
            "git",
            "--no-pager",
            "push",
            f"--force-with-lease={branch}:{expected}",
            remote,
            f"HEAD:refs/heads/{branch}",
        ],
        cwd=wt,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        check=False,
    )
    if p.returncode != 0:
        raise ChantierError(
            f"push {cr}: git refused the push of {branch}; nothing recorded "
            "(`help refused-push`)\n" + (p.stderr or p.stdout).strip(),
            EXIT_EXTERNAL,
        )
