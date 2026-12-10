"""The parser of the `issues` command; the handler loads when it runs."""

from __future__ import annotations

from chantier.commands.registry import NO_BATCH, Subparsers, add_command

HELP = (
    "the owner's /chantier comments on the project's GitHub issues labelled chantier: none shows "
    "whether the project listens and each issue's Griller, label and state; `on` and `off` turn "
    "the listening on and off, on the user's word only; `assign <n> <folder>`, `claim <n>`, "
    "`release <n>` and `budget <n> [--raise]` hold an issue's Griller; `sync <folder> [--posted]` "
    "keeps the issue's P label and state comment (help issues)"
)
ACTIONS = ["on", "off", "assign", "claim", "release", "budget", "sync"]


def register(sub: Subparsers) -> None:
    """Declare `issues`."""
    s = add_command(sub, "issues", "chantier.commands.issues:issues", HELP, NO_BATCH)
    s.add_argument("action", nargs="?", choices=ACTIONS, help="none: show, read-only")
    s.add_argument("target", nargs="*", help="the action's issue number and CR folder")
    s.add_argument(
        "--create-label",
        action="store_true",
        help="on: create the labels chantier and P1 to P4 the repository lacks, on the user's "
        "yes only",
    )
    s.add_argument(
        "--over",
        action="store_true",
        help="assign: take the issue over a Griller's claim whose session is gone",
    )
    s.add_argument(
        "--raise",
        dest="raise_",
        action="store_true",
        help="budget: add one issues.budget to the issue, on the user's yes only",
    )
    s.add_argument(
        "--posted",
        nargs="?",
        const="",
        metavar="COMMENT-URL",
        help="sync: the commands were run; record it, with the state comment's URL on its first "
        "post",
    )
    s.add_argument("--spend", action="store_true", help="show: price each issue's Griller sessions")
