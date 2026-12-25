"""`chantier gate`: the long gate, as many at once as the project allows."""

from __future__ import annotations

import argparse
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chantier.commands.carry import base_keys, head_base
from chantier.commands.chain_check import off_chain_now
from chantier.commands.crs import batch_cr, cr_worktree, dirty_files, short_head, work
from chantier.commands.driver_notes import record_own_phase
from chantier.commands.gate_lock import LongGateLock
from chantier.commands.gate_run import (
    Ran,
    log_tail,
    result_lines,
    run_commands,
    run_write,
    stop_gate,
    verdict_text,
)
from chantier.core import handover, leases, places
from chantier.core.batch import check_epoch
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.git import git
from chantier.core.no_pr import refuse_study
from chantier.core.records import BatchRecord, CrEntry, RunRecord, read_events
from chantier.core.repo import Repo
from chantier.gate_queue import move_first
from chantier.gate_slots import running_crs, slot_of
from chantier.lifecycle.session import RenderedBatch
from chantier.playbook.lines import long_gate_lines
from chantier.playbook.long_gate import LongGate, load_long_gate


def _gate_stop(args: argparse.Namespace, repo: Repo, batch: str, wt: Path) -> tuple[list[str], int]:
    """`gate <cr> --stop`: stop this CR's running long gate (its suite, its slot's lock) and
    record the run `stopped`: no pass, no failure. Nothing else of the CR changes, and no other
    slot is touched."""
    v = slot_of(repo, args.cr)
    if v is None or v.holder is None:
        running = running_crs(repo)
        if not running:
            return [f"no long gate running for {args.cr}: nothing to stop"], 0
        return [
            f"no long gate of {args.cr} running (running: {', '.join(running)}): not stopped"
        ], EXIT_PRECONDITION
    with RenderedBatch(repo, batch, actor="driver") as b:
        s = stop_gate(v.slot, v.holder, b, git("rev-parse", "HEAD", cwd=wt))
    where = f" (pg{s.pg})" if s.pg is not None else ""
    return [f"stopped the long gate of {args.cr} at {short_head(s.head)}{where}"], 0


def _gate_first(args: argparse.Namespace, repo: Repo, batch: str) -> tuple[list[str], int]:
    """`gate <cr> --first --epoch <n>`: the steering session puts the CR's waiting long gate at
    the head of the queue. It orders the queue only: a running gate is not touched."""
    if args.stop or args.name:
        raise ChantierError(f"gate {args.cr} --first takes no name and no --stop", EXIT_USAGE)
    if args.epoch is None:
        raise ChantierError(
            f"gate {args.cr} --first --epoch <n>: the steering session's command to put a "
            "critical-path CR's long gate first; a Driver never moves its own gate",
            EXIT_PRECONDITION,
        )
    with RenderedBatch(repo, batch, actor="foreman") as b:
        check_epoch(b, args.epoch)
        ahead = move_first(repo, args.cr)
        if ahead is None:
            return [f"no long gate of {args.cr} waiting: nothing to move"], 0
        b.log("gate-first", args.cr)
    where = f"ahead of: {', '.join(ahead)}" if ahead else "it was first"
    return [f"moved the long gate of {args.cr} to the head of the queue ({where})"], 0


def long_gate_config(repo: Repo) -> LongGate:
    """The long gate's configuration from the layers (`chantier.yaml`), read at each run: an
    invalid key stops the run with its line."""
    found = load_long_gate(repo)
    if found.problems:
        raise ChantierError(found.problems[0], EXIT_PRECONDITION)
    return found


@dataclass
class GateRun:
    """One run of the long gate: where it runs, what it binds to, where it logs."""

    repo: Repo
    cr: str
    batch: str
    wt: Path
    log: Path
    run: str
    start: str  # the full SHA, before the first command
    base: dict[str, str]  # the `base` key every event of the run records, or none
    names: list[str] = field(default_factory=list)  # each command's name, in order
    sent: bool = False  # a result sent by a machine elsewhere, which may send it again

    def note(self, text: str) -> None:
        # a `cancel` moves the CR's folder, log and all, while the gate runs: nothing to write to
        try:
            with open(self.log, "a", encoding="utf-8") as f:
                f.write(text)
        except FileNotFoundError:
            pass

    def record(self, **fields: Any) -> RunRecord:
        return RunRecord(
            cr=self.cr, run=self.run, head=self.start, log=str(self.log), **self.base, **fields
        )


def was_recorded(repo: Repo, batch: str, cr: str, run: str) -> bool:
    """Whether the run's events are in: a result kept elsewhere is recorded once, whatever the
    number of sends."""
    events = read_events(repo.store, repo.batch_dir(batch))
    return any(e.kind == "gate" and e.cr == cr and e.run == run for e in events)


