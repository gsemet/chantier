"""The Driver's commands: `take`, `round`, `handback` and `note`."""

from __future__ import annotations

import argparse
from pathlib import Path

from chantier.commands import carried, place
from chantier.commands import no_pr as no_pr_commands
from chantier.commands.body_check import log_drift
from chantier.commands.brief_once import body_drift
from chantier.commands.carry import handback_words
from chantier.commands.chain_check import off_chain_lines
from chantier.commands.context_size import context_line as context_line  # noqa: PLC0414 - `stack`'s
from chantier.commands.context_size import driver_context_line, record_limits
from chantier.commands.crs import (
    cr_events,
    work,
)
from chantier.commands.driver_checks import (
    GateBasis,
    handback_args,
    handback_blocked,
    handback_refusals,
    live_cr,
    wait_specs,
)
from chantier.commands.endpause import end_of_batch
from chantier.commands.facts import cr_facts
from chantier.commands.handback_text import local_run_reminder
from chantier.commands.holder import holder_of
from chantier.commands.park import unpark
from chantier.commands.permissions import project_remote
from chantier.commands.take_checks import check_take_all, require_take_epoch
from chantier.commands.take_environment import check_slot, choose, later, refuse_elsewhere
from chantier.commands.take_environment import plan as plan_move
from chantier.commands.take_stack import reopen, take_stack
from chantier.commands.waits import add_to_cr
from chantier.core import handover, leases, surface_slots, surface_words
from chantier.core.batch import Batch, check_epoch, find_cr_batch, resolve_batch
from chantier.core.clock import now, stamp
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.no_pr import (
    recorded_study,
    refuse_recorded_study,
    refuse_study,
)
from chantier.core.records import LIVE, BatchRecord, CrEntry, Lease
from chantier.core.repo import Repo
from chantier.core.rounds import max_rounds
from chantier.core.waits import hhmm
from chantier.driver_prompt import DriverBlock, driver_row, start_lines
from chantier.forge import journal
from chantier.forge.autostart import not_running_line
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock, cr_directory, done_cr, start_cr
from chantier.plugin_files import archive_path, cli_command
from chantier.rails import (
    held,
    is_held,
    is_parked,
)
from chantier.rails_round import check_round, check_stray_round
from chantier.stack_words import PR_IN_DRAFT, READY_TO_MERGE, draft_clause, ready_word
from chantier.stacks import start_on_for
from chantier.status.views import shown_title


def _cr_driver_block(repo: Repo, batch: str, c: CrEntry, facts: list[str]) -> DriverBlock:
    """The CR Driver's block: the facts after the `cli:` line, and `writes:` the CR folder then,
    when `take` prints an archive path, the archive in the CR's worktree, both absolute."""
    held = holder_of(repo, c)
    writes = held.files if held else cr_directory(repo, c).as_posix()
    if archive := archive_path(repo, c):
        writes += f"; {Path(held.worktree if held else c.worktree, archive).as_posix()}/"
    title = shown_title(repo.store, c.title, cr_directory(repo, c))
    root = held.clone if held else repo.root.as_posix()
    fill = {"<cr>": c.id, "<title>": title, "<batch>": batch, "<root>": root}
    return DriverBlock(
        fill, facts[1].removeprefix("cli: "), facts[2:], writes, remote=project_remote(repo)
    )


def _start_work(repo: Repo, b: Batch, c: CrEntry) -> None:
    """Before the Driver's facts: `1-pending` to `2-actives`, the archive name, the work folder."""
    start_cr(b, c)
    if repo.external:
        c.archive_stamp = c.archive_stamp or stamp()
    repo.store.make_folder(repo.rel(work(repo, c)), True)


