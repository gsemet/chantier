"""`chantier release` and `chantier cancel`."""

from __future__ import annotations

import argparse
from pathlib import Path

from chantier import procs
from chantier.commands.endpause import end_of_batch
from chantier.commands.orders_drop import check_stays
from chantier.core import leases
from chantier.core.batch import check_epoch, find_cr_batch
from chantier.core.ended import ABANDONED, DONE
from chantier.core.errors import EXIT_BUDGET, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.records import LIVE, TRASH, CrEntry
from chantier.core.releases import grant_of, over_amount, own_grant
from chantier.core.repo import Repo
from chantier.gate_slots import mtime, slot_of
from chantier.lifecycle.moveout import check_drop_free, leave_batch, pr_clause
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock
from chantier.rails import over_budget, spent_text
from chantier.rails_release import NO_GO_NEEDED, fix_go, release_go


def release(args: argparse.Namespace) -> tuple[list[str], int]:
    """The release CR's attempts and its irreversible actions: none before every CR it waits for
    is merged and the release PR is merged (the user's, or the steering session's under the grant);
    then the merge is the go, else each one is approved by the user, or allowed by the grant the
    user gave, within the budget. While the release PR is recorded and not merged, `go` answers
    from the grant alone (`merge` with none) and spends no approval. A fix's merge is an action too:
    `go` on the fix CR, under the grant alone."""
    repo = Repo.find()
    batch = find_cr_batch(repo, args.cr, args.batch)
    fresh: list[str] = []
    if args.action == "go":  # the only action that checks the budget: on the real spend
        from chantier.commands.batch_status import refresh_for_check  # noqa: PLC0415 - slow

        fresh = refresh_for_check(repo, batch, "driver")
    with RenderedBatch(repo, batch, actor="driver") as b:
        c = b.cr(args.cr)
        is_fix = c.kind == "fix" and args.action == "go"
        if c.kind != "release" and not is_fix:
            raise ChantierError(f"{args.cr} is not a release CR of the batch", EXIT_USAGE)
        if not is_fix:
            _check_here(c)
        if c.status in LIVE:  # a Driver's command; the Foreman's `go` on a ready fix has none
            what = f"release {args.action} {c.id}"
            leases.claim(b, c.id, args.lease, what=what, required=True)
        if args.action == "start":  # a new attempt, on the branch the Driver set on the base
            # a merged PR of an earlier attempt is not this one's
            # (a merged PR is already cleared by `release_merged`; an attempt refreshes the
            # recorded release PR, and a Driver that opens another records it with `ship`)
            b.touch(c, attempts=c.attempts + 1, head=None)
            b.log("release-start", args.cr)
            return [f"attempt {c.attempts}: the procedure starts from its first step"], 0
        if not (args.note or "").strip():
            raise ChantierError(f'release {args.action} {args.cr} --note "<…>"', EXIT_USAGE)
        if args.action == "published":
            return _published(b, c, args.note), 0
        result, why = fix_go(b, c, args.note) if is_fix else release_go(b, c, args.note)
        words, code = _answer(b, c, (result, why), args.note, is_fix)
        return [*words, *fresh], code


def _published(b: RenderedBatch, c: CrEntry, note: str) -> list[str]:
    """A publication counts on the release's grant and among what it did."""
    if grant_of(b.record, c) is None:
        raise ChantierError(f"no release grant recorded: `order grant {c.id}` first")
    grant = own_grant(b.record, c)
    grant.published += 1
    c.append("notes", f"published: {note}")
    c.append("release_actions", f"published: {note}")
    b.touch(c)
    b.log("release-published", c.id, note=note)
    return [f"release {grant.published} published: {note}"]


def _check_here(c: CrEntry) -> None:
    """A release that left the batch, is leaving it or was abandoned does nothing more here."""
    gone = (
        "was abandoned"
        if c.status == ABANDONED
        else "left the batch"
        if c.status == "cancelled"
        else "is leaving the batch"
        if c.left_to is not None
        else None
    )
    if gone:
        raise ChantierError(f"release: {c.id} {gone}", EXIT_PRECONDITION)


