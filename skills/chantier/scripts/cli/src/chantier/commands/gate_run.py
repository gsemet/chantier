"""The long gate's commands and words, its run file and its stop: shared by `gate`, `gate --stop`,
`order merged` and a Driver's machine elsewhere (`clients/gate_step.py`)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from chantier import procs
from chantier.commands.crs import short_head
from chantier.commands.gate_lock import LongGateLock
from chantier.core.batch import Batch
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import RunRecord
from chantier.gate_slots import Holder, Slot, mtime
from chantier.store import PlanStore


def spawn(cmd: str, name: str, log: Path, wt: Path) -> subprocess.Popen[bytes]:
    """Start one command in its own process group, its output in the log. The log is closed
    while the gate runs: a `cancel` must be able to move the CR's folder on Windows."""
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"$ {cmd}  [{name}]\n")
        f.flush()
        group: dict[str, Any]
        if sys.platform == "win32":
            group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        else:
            group = {"start_new_session": True}
        return subprocess.Popen(
            cmd, shell=True, cwd=wt, stdout=f, stderr=subprocess.STDOUT, **group
        )


def verdict_text(ran: list[tuple[str, int]], start: str, end: str) -> str:
    """The log's last line, after `result: `."""
    failed = ran[-1][1]
    moved = end != start
    if failed:
        result = f"FAIL {ran[-1][0]} (exit {failed}) at {short_head(start)}"
    elif moved:
        result = f"head moved during the run, from {start} to {end}: no pass at either head"
    else:
        result = f"pass at {start}"
    if moved and failed:
        result += f"; head moved from {start} to {end}"
    return result


def result_lines(ran: list[tuple[str, int]], start: str, end: str) -> list[str]:
    """A line per command that ran, then the head's move when one moved it."""
    moved = end != start
    lines = [
        f"{'pass' if rc == 0 and not moved else 'FAIL'} {cmd}"
        f"{'' if rc == 0 else f' (exit {rc})'} at {short_head(start)}"
        for cmd, rc in ran
    ]
    if moved:
        lines.append(
            f"head moved during the gate, from {short_head(start)} to {short_head(end)}: "
            "no pass at either head"
        )
    return lines


def log_tail(log: Path) -> list[str]:
    """The log's path and its last lines. Gates write in the console's code page: never fail on
    their bytes."""
    try:
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-8:]
    except FileNotFoundError:
        tail = []
    return [f"log {log}", *tail]


# A slot's run file (`.long-gate.run` for slot 1, `.long-gate.<k>.run` after; planning folder,
# ignored like the lock) tells a `gate <cr> --stop` what the running gate is (run id, head,
# command, log, suite group) and tells the running gate it was stopped. The ask is a separate
# marker, `.long-gate.stop`, that the stopper creates and the gate never rewrites (the gate
# removes it when it starts and ends), so no write of the run file can lose it: the gate checks
# it before and right after each start, and after each wait, and then records `stopped`, never
# `fail`.
def stop_asked(s: Slot) -> bool:
    return s.stop.exists()


