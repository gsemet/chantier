"""The parser of the `web` command; the handler loads when it runs."""

from __future__ import annotations

from chantier.commands.registry import NO_BATCH, Subparsers, add_command

HELP = (
    "print the Chantier Web's link, with its key; start the Chantier Board, detached, when none "
    "runs (it stops by itself 30 minutes after its last client)"
)


def register(sub: Subparsers) -> None:
    """Declare `web`."""
    add_command(sub, "web", "chantier.commands.webui:webui", HELP, NO_BATCH)
