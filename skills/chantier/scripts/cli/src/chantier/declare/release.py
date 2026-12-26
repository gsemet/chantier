"""The parser of the `release` command(s); the handlers load when one runs."""

from __future__ import annotations

from chantier.commands.registry import BATCH, BATCH_EPOCH, Subparsers, add_command, add_lease


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "release",
        "chantier.commands.next_lines:release",
        "release driver: start an attempt, go for an irreversible action, published",
        BATCH,
    )
    s.add_argument("action", choices=["start", "go", "published"])
    s.add_argument("cr")
    s.add_argument("--note", help="go: the irreversible action; published: version and link")
    add_lease(s, required=True)

    s = add_command(
        sub,
        "cancel",
        "chantier.commands.release:cancel",
        "stop a dropped CR's processes, mark it cancelled and move it where its drop order said",
        BATCH_EPOCH,
    )
    s.add_argument("cr")
