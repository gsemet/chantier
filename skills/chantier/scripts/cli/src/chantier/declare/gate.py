"""The parser of the `gate` command(s); the handlers load when one runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import BATCH_EPOCH, Subparsers, add_command, add_lease


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "gate",
        "chantier.commands.next_lines:gate",
        "run the long gate, by the names chantier.yaml's long_gate.commands gives, in the CR "
        "worktree, as many at once as chantier.yaml's "
        "long_gate.parallel (1 by default), the others wait their turn: the next "
        "merge's first, then those moved first, then arrival order; --stop stops this CR's "
        "running one; --first --epoch moves a waiting one first; --resend, on a Driver's machine "
        "elsewhere, sends a kept result",
        BATCH_EPOCH,
    )
    s.add_argument("cr")
    s.add_argument(
        "name",
        nargs="*",
        help="the long gate's names from chantier.yaml's long_gate.commands, run in order, "
        "one per argument; they stop at the first failure",
    )
    s.add_argument(
        "--stop",
        action="store_true",
        help="stop this CR's running long gate: its suite, the gate lock; recorded "
        "`stopped`, no pass; nothing else changes",
    )
    s.add_argument(
        "--first",
        action="store_true",
        help="the steering session's: put this CR's waiting long gate at the head of the queue",
    )
    s.add_argument(
        "--resend",
        action="store_true",
        help="on a Driver's machine elsewhere: send the results the Board did not record; runs "
        "no gate",
    )
    add_lease(s)
    # a logged-in machine's own calls around the run it does itself (`clients/gate_step.py`):
    # `queued` and `running` renew the lease and say which
    s.add_argument("--step", choices=("begin", "queued", "running", "end"), help=argparse.SUPPRESS)
