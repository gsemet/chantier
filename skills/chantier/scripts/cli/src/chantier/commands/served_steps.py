"""The Board's side of `gate` and `push` for a CR whose Driver runs on another machine: the command
runs there (`clients/gate_step.py`, `clients/steps.py`), which asks to begin, then sends the
result. Begin checks the lease and what the machine says of its worktree, and records the phase;
while the gate waits or runs there, `queued` and `running` renew the lease; the end records the
same events as a command run here, once per run."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import BaseModel

from chantier.commands.chain_check import off_chain_now
from chantier.commands.crs import batch_cr
from chantier.commands.gate import (
    GateRun,
    gate_commands,
    gate_names,
    log_results,
    log_stopped,
    long_gate_config,
    record_step,
    was_recorded,
)
from chantier.commands.place import base_told
from chantier.commands.push import checked, claim_push, record_push, uncommitted, wrong_branch
from chantier.core import handover, leases, observation, places
from chantier.core.errors import (
    EXIT_EXTERNAL,
    EXIT_PRECONDITION,
    EXIT_USAGE,
    ChantierError,
)
from chantier.core.no_pr import refuse_study
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch


class GateResult(BaseModel):
    """What a gate run elsewhere gave: its id, the head at its start and at its end, the base read
    at its start (empty: none), each command's name, each one that ran with its exit code, the
    command and name a `--stop` cut (None: not stopped) and the lease it ran under."""

    run: str
    head: str
    end: str
    base: str = ""
    names: list[str]
    ran: list[tuple[str, int]]
    stopped: tuple[str, str] | None = None
    lease: int | None = None


class PushResult(BaseModel):
    head: str
    expected: str = ""


def _holder(c: CrEntry) -> None:
    """A step is the holder's own: any other machine is refused."""
    if observation.environment() is None:
        raise ChantierError("--step is a logged-in machine's own step", EXIT_USAGE)
    places.refuse_other(c)


def _place(c: CrEntry) -> places.Place:
    return c.places.get(c.environment or "") or places.Place()


def gate(args: argparse.Namespace) -> tuple[list[str], int]:
    repo = Repo.find()
    batch, data, c = batch_cr(repo, args.cr, args.batch)
    refuse_study(c)
    _holder(c)
    if args.step == "end":
        return _gate_end(args, repo, batch, c)
    handover.refuse(c)
    if args.step in ("queued", "running"):
        _renew(args, repo, batch, c, args.step)
        return [], 0
    return _gate_begin(args, repo, batch, data, c), 0


def _renew(
    args: argparse.Namespace, repo: Repo, batch: str, c: CrEntry, state: str | None = None
) -> None:
    """Renew the lease; with `state`, keep what the machine's gate says of itself (empty: it has
    ended). Saved with a `lease` event."""
    what = f"gate {c.id}"
    with RenderedBatch(repo, batch, actor="driver") as b:
        if leases.claim(b, c.id, args.lease, what=what, required=False) is not None:
            b.log("lease", c.id, lease=args.lease)
            if state is not None:
                places.mark_gate(b.cr(c.id), state)


def _gate_begin(
    args: argparse.Namespace, repo: Repo, batch: str, data: BatchRecord, c: CrEntry
) -> list[str]:
    names = gate_names(args)
    found = long_gate_config(repo)
    cmds = gate_commands(args, names, found)
    _renew(args, repo, batch, c)
    told = places.told_by_holder(c)
    if told.changed:  # a gate binds to a commit: nothing runs, nothing is logged
        raise ChantierError(
            f"{c.id}: the worktree has uncommitted changes or untracked files: "
            "a gate binds to a commit, commit first",
            EXIT_PRECONDITION,
        )
    record_step(repo, batch, c.id, args.lease, names)
    observation.give(
        "gate",
        {
            "cr": c.id,
            "branch": told.branch,
            "head": told.head,
            "base": base_told(repo, data, c, told),
            "names": names,
            "commands": cmds,
            "parallel": found.parallel,
            "worktree": _place(c).worktree,
            "files": _place(c).files,
        },
    )
    return off_chain_now(repo, batch, c.id)


def _gate_end(
    args: argparse.Namespace, repo: Repo, batch: str, c: CrEntry
) -> tuple[list[str], int]:
    got = GateResult.model_validate_json(sys.stdin.read())
    if was_recorded(repo, batch, c.id, got.run):
        observation.give("recorded", got.run)
        return [f"{c.id}: run {got.run} was recorded before: nothing more"], 0
    if got.stopped is None:
        handover.refuse(c)
    if got.lease is not None and c.lease is not None and got.lease != c.lease.n:
        raise leases.lost(c.id, got.lease, c.lease)  # taken over since the run
    if got.stopped is None:  # a stop records no work: a lapsed lease does not refuse it
        _renew(args, repo, batch, c, "")
    on = {"base": got.base} if got.base else {}
    # the log is the other machine's: the events name neither it nor a folder
    run = GateRun(repo, c.id, batch, Path(), Path(), got.run, got.head, on, got.names, sent=True)
    if got.stopped is not None:
        log_stopped(run, got.ran, got.stopped)
    elif got.ran:
        log_results(run, got.ran, got.end)
    observation.give("recorded", got.run)
    failed = got.stopped is not None or got.end != got.head or any(rc for _, rc in got.ran)
    return off_chain_now(repo, batch, c.id), EXIT_EXTERNAL if failed else 0


def push(args: argparse.Namespace) -> list[str]:
    repo = Repo.find()
    batch, d, c = batch_cr(repo, args.cr, args.batch)
    _holder(c)
    unit = checked(repo, args, d, c)
    if args.step == "end":
        got = PushResult.model_validate_json(sys.stdin.read())
        record_push(repo, batch, args, c, unit, got.head, got.expected)
        return off_chain_now(repo, batch, c.id) if args.unit is None else []
    told = places.told_by_holder(c)
    if told.changed:
        raise uncommitted(c.id)
    if told.branch != c.branch:
        raise wrong_branch(c.id, c.branch, _place(c).worktree, told.branch)
    claim_push(repo, batch, args, c.id, unit)
    observation.give(
        "push",
        {
            "cr": c.id,
            "branch": c.branch,
            "remote": repo.config["remote"],
            "worktree": _place(c).worktree,
        },
    )
    return []
