"""`gate` on a Driver's machine: it runs the long gate in its own worktree, between calls to the
Board (`commands/served_steps.py`), which checks and records. The machine counts its own runs, with
the project's `long_gate.parallel`: the slots, the queue and the results the Board does not have yet
are in `chantier/elsewhere/` of its clone's git folder."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from chantier import procs
from chantier.clients import held
from chantier.clients.profiles import Profile
from chantier.clients.steps import Send, given, shown
from chantier.commands.crs import short_head
from chantier.commands.gate_lock import LongGateLock
from chantier.commands.gate_run import (
    ask_stop,
    log_tail,
    result_lines,
    run_commands,
    run_read,
    run_write,
    verdict_text,
)
from chantier.core import leases
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.git import git
from chantier.core.ids import normalize_cr
from chantier.core.records import RunRecord
from chantier.gate_slots import Folder, running_crs, slot_of
from chantier.store.folder import FolderStore

BEAT_S = 300  # how often a gate that waits or runs renews its CR's lease


def beat_every() -> float:
    return min(BEAT_S, leases.ttl_seconds() / 2)


class _Beat:
    def __init__(self, send: Send):
        self.send, self.state, self.at = send, "", 0.0

    def tell(self, state: str) -> None:
        """Say what the gate does, at once when that changes, then every `beat_every()`: the Board
        renews the lease. A Board that does not answer is no failure of the gate."""
        if state == self.state and time.monotonic() - self.at < beat_every():
            return
        self.state, self.at = state, time.monotonic()
        with contextlib.suppress(ChantierError):
            self.send(["--step", state], None)

    def wait(self, p: subprocess.Popen[bytes]) -> int:
        """Wait for one command, saying it runs. An interrupted gate stops its suite."""
        try:
            while True:
                try:
                    return p.wait(timeout=min(1.0, beat_every()))
                except subprocess.TimeoutExpired:
                    self.tell("running")
        except BaseException:
            procs.stop_group(p.pid)
            raise


def _note(log: Path, text: str) -> None:
    with contextlib.suppress(FileNotFoundError), open(log, "a", encoding="utf-8") as f:
        f.write(text)


def _results(folder: Path, cr: str) -> Path:
    return folder / "results" / cr


def _keep(folder: Path, cr: str, result: dict[str, Any]) -> Path:
    path = _results(folder, cr) / f"{result['run']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")  # atomic: a `--resend` never reads half a result
    tmp.write_text(json.dumps(result), encoding="utf-8")
    os.replace(tmp, path)
    return path


def _deliver(kept: Path, send: Send) -> tuple[int, bool]:
    """Send a kept result; it is removed only once the Board has it. The answer's exit code, and
    whether the Board has it."""
    done = send(["--step", "end"], kept.read_text(encoding="utf-8"))
    code = shown(done)  # a refusal of the result says why
    recorded = "recorded" in (done.get("given") or {})
    if recorded:
        kept.unlink(missing_ok=True)
    return code, recorded


def _resend_line(cr: str, lease: int | None) -> str:
    number = "" if lease is None else f" --lease {lease}"
    return (
        "NOT RECORDED on the Board: the result is kept here; when it answers: "
        f"gate {cr} --resend{number}"
    )


def _send_kept(kept: Path, cr: str, lease: int | None, send: Send) -> int:
    """The first send of a result, kept before it: what to run when it is not recorded."""
    try:
        code, recorded = _deliver(kept, send)
    except ChantierError as e:
        print(f"{e}\n{_resend_line(cr, lease)}", file=sys.stderr)
        return EXIT_EXTERNAL
    if not recorded:
        print(_resend_line(cr, lease), file=sys.stderr)
    return code


def _said(result: dict[str, Any]) -> list[str]:
    if result["stopped"]:
        return [f"STOPPED {result['stopped'][0]} at {short_head(result['head'])}: no pass"]
    ran = [(cmd, rc) for cmd, rc in result["ran"]]
    return result_lines(ran, result["head"], result["end"])


def _resend(cr: str, folder: Path, send: Send) -> int:
    kept = sorted(_results(folder, cr).glob("*.json"))
    if not kept:
        print(f"no result to send for {cr}")
        return 0
    worst = 0
    for path in kept:
        result = json.loads(path.read_text(encoding="utf-8"))
        code, recorded = _deliver(path, send)
        worst = max(worst, code)
        if recorded:
            print("\n".join([f"recorded run {result['run']}:", *_said(result)]))
        else:
            print(f"run {result['run']} not recorded: kept on this machine")
    return worst


def _stop(cr: str, folder: Path, send: Send) -> int:
    """`gate <cr> --stop`: stop this CR's running gate on this machine. Its command records
    `stopped`; when that command is gone, this one does."""
    gates = Folder(folder, FolderStore(folder))
    v = slot_of(gates, cr)
    if v is None or v.holder is None:
        running = running_crs(gates)
        if not running:
            print(f"no long gate running for {cr}: nothing to stop")
            return 0
        print(f"no long gate of {cr} running (running: {', '.join(running)}): not stopped")
        return EXIT_PRECONDITION
    run = run_read(v.slot)
    alive, pg = ask_stop(gates.store, v.slot, v.holder)
    at = f" at {short_head(run.head)}" if run and run.head else ""
    print(f"stopped the long gate of {cr}{at}" + (f" (pg{pg})" if pg is not None else ""))
    if alive or run is None or run.cr != cr:
        return 0
    _note(Path(run.log), f"result: stopped at {run.head}: no pass\n")
    name = run.name or ""
    result = {
        "run": run.run,
        "head": run.head,
        "end": run.head,
        "base": run.base or "",
        "names": [name],
        "ran": [],
        "stopped": [run.command, name],
        "lease": None,
    }
    kept = _keep(folder, cr, result)
    v.slot.run.unlink(missing_ok=True)
    sys.stdout.flush()
    code = _send_kept(kept, cr, None, send)
    return 0 if not kept.exists() else code


def gate(args: argparse.Namespace, profile: Profile, send: Send) -> int:
    cr = normalize_cr(args.cr)
    if args.first:
        raise ChantierError(
            f"gate {cr} --first orders the main machine's queue: run it there", EXIT_USAGE
        )
    folder = held.state_folder(Path(profile.clone)) / "elsewhere"
    if args.resend:
        if args.stop or args.name:
            raise ChantierError(f"gate {cr} --resend takes no name and no --stop", EXIT_USAGE)
        return _resend(cr, folder, send)
    if args.stop:
        if args.name:
            raise ChantierError(f"gate {cr} --stop takes no name", EXIT_USAGE)
        return _stop(cr, folder, send)
    begun = send(["--step", "begin"], None)
    if shown(begun):
        return int(begun["code"])
    return _run(args, given(begun, "gate"), folder, send)


def _locked_run(
    step: dict[str, Any], folder: Path, log: Path, run_id: str, send: Send
) -> tuple[list[tuple[str, int]], tuple[str, str]]:
    """Wait for a slot of this machine, then run the commands in it."""
    beat = _Beat(send)
    gates = Folder(folder, FolderStore(folder))

    def queued() -> None:
        beat.tell("queued")

    with LongGateLock(gates, step["cr"], log, step["parallel"], waiting=queued) as lock:
        lock.slot.stop.unlink(missing_ok=True)  # a stale ask is not this gate's
        beat.tell("running")
        on = {"base": step["base"]} if step["base"] else {}
        run = RunRecord(
            cr=step["cr"], run=run_id, head=step["head"], log=str(log), command="", **on
        )
        run_write(lock.slot, run)
        wt = Path(step["worktree"])
        found = run_commands(step["commands"], step["names"], wt, lock, run, wait=beat.wait)
        lock.slot.run.unlink(missing_ok=True)
        lock.slot.stop.unlink(missing_ok=True)
    return found


def _stamps() -> tuple[str, str]:
    """This run's time to the second, for its log, and its id. The Board records an id once and
    `--resend` sends by id order: the id holds the time to the nanosecond, all its digits."""
    second, part = divmod(time.time_ns(), 10**9)
    stamped = time.strftime("%Y%m%d-%H%M%S", time.localtime(second))
    return stamped, f"{stamped}.{part:09d}-{os.getpid()}"


def _run(args: argparse.Namespace, step: dict[str, Any], folder: Path, send: Send) -> int:
    cr, start = step["cr"], step["head"]
    stamped, run_id = _stamps()
    log = Path(step["files"]) / "work" / "gates" / f"{stamped}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    _note(log, f"gate {cr} branch {step['branch']} head {start}\n")
    ran, stopped = _locked_run(step, folder, log, run_id, send)
    end = git("rev-parse", "HEAD", cwd=Path(step["worktree"]))
    result = {
        "run": run_id,
        "head": start,
        "end": end,
        "base": step["base"],
        "names": step["names"],
        "ran": ran,
        "stopped": list(stopped) if stopped[0] else None,
        "lease": args.lease,
    }
    verdict = f"stopped at {start}: no pass" if stopped[0] else verdict_text(ran, start, end)
    _note(log, f"result: {verdict}\n")  # the log's last line
    kept = _keep(folder, cr, result)  # before the first send: nothing can lose it
    print("\n".join(_said(result)))
    sys.stdout.flush()
    code = _send_kept(kept, cr, args.lease, send)
    failed = bool(stopped[0]) or end != start or any(rc for _, rc in ran)
    tail = log_tail(log)[1:] if failed else []
    print("\n".join([f"log {log.as_posix()}", *tail]))
    return code
