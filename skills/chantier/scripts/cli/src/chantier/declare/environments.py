"""The parser of the `environments` command; the handler loads when it runs."""

from __future__ import annotations

from chantier.commands.registry import BATCH, Subparsers, add_command

HELP = (
    "read-only: one line per described environment (the `environments` key): its name, tags, "
    "slots held and free, its sentence and whether it logged in for this project; it recommends "
    "none"
)


def register(sub: Subparsers) -> None:
    """Declare `environments`."""
    add_command(
        sub, "environments", "chantier.commands.environment_lines:environments_", HELP, BATCH
    )
