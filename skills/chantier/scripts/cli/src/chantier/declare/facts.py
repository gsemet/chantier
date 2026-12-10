"""The parser of the `facts` command(s); the handlers load when one runs."""

from __future__ import annotations

from chantier.commands.registry import (
    ALSO_LEASE,
    BATCH_EPOCH,
    LEASE_ALSO,
    ReadFirst,
    Subparsers,
    add_command,
    add_lease,
)


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "handoff",
        "chantier.commands.facts:handoff",
        "the CR's facts, for any agent; changes nothing (with --lease: renews it)",
        BATCH_EPOCH,
        LEASE_ALSO,
    )
    s.add_argument("cr")
    add_lease(s, how=ALSO_LEASE)
    s.add_argument(
        "--log",
        action=ReadFirst,
        nargs=0,
        const="log",
        default=False,
        help="the CR's events: runs `log <cr>`",
    )