def _budget_text(b: RenderedBatch, c: CrEntry) -> str:
    """Which budget is spent: the release's own amount, else the batch's."""
    over = over_amount(b.record, c)
    if over is not None and not over_budget(b.record):
        r, spent, amount = over
        return f"{r.id}'s amount is spent (${spent:.2f} of ${amount:g})"
    return f"the budget is spent ({spent_text(b.record)} of ${b.record.budget_usd})"


def _answer(
    b: RenderedBatch, c: CrEntry, decided: tuple[str, str], note: str, is_fix: bool
) -> tuple[list[str], int]:
    """The words and the exit code for what `fix_go` or `release_go` decided."""
    result, why = decided
    refused = {
        "budget": (f"no: {_budget_text(b, c)}; only the user raises it", EXIT_BUDGET),
        "fix": (f"no: fix {why} is not merged", EXIT_PRECONDITION),
        "merge": (f"no: {why}", EXIT_PRECONDITION),
        "ask": (
            (f"no grant for: {note}; the user merges it", EXIT_PRECONDITION)
            if is_fix
            else (
                f"no approval for: {note}; the user's word comes as `order approve`{NO_GO_NEEDED}",
                EXIT_PRECONDITION,
            )
        ),
    }
    if result in refused:
        text, code = refused[result]
        return [text], code
    return [f"go: {note} ({why})"], 0


def _stop_processes(repo: Repo, c: CrEntry) -> list[str]:
    """The CR's gate's process group, if it is still that process, and the processes that run in
    its worktree: stopped; what was stopped, as `pg<n>` and paths."""
    killed = []
    v = slot_of(repo, c.id)
    h = v.holder if v else None
    # a pg the lock names counts only while it is still that process (a pid can be reused)
    if (
        v
        and h
        and h.pg is not None
        and procs.alive_since(h.pg, mtime(repo.store, v.slot.lock), False)
        and procs.stop_group(h.pg)
    ):
        killed.append(f"pg{h.pg}")
    if c.worktree and Path(c.worktree).exists():
        killed += [str(p) for p in procs.stop(procs.find(Path(c.worktree)))]
    return killed


def cancel(args: argparse.Namespace) -> list[str]:
    """A dropped CR, on the user's word: its gate and its stray processes stopped, its folder
    moved to the destination its drop order recorded (trash, backlog or the next batch,
    `3-ready`), with its work."""
    if args.epoch is None:
        raise ChantierError(
            "cancel <cr> --epoch <n>: the steering session's command for a CR the "
            "user dropped; a Driver stops its own long gate with "
            f"`gate {args.cr} --stop`",
            EXIT_PRECONDITION,
        )
    repo = Repo.find()
    with (
        changes_lock(repo),
        RenderedBatch(repo, find_cr_batch(repo, args.cr, args.batch), actor="foreman") as b,
    ):
        check_epoch(b, args.epoch)
        c = b.cr(args.cr)
        if c.status == "merged":
            raise ChantierError(f"{args.cr} is merged: nothing to cancel")
        if c.status == ABANDONED:
            raise ChantierError(f"{args.cr} is abandoned: nothing to cancel")
        if c.status == DONE:
            raise ChantierError(f"{args.cr} is done, accepted with no PR: nothing to cancel")
        if c.status != "cancelled" and c.left_to is None:
            raise ChantierError(
                f"cancel {args.cr}: no destination recorded; the Chief of Staff's "
                f'"order drop {args.cr} --note trash|ready|P1..P4" names it',
                EXIT_PRECONDITION,
            )
        if c.status != "cancelled":
            check_stays(b, c)
            check_drop_free(b, c, c.left_to or TRASH)
        killed = _stop_processes(repo, c)
        lost = leave_batch(b, c)  # it ends the CR's lease: its old Driver then reads `claim lost`
        b.touch(c, status="cancelled", agent=None)
        to = c.left_to or TRASH
        b.log("cancel", args.cr, killed=killed, path=c.path, to=to)
        batch_id = b.id
        clause = pr_clause(b, c)
        there = c.environment
    here = "" if to == TRASH else f" to {to}"
    return [
        f"cancelled {args.cr}{here}; stopped {len(killed)}: {' '.join(killed) or 'none'}",
        *lost,
        *([f"{args.cr} ran on {there}: nothing there was removed or stopped"] if there else []),
        *([clause.removeprefix("; ")] if clause else []),
        *end_of_batch(repo, batch_id, f"cancel {args.cr}"),
    ]