def _record_take(
    repo: Repo, b: Batch, c: CrEntry, said: tuple[str, str | None], lease: Lease
) -> tuple[str, frozenset[str]]:
    """What `take` records on the CR: the way back of a parked one, the note, the start base, the
    status and the log line. `said`: the `--note`, and the `--why` of a take elsewhere. Returns the
    first line's tail and the merged CRs the journal shows."""
    d, (note, why) = b.record, said
    restart = c.status == "working"  # a new Driver on a CR already working
    was_parked = is_parked(c)
    back = unpark(b, c) if was_parked else ""  # on top, its dependents above it
    if c.status in {"ready", "blocked", "working"}:
        c.append("notes", f"back to a Driver: {note}")
    landed = journal.seen_merged(journal.read(repo.store, repo.changes)[0], d)
    if c.status == "queued" and (start_on := start_on_for(d, c, landed)):
        c.start_on = start_on  # the start base is fixed at the first take
    b.touch(c, status="working", blocked_reason=None)
    c.unset("no_pr")  # taken back: it is no longer findings ready
    c.unset("environment_wait")  # a take ends a wait for a machine
    record_limits(repo, c)  # the context limits apply from this take
    c.clear_phase()
    b.log(
        "take",
        c.id,
        note=note,
        lease=lease.n,
        **({"why": why} if why else {}),
        **({"restart": True} if restart else {}),
        **({"parked": True} if was_parked else {}),
    )
    return back, landed


def _batch_of(repo: Repo, cr: str, batch: str | None) -> str:
    """The batch of a `take`: the command's for the stack, else the one that holds the CR."""
    return resolve_batch(repo, batch) if cr == "stack" else find_cr_batch(repo, cr, batch)


def take(args: argparse.Namespace) -> list[str]:
    """The Foreman gives a CR to a Driver (or the stack to its driver): the rails refuse what the
    batch does not allow (a slot, the budget, a CR that has nothing to do), the state records
    it, and the CR's facts are printed for the prompt. The Foreman chooses the agent."""
    require_take_epoch(args.cr, args.epoch)
    repo = Repo.find()
    if args.later:
        return later(repo, args)
    batch = _batch_of(repo, args.cr, args.batch)
    from chantier.commands.batch_status import refresh_for_check  # noqa: PLC0415 - slow import

    fresh = refresh_for_check(repo, batch, "foreman")  # the budget is checked on the real spend
    with (
        changes_lock(repo),
        surface_slots.locked(repo, args.cr != "stack"),
        RenderedBatch(repo, batch, actor="foreman") as b,
    ):
        check_epoch(b, args.epoch)
        d = b.record
        if args.cr == "stack":
            refuse_elsewhere(args.environment)
            return take_stack(repo, b, batch, args, fresh)
        c = b.cr(args.cr)
        choice = choose(repo, c, args.environment, args.why)
        move = plan_move(repo, c, choice.name)
        new_slot = c.status != "working"
        old = check_take_all(repo, d, c, note=args.note, reclaim=bool(args.reclaim))
        check_slot(repo, d, c, choice)
        row = driver_row(d.host, "take <cr>", c.kind)  # before any state changes
        reopened = reopen(b)
        leases.reclaim(b, c.id, old)
        lease = leases.start(d, c.id)
        back, landed = _record_take(repo, b, c, (args.note, choice.why), lease)
        _start_work(repo, b, c)
        moved = move.apply(repo, b, c)
        facts = cr_facts(repo, batch, d, c, landed)
        line = (lease.n, leases.driver_line(c.id, lease))
        start = start_lines(row.role, c.id, line, cli_command(repo), batch)
        on_surface = surface_words.take_words(repo, d, new_slot)
    return [
        f"took {c.id} ({len(held(d))} of {d.slots} slots held{on_surface}), lease {lease.n} until "
        f"{leases.hms(lease.expires)}{back}",
        *([f"started {c.id} -> {choice.name}: {choice.why}"] if choice.why else []),
        *reopened,
        *moved,
        *facts,
        *start,
        *fresh,
        *(not_running_line(repo) if reopened else []),
    ]


ESCALATE_LINE = "escalate: this round's Coder starts on the escalation: line of its brief"