def run_read(s: Slot) -> RunRecord | None:
    for _ in range(5):  # the other side may be writing it
        try:
            return RunRecord.model_validate_json(s.run.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            time.sleep(0.05)
    return None


REPLACE_TRIES = 5


def run_write(s: Slot, record: RunRecord) -> None:
    tmp = s.run.with_name(f"{s.run.name}.tmp")
    tmp.write_text(json.dumps(record.to_data()), encoding="utf-8")
    for i in range(REPLACE_TRIES):  # atomic: the stopper never reads half a file
        try:
            os.replace(tmp, s.run)
            return
        except PermissionError:  # Windows: a reader holds the file
            if i == REPLACE_TRIES - 1:
                raise
            time.sleep(0.05)


Ran = list[tuple[str, int]]


def run_commands(  # noqa: PLR0913, PLR0917 - the commands, their names, their place
    cmds: list[str],
    names: list[str],
    wt: Path,
    lock: LongGateLock,
    run: RunRecord,
    wait: Callable[[subprocess.Popen[bytes]], int] | None = None,
) -> tuple[Ran, tuple[str, str]]:
    """Run the commands in order until one fails or a stop is asked: what ran, and the command
    and name that were running when a `--stop` came (empty if none). `run` is the run's record,
    its `log` the file the commands write in."""
    ran: Ran = []
    s = lock.slot  # the slot this gate took: its run file, its stop marker
    for i, cmd in enumerate(cmds):
        if stop_asked(s):  # stopped between two commands: none starts
            # the record names the previous command (the one that last ran), or the first
            return ran, (ran[-1][0], names[i - 1]) if ran else (cmd, names[i])
        p = spawn(cmd, names[i], Path(run.log), wt)
        lock.holding(f"{run.cr} pid {os.getpid()} pg{p.pid}")
        run_write(s, run.model_copy(update={"command": cmd, "name": names[i], "pg": p.pid}))
        if stop_asked(s):  # asked before the stopper could see this group: stop it here
            procs.stop_group(p.pid)
        rc = p.wait() if wait is None else wait(p)
        if stop_asked(s):  # stopped: no pass, and no failure of the code
            return ran, (cmd, names[i])
        ran.append((cmd, rc))
        if rc:
            break  # the commands after a failure are not run
    return ran, ("", "")


class Stopped(NamedTuple):
    head: str
    pg: int | None  # the suite group that was stopped
    acted: bool  # something was stopped or recorded


def ask_stop(store: PlanStore, s: Slot, h: Holder) -> tuple[bool, int | None]:
    """Ask the gate the slot's lock names to stop and stop its suite, each only while it is
    still the process the lock recorded. Returns whether the command lives and the group."""
    recorded = mtime(store, s.lock)
    gate_alive = procs.alive_since(h.pid, recorded, False)
    pg = h.pg if h.pg is not None and procs.alive_since(h.pg, recorded, False) else None
    if gate_alive:
        s.stop.write_text("stop", encoding="utf-8")  # the running gate records it
    if pg is not None:
        procs.stop_group(pg)
    return gate_alive, pg


def stopped_line(cr_id: str, pg: int | None) -> str:
    return f"stopped the long gate of {cr_id}" + (f" (pg{pg})" if pg is not None else "")


def stop_and_wait(store: PlanStore, s: Slot, h: Holder, timeout_s: float) -> Stopped | None:
    """Stop the gate of the slot as `stop_gate` does, then wait for its command to end, so it
    records its own `stopped` with its folder in place. None when it was not running; a gate
    still running at the bound is refused. It logs no event and takes no batch."""
    run = run_read(s)
    gate_alive, pg = ask_stop(store, s, h)
    if not gate_alive:
        return None
    if not procs.wait_gone(h.pid, mtime(store, s.lock), timeout_s):
        raise ChantierError(
            f"order merged {h.cr}: its long gate (pid {h.pid}) did not end within "
            f"{timeout_s:g} s after its stop: nothing recorded; run the order again once it ends",
            EXIT_PRECONDITION,
        )
    return Stopped((run.head if run else ""), pg, True)


def stop_gate(s: Slot, h: Holder, b: Batch, fallback_head: str) -> Stopped:
    """Stop the long gate the slot's lock names (`h`): ask its command to stop and stop its
    suite, each only while it is still the process the lock recorded. The run is recorded
    `stopped`: no pass, no failure. When the command is gone, the stopper records it, in `b`'s
    write. The other slots are not touched."""
    run = run_read(s)
    head = (run.head if run else "") or fallback_head
    gate_alive, pg = ask_stop(b.repo.store, s, h)
    if not gate_alive and run is not None and run.cr == h.cr:  # no run: the lock was stale
        if run.log and Path(run.log).exists():
            with open(run.log, "a", encoding="utf-8") as f:
                f.write(f"result: stopped at {head}: no pass\n")
        on = {"base": run.base} if run.base else {}
        if run.name:
            on["name"] = run.name
        b.log("gate", h.cr, result="stopped", head=head, command=run.command, run=run.run, **on)
        s.run.unlink(missing_ok=True)
        return Stopped(head, pg, True)
    return Stopped(head, pg, gate_alive or pg is not None)
