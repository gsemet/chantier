"""`push` on a Driver's machine: the machine runs it in its own worktree, between two calls to the
Board (`commands/served_steps.py`), which checks and records. `gate` is run the same way
(`clients/gate_step.py`)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from chantier.clients.profiles import Profile
from chantier.commands.push import pushed_line, refuse_worktree, remote_head, run_push, unrecorded
from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.core.git import git

Send = Callable[[list[str], str | None], dict[str, Any]]


def shown(data: dict[str, Any]) -> int:
    """Print what the Board answered; its exit code."""
    sys.stdout.write(data["stdout"])
    sys.stderr.write(data["stderr"])
    return int(data["code"])


def given(data: dict[str, Any], name: str) -> dict[str, Any]:
    found: dict[str, Any] = data.get("given") or {}
    if name not in found:
        raise ChantierError(
            f"remote: the Board's answer holds no {name} step: update it, then run this again",
            EXIT_EXTERNAL,
        )
    return dict(found[name])


def push(args: argparse.Namespace, profile: Profile, send: Send) -> int:
    begun = send(["--step", "begin"], None)
    if shown(begun):
        return int(begun["code"])
    step = given(begun, "push")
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
    return shown(done)
