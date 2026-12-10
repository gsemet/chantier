"""The parser of the `issues` command; the handler loads when it runs."""

from __future__ import annotations

from chantier.commands.registry import NO_BATCH, Subparsers, add_command

HELP = (
    "whether the project listens to the owner's /chantier comments on its GitHub issues "
    "labelled chantier; `on` and `off` turn it on and off, on the user's word only (help issues)"
)


def register(sub: Subparsers) -> None:
    """Declare `issues`."""
    s = add_command(sub, "issues", "chantier.commands.issues:issues", HELP, NO_BATCH)
    s.add_argument(
        "action",
        nargs="?",
        choices=["on", "off"],
        help="turn the listening on or off; none: show it, read-only",
    )
    s.add_argument(
        "--create-label",
        action="store_true",
        help="on: create the label chantier when the repository has none, on the user's yes only",
    )