def round_(args: argparse.Namespace) -> list[str]:
    """A Driver counts a round before it starts the round's Coder; once the budget is spent, or
    past the CR's limit (`records.round_limit`), it is refused (exit 5), the budget first (its
    own message), the round count unchanged and nothing logged. A round on which nothing happened
    since the last one is refused too (exit 2). A round above `max_rounds` says that its Coder
    starts on the escalation model. Prints the Driver's context size. The round event keeps the
    worktree's head and a fingerprint of its content."""
    repo = Repo.find()
    batch = find_cr_batch(repo, args.cr, args.batch)
    from chantier.commands.batch_status import refresh_for_check  # noqa: PLC0415 - slow import

    fresh = refresh_for_check(repo, batch, "driver")  # the budget is checked on the real spend
    with changes_lock(repo), RenderedBatch(repo, batch, actor="driver") as b:
        c = b.cr(args.cr)
        refuse_recorded_study(c)
        handover.refuse(c)
        if c.status not in LIVE:
            raise ChantierError(f"{args.cr} is {c.status}: no Driver to run a round")
        leases.claim(b, c.id, args.lease, what=f"round {c.id}", required=True)
        limit = check_round(b.record, c)  # the budget first, then the limit
        seen = place.round_print(c)
        check_stray_round(cr_events(repo, batch, c.id), c, seen)  # then a stray round
        repo.check_publish([work(repo, c)])
        b.touch(c, round=c.round + 1, phase="coder", phase_at=now())
        c.unset("phase_detail")
        b.log("round", c.id, round=c.round, note=args.note, **seen)
        repo.store.make_folder(repo.rel(work(repo, c)), True)
        facts = cr_facts(repo, batch, b.record, c)
        context = driver_context_line(repo, b.record, c.agent, c)
    off = off_chain_lines(repo, b.record, c)  # a CR placed in the stack while it works hears it
    above = [ESCALATE_LINE] if c.round > max_rounds(b.record) else []
    return [f"round {c.round} of {limit} for {c.id}", *above, *facts, *off, context, *fresh]


def handback(args: argparse.Namespace) -> list[str]:
    """A Driver's end, in the state first: `ready <link>` or `blocked <reason>`. Prints the line
    to send the Foreman, and what the state did with it; a release that ends the batch's last CR
    cleans and pauses the batch, once the locks are released."""
    repo = Repo.find()
    note = " ".join(args.note).strip()
    no_gate = handback_args(args, note)
    wait_specs(args)  # a refusal before anything is written
    if args.result == "ready":  # a Driver elsewhere: its files, and the head on the remote
        carried.prepare(repo, args, f"handback {args.cr}", pushed=not getattr(args, "no_pr", False))
    ended: list[str] = []
    lines = _handback_locked(repo, args, (note, no_gate), ended)
    return [*lines, *(end_of_batch(repo, ended[0], f"handback {args.cr}") if ended else [])]


def _check_not_held(c: CrEntry) -> None:
    """A held or parked CR does not hand back: a blocked CR hands back with no lease check, so
    not out of its hold."""
    if recorded_study(c) and (is_held(c) or is_parked(c)):
        refuse_recorded_study(c)  # its way out, not an `order unhold` or a `take`
    if is_held(c):
        raise ChantierError(
            f"handback: {c.id} is held (order {c.held}): only the user's "
            f"`order unhold {c.id}` releases it",
            EXIT_PRECONDITION,
        )
    if is_parked(c):
        raise ChantierError(
            f"handback: {c.id} is parked (since {hhmm(c.parked or '')}): take it back first "
            f'(`take {c.id} --note "wait cleared: <what>" --epoch <n>`)',
            EXIT_PRECONDITION,
        )


