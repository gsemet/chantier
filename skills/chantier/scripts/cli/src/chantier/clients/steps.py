"""`gate` and `push` on a Driver's machine: the machine runs them in its own worktree, between two
calls to the Board (`commands/served_steps.py`), which checks and records. A machine runs one long
gate at a time, held by a lock in its clone's git folder."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO, Any

from chantier import procs
from chantier.clients import held
from chantier.clients.profiles import Profile
from chantier.commands.gate_run import log_tail, result_lines, spawn, verdict_text
from chantier.commands.push import pushed_line, refuse_worktree, remote_head, run_push, unrecorded
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import try_lock, unlock
from chantier.core.git import git
from chantier.gate_slots import lock_text, parse_holder

Send = Callable[[list[str], str | None], dict[str, Any]]
NOT_RECORDED = "NOT RECORDED on the Board: when it answers, run the gate again"


def _shown(data: dict[str, Any]) -> int:
    """Print what the Board answered; its exit code."""
    sys.stdout.write(data["stdout"])
    sys.stderr.write(data["stderr"])
    return int(data["code"])


def _given(data: dict[str, Any], name: str) -> dict[str, Any]:
    found: dict[str, Any] = data.get("given") or {}
    if name not in found:
        raise ChantierError(
            f"remote: the Board's answer holds no {name} step: update it, then run this again",
            EXIT_EXTERNAL,
        )
    return dict(found[name])


def _taken(path: Path) -> ChantierError:
    who = parse_holder(lock_text(path))
    return ChantierError(
        f"a long gate of {who.cr if who else 'a CR'} runs on this machine: run this again when "
        "it ends",
        EXIT_PRECONDITION,
    )


def _write_holder(f: IO[str], text: str) -> None:
    f.seek(0)
    f.truncate()
    f.write(f" {text}")  # byte 0 is the lock
    f.flush()


@contextlib.contextmanager
def _one_gate(clone: Path, cr: str) -> Iterator[Callable[[int], None]]:
    """This machine's one long gate: the lock, held while it runs. A gate that died may have left
    its suite running: that one is refused too. Gives the function that names the suite."""
    path = held.state_folder(clone) / "elsewhere" / "long-gate.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+", encoding="utf-8") as f:
        if not try_lock(f):
            raise _taken(path)
        try:
            left = parse_holder(lock_text(path))
            if left and left.pg and procs.alive_since(left.pg, path.stat().st_mtime, True):
                raise _taken(path)
            _write_holder(f, f"{cr} pid {os.getpid()}")
            yield lambda pg: _write_holder(f, f"{cr} pid {os.getpid()} pg{pg}")
            _write_holder(f, "")
        finally:
            unlock(f)


def _note(log: Path, text: str) -> None:
    with open(log, "a", encoding="utf-8") as f:
        f.write(text)


def _run(
    step: dict[str, Any], log: Path, wt: Path, holding: Callable[[int], None]
) -> list[tuple[str, int]]:
    """Run the commands in order until one fails. An interrupted gate stops its suite."""
    ran: list[tuple[str, int]] = []
    for cmd, name in zip(step["commands"], step["names"], strict=True):
        p = spawn(cmd, name, log, wt)
        try:
            holding(p.pid)
            rc = p.wait()
        except BaseException:
            procs.stop_group(p.pid)
            raise
        ran.append((cmd, rc))
        if rc:
            break
    return ran


def gate(args: argparse.Namespace, profile: Profile, send: Send) -> int:
    if args.stop:
        raise ChantierError(
            f"gate {args.cr} --stop: end the `gate` command you started, by its id; it then "
            "records nothing",
            EXIT_PRECONDITION,
        )
    if args.first:
        raise ChantierError(
            f"gate {args.cr} --first orders the main machine's queue: run it there", EXIT_USAGE
        )
    with _one_gate(Path(profile.clone), args.cr) as holding:
        begun = send(["--step", "begin"], None)
        if _shown(begun):
            return int(begun["code"])
        return _gate_run(_given(begun, "gate"), send, holding)


def _gate_run(step: dict[str, Any], send: Send, holding: Callable[[int], None]) -> int:
    wt, start = Path(step["worktree"]), step["head"]
    stamped = time.strftime("%Y%m%d-%H%M%S")
    log = Path(step["files"]) / "work" / "gates" / f"{stamped}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    _note(log, f"gate {step['cr']} branch {step['branch']} head {start}\n")
    ran = _run(step, log, wt, holding)
    end = git("rev-parse", "HEAD", cwd=wt)
    _note(log, f"result: {verdict_text(ran, start, end)}\n")  # the log's last line
    for line in result_lines(ran, start, end):
        print(line)
    sys.stdout.flush()
    result = {
        "run": f"{stamped}-{os.getpid()}",
        "head": start,
        "end": end,
        "base": step["base"],
        "names": step["names"],
        "ran": ran,
    }
    failed = end != start or any(rc for _, rc in ran)
    try:
        done = send(["--step", "end"], json.dumps(result))
    except ChantierError as e:
        print(f"log {log.as_posix()}")
        print(f"{e}\n{NOT_RECORDED}", file=sys.stderr)
        return EXIT_EXTERNAL
    code = _shown(done)  # a refusal of the result says why
    tail = log_tail(log)[1:] if failed else []
    print("\n".join([f"log {log.as_posix()}", *tail]))
    return code


def push(args: argparse.Namespace, profile: Profile, send: Send) -> int:
    begun = send(["--step", "begin"], None)
    if _shown(begun):
        return int(begun["code"])
    step = _given(begun, "push")
    cr, branch, remote = step["cr"], step["branch"], step["remote"]
    wt = Path(step["worktree"])
    refuse_worktree(cr, branch, wt)
    expected = remote_head(wt, remote, branch)
    run_push(cr, branch, wt, remote, expected)
    head = git("rev-parse", "HEAD", cwd=wt)
    print(pushed_line(branch, head, remote, expected))
    sys.stdout.flush()
    try:
        done = send(["--step", "end"], json.dumps({"head": head, "expected": expected}))
    except ChantierError as e:
        raise unrecorded(cr, branch, head, str(e), e.code) from e
    return _shown(done)