def log_stopped(g: GateRun, ran: list[tuple[str, int]], stopped: tuple[str, str]) -> None:
    """What ran before a `--stop`, then the run `stopped`."""
    with RenderedBatch(g.repo, g.batch, actor="driver") as b:
        if g.sent and was_recorded(g.repo, g.batch, g.cr, g.run):
            return
        for (cmd, rc), name in zip(ran, g.names, strict=False):
            b.log(
                "gate",
                g.cr,
                result=("fail" if rc else "pass"),
                head=g.start,
                command=cmd,
                name=name,
                run=g.run,
                **g.base,
            )
        b.log(
            "gate",
            g.cr,
            result="stopped",
            head=g.start,
            command=stopped[0],
            name=stopped[1],
            run=g.run,
            **g.base,
        )
        # elsewhere, `status` and `lease` read the mark: cleared with no claim, a stop needs none
        places.mark_gate(b.cr(g.cr), "")


def _run_commands(g: GateRun, cmds: list[str], lock: LongGateLock) -> tuple[Ran, tuple[str, str]]:
    return run_commands(cmds, g.names, g.wt, lock, g.record(command=""))


def _finish_stopped(
    g: GateRun, ran: list[tuple[str, int]], stopped: tuple[str, str]
) -> tuple[list[str], int]:
    g.note(f"result: stopped at {g.start}: no pass\n")
    log_stopped(g, ran, stopped)
    return [
        f"STOPPED {stopped[0]} at {short_head(g.start)}: no pass",
        f"log {g.log}",
    ], EXIT_EXTERNAL


def log_results(g: GateRun, ran: list[tuple[str, int]], end: str) -> None:
    moved = end != g.start
    with RenderedBatch(g.repo, g.batch, actor="driver") as b:
        # a run here records once: nothing more is read between its slot's end and its record
        if g.sent and was_recorded(g.repo, g.batch, g.cr, g.run):
            return
        for (cmd, rc), name in zip(ran, g.names, strict=False):
            result = "fail" if rc else "moved" if moved else "pass"
            b.log(
                "gate",
                g.cr,
                result=result,
                head=g.start,
                command=cmd,
                name=name,
                run=g.run,
                **g.base,
            )
        if moved:
            b.log(
                "gate",
                g.cr,
                result="moved",
                head=end,
                command=ran[-1][0],
                name=g.names[len(ran) - 1],
                run=g.run,
                **g.base,
            )


def _finish(g: GateRun, ran: list[tuple[str, int]]) -> tuple[list[str], int]:
    end = git("rev-parse", "HEAD", cwd=g.wt)
    g.note(f"result: {verdict_text(ran, g.start, end)}\n")  # the log's last line
    log_results(g, ran, end)
    lines = result_lines(ran, g.start, end)
    lines += off_chain_now(g.repo, g.batch, g.cr)  # the stack may have moved during the run
    if ran[-1][1] or end != g.start:
        return [*lines, *log_tail(g.log)], EXIT_EXTERNAL
    return [*lines, f"log {g.log}"], 0


NAMED_FORM = (
    "gate <cr> <name> [<name>...]: the long gate's names from chantier.yaml "
    "(long_gate.commands), one per argument"
)


def gate_names(args: argparse.Namespace) -> list[str]:
    names = [x.strip() for x in args.name]
    if args.stop and names:
        raise ChantierError(f"gate {args.cr} --stop takes no name", EXIT_USAGE)
    if not args.stop and (not names or not all(names)):
        raise ChantierError(NAMED_FORM, EXIT_USAGE)
    return names


def _no_entry(cr: str, found: LongGate) -> ChantierError:
    lines = [
        f"gate {cr}: chantier.yaml names no long gate; add to the code repository's root "
        "chantier.yaml:",
        "long_gate:",
        "  commands:",
        "    <name>: <the long gate's command>",
        "(the Chief of Staff offers it to the user)",
    ]
    return ChantierError(
        "\n".join([*lines, *long_gate_lines({}, found.ignored)[1:]]), EXIT_PRECONDITION
    )


def gate_commands(args: argparse.Namespace, names: list[str], found: LongGate) -> list[str]:
    """The commands the names stand for, in order; a word that is no name is a usage refusal."""
    if not found.commands:
        raise _no_entry(args.cr, found)
    for word in names:
        if word not in found.commands:
            raise ChantierError(
                f'gate {args.cr}: "{word}" is not a long gate named in chantier.yaml '
                f"(long_gate.commands); named: {', '.join(found.commands)}",
                EXIT_USAGE,
            )
    return [found.commands[n] for n in names]


