"""The Board's side of `gate` and `push` for a CR whose Driver runs on another machine: the command
runs there (`clients/steps.py`), which asks to begin, then sends the result. Begin checks the
lease and what the machine says of its worktree, and records the phase; the end records the same
events as a command run here."""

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
    long_gate_config,
    record_step,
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
from chantier.core.phases import HOLD_MAX
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo


class GateResult(BaseModel):
    """What a gate run elsewhere gave: its id, the head at its start and at its end, the base read
    at its start (empty: none), each command's name, and each one that ran with its exit code."""

    run: str
    head: str
    end: str
    base: str = ""
    names: list[str]
    ran: list[tuple[str, int]]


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
    handover.refuse(c)
    _holder(c)
    if args.step == "end":
        return _gate_end(args, repo, batch, c)
    return _gate_begin(args, repo, batch, data, c), 0


def _renew(args: argparse.Namespace, repo: Repo, batch: str, c: CrEntry) -> None:
    what = f"gate {c.id}"
    leases.renewed_in_session(repo, batch, c.id, args.lease, what=what, required=False)


def _gate_begin(
    args: argparse.Namespace, repo: Repo, batch: str, data: BatchRecord, c: CrEntry
) -> list[str]:
    names = gate_names(args)
    cmds = gate_commands(args, names, long_gate_config(repo))
    _renew(args, repo, batch, c)
    told = places.told_by_holder(c)
    if told.changed:  # a gate binds to a commit: nothing runs, nothing is logged
        raise ChantierError(
            f"{c.id}: the worktree has uncommitted changes or untracked files: "
            "a gate binds to a commit, commit first",
            EXIT_PRECONDITION,
        )
    record_step(repo, batch, c.id, args.lease, names, hold=HOLD_MAX)
    observation.give(
        "gate",
        {
            "cr": c.id,
            "branch": told.branch,
            "head": told.head,
            "base": base_told(repo, data, c, told),
            "names": names,
            "commands": cmds,
            "worktree": _place(c).worktree,
            "files": _place(c).files,
        },
    )
    return off_chain_now(repo, batch, c.id)


def _gate_end(
    args: argparse.Namespace, repo: Repo, batch: str, c: CrEntry
) -> tuple[list[str], int]:
    got = GateResult.model_validate_json(sys.stdin.read())
    _renew(args, repo, batch, c)
    on = {"base": got.base} if got.base else {}
    # the log is the other machine's: the events name neither it nor a folder
    run = GateRun(repo, c.id, batch, Path(), Path(), got.run, got.head, on, got.names)
    if got.ran:
        log_results(run, got.ran, got.end)
    failed = got.end != got.head or any(rc for _, rc in got.ran)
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