def _handback_locked(
    repo: Repo, args: argparse.Namespace, said_args: tuple[str, str | None], ended: list[str]
) -> list[str]:
    note, no_gate = said_args
    with (
        changes_lock(repo),
        RenderedBatch(repo, find_cr_batch(repo, args.cr, args.batch), actor="driver") as b,
    ):
        handover.refuse(b.cr(args.cr))
        c = live_cr(b, args.cr, args.result)
        _check_not_held(c)
        if args.result == "ready" and not getattr(args, "no_pr", False):
            refuse_study(c)
        was_blocked = c.status == "blocked"  # a ready hand-back from the Driver that blocked
        if not was_blocked:  # a blocked hand-back ended the lease already
            leases.claim(b, c.id, args.lease, what=f"handback {c.id}", required=True)
        leases.end(c.lease)  # a hand-back, ready or blocked, ends it; a refusal below saves nothing
        c.unset("no_pr")  # a new hand-back says again whether the CR opens a PR
        reason = c.blocked_reason or ""
        line = f"[driver {args.cr}→foreman] hand-back {args.result} {note}"
        if args.result == "blocked":
            specs = wait_specs(args)
            applied = add_to_cr(repo, b.record, c, specs, note) if specs else ([], [])
            return handback_blocked(b, c, note, line, applied)
        # with no PR, before a release's own branch: such a release ends having published nothing
        if getattr(args, "no_pr", False):
            lines = no_pr_commands.hand_back(repo, b, c, note, reason if was_blocked else "")
            ignored = "--no-gate ignored: a hand-back with no PR delivers nothing to gate"
            return [*lines, *([ignored] if no_gate is not None else [])]
        # a release with an unmerged PR recorded: the release PR is prepared and waits for
        # its merge (the checks of a CR, no verdict); with none, it is released
        prepared = c.kind == "release" and bool(c.pr)
        if c.kind == "release" and not prepared:  # released: nothing is left to merge
            c.released = note.split()[0]
            b.log("handback", args.cr, result=args.result, note=note)
            kept = done_cr(b, c)  # a link the OS kept: one line each, the release stands
            b.touch(c, status="merged")
            ended.append(b.id)  # `end_of_batch` pauses it, or says what keeps it open
            return [line, f"{args.cr} released, in 3-done", *kept]
        if not c.pr:
            raise ChantierError(f"{args.cr}: ready means a PR recorded (`chantier ship`)")
        said = (note, no_gate, prepared)
        basis = handback_refusals(repo, b, c, said)
        return _record_ready(repo, b, c, said, (basis, reason if was_blocked else ""))


def _record_ready(
    repo: Repo,
    b: RenderedBatch,
    c: CrEntry,
    said: tuple[str, str | None, bool],
    basis_reason: tuple[GateBasis, str],
) -> list[str]:
    """The ready hand-back in the record; `reason` is the block it ends, when the CR was blocked,
    and `basis` the long gate's basis: a carried head, or a waiver."""
    note, no_gate, prepared = said
    basis, reason = basis_reason
    carried = basis.carried
    keys = {"no_gate": no_gate} if no_gate is not None else {}
    handed = b.log(
        "handback",
        c.id,
        result="ready",
        note=note,
        **keys,
        **basis.event_keys(),
        **({"from_blocked": reason} if reason else {}),
    )
    if reason:
        c.append("notes", f"ready after blocked: {reason}")
    b.touch(c, status="ready", **({"blocked_reason": None} if reason else {}))
    c.clear_phase()
    gate = f", no long gate: {no_gate}" if no_gate is not None else ""
    if basis.waiver:
        gate = f", {basis.words()}"
    passed = (carried, basis.verdict_carried)
    gate = handback_words(repo, b.record, c, gate, passed, basis.across)
    lines = _ready_lines(repo, b.record, c, prepared, f"{gate} {note}")
    if reason:
        lines[-1] += f"; it was blocked: {reason}"
    if drift := body_drift(repo, c):
        log_drift(b, c.id, c.head, drift)
        lines.append(f"note: {drift}")
    return [*lines, *local_run_reminder(repo, b, c, handed)]


def _ready_lines(repo: Repo, d: BatchRecord, c: CrEntry, prepared: bool, tail: str) -> list[str]:
    """The line to send the Foreman and the CR's state, in the word the record derives: ready to
    merge, or PR in draft with what its PR waits on."""
    word = ready_word(d, c, repo) or PR_IN_DRAFT
    line = f"[driver {c.id}→foreman] hand-back {word}{tail}"
    if word == READY_TO_MERGE:
        wait = f": the release PR {c.pr} waits for its merge" if prepared else ""
        return [line, f"{c.id} {word}{wait}"]
    return [line, f"{c.id} {word}: {draft_clause(d, c, repo, prepared)}"]