def record_step(  # noqa: PLR0913 - the CR, the caller's lease and what it starts
    repo: Repo,
    batch: str,
    cr: str,
    number: int | None,
    names: list[str],
    *,
    hold: int | None = None,
) -> None:
    """The CR's phase `gate <names>`, when the caller's lease is the CR's own; `hold`: the lease
    held for that many minutes."""
    if number is None:
        return
    with RenderedBatch(repo, batch, actor="driver") as b:
        claimed = leases.claim(b, cr, number, what=f"gate {cr}", required=False)
        held = None if claimed is None else hold
        record_own_phase(b, cr, claimed, "gate", " ".join(names), hold=held)


def _refuse_away(args: argparse.Namespace, data: BatchRecord, c: CrEntry) -> None:
    """A CR held elsewhere has its gate there: none runs or stops here."""
    if args.resend:
        raise ChantierError(
            f"gate {c.id} --resend: a result is kept on a Driver's machine elsewhere: run it there",
            EXIT_USAGE,
        )
    if not places.away(c):
        return
    places.refuse_machine(data, c.id, args.lease)
    if args.stop:
        raise ChantierError(
            f"gate {c.id} --stop: its gate is on {c.environment}, not stopped from here: "
            f"its Driver there runs gate {c.id} --stop",
            EXIT_PRECONDITION,
        )
    if args.first:
        raise ChantierError(
            f"gate {c.id} --first: its gate is on {c.environment}, whose queue is in arrival "
            "order: nothing moved",
            EXIT_PRECONDITION,
        )
    raise ChantierError(f"gate {c.id}: held on {c.environment}: run it there", EXIT_PRECONDITION)


def gate(args: argparse.Namespace) -> tuple[list[str], int]:
    """The long gate: the command the project's rules name, run in the CR's worktree, as many at
    once as `chantier.yaml` allows (the others wait), logged in the work folder, recorded with its
    head. `--first` (the steering session's) moves a waiting gate to the head of the queue.
    `--stop` stops this CR's running gate (its suite and the lock): recorded `stopped`, no pass,
    no failure; the stopped gate exits 4; nothing else of the CR changes. A head off the chain of
    a stack batch is told (`off chain:`) when the first command starts, in the log too, and again
    at the end on the record then; the run, its exit code and its events do not change."""
    repo = Repo.find()
    batch, data, c = batch_cr(repo, args.cr, args.batch)
    refuse_study(c)
    if not args.stop:  # stopping the gate records no work
        handover.refuse(c)
    _refuse_away(args, data, c)
    if args.first:
        return _gate_first(args, repo, batch)
    wt = cr_worktree(c)
    names = gate_names(args)
    if args.stop:
        return _gate_stop(args, repo, batch, wt)
    found = long_gate_config(repo)  # a bad key, then no entry, then a word that is no name: refused
    cmds = gate_commands(args, names, found)
    leases.renewed_in_session(repo, batch, c.id, args.lease, what=f"gate {c.id}", required=False)
    if dirty_files(wt):  # a gate binds to a commit: nothing runs, nothing is logged
        raise ChantierError(
            f"{c.id}: the worktree has uncommitted changes or untracked files: "
            "a gate binds to a commit, commit first",
            EXIT_PRECONDITION,
        )
    start = git("rev-parse", "HEAD", cwd=wt)  # the full SHA, before the first command
    logdir = work(repo, c) / "gates"
    logdir.mkdir(parents=True, exist_ok=True)
    stamped = time.strftime("%Y%m%d-%H%M%S")
    log = logdir / f"{stamped}.log"
    # the events of this invocation share the run id
    on = base_keys(head_base(repo, data, c, wt, start))  # read once, at the gate's start
    g = GateRun(repo, args.cr, batch, wt, log, f"{stamped}-{os.getpid()}", start, on, names)
    g.note(f"gate {c.id} branch {c.branch} head {start}\n")  # before any waiting note
    record_step(repo, batch, c.id, args.lease, names)  # no refusal is left: it starts or queues
    with LongGateLock(repo, args.cr, log, found.parallel) as lock:
        lock.slot.stop.unlink(missing_ok=True)  # a stale ask is not this gate's
        for line in off_chain_now(repo, batch, c.id):  # said at once; the gate runs as asked
            g.note(f"{line}\n")
            print(line, flush=True)
        run_write(lock.slot, g.record(command=""))
        ran, stopped = _run_commands(g, cmds, lock)
        lock.slot.run.unlink(missing_ok=True)
        lock.slot.stop.unlink(missing_ok=True)
    return _finish_stopped(g, ran, stopped) if stopped[0] else _finish(g, ran)
