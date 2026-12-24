"""The parser of the `help` command; the handler loads when it runs."""

from __future__ import annotations

from chantier.commands.registry import NO_BATCH, Subparsers, add_also, add_command

HELP = (
    "print help topics whole, each under its own header (a topic named twice prints once), the "
    "rare cases a refusal or a line named; one unknown name refuses the whole call; with no topic "
    "(or `topics`), list them; --for lists one role's; reads the plugin's cards, needs no "
    "batch and no project (--batch is accepted and ignored); a dev-only reading prints in "
    "chantier's own dev mode, one line in its place otherwise, and for such a reading only the "
    "session's project is found, read-only, to know the mode"
)


def register(sub: Subparsers) -> None:
    """Declare `help`."""
    s = add_command(sub, "help", "chantier.commands.help:show", HELP, NO_BATCH)
    s.add_argument(
        "topic",
        nargs="*",
        help="the topics to print whole, in one call (none, or `topics`: list them all)",
    )
    s.add_argument("--batch", help="accepted and ignored: help reads no batch")
    s.add_argument(
        "--for", dest="role", help="list this role's commands, then the topics that serve it"
    )
    s.add_argument(
        "--host",
        choices=["claude", "copilot", "t3code"],
        help="the host whose readings to print (default: the detected host)",
    )
    add_also(s, "`--batch B`, ignored")
