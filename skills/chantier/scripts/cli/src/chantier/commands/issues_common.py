"""What the actions of `chantier issues` share: their refusals, their arguments and the listened
repository."""

from __future__ import annotations

import argparse

from chantier.connectors.base import Place
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.forge import issue_comments, listening

OFF_ASSIGN = "the listening is off (help issues)"
TARGETS: dict[str | None, str] = {  # the positional arguments each action takes
    "assign": "<n> <folder>",
    "claim": "<n>",
    "release": "<n>",
    "budget": "<n>",
    "sync": "<folder>",
}
FLAGS = (  # each option, and the one action it goes with (None: `issues` alone)
    ("create_label", "--create-label", "on"),
    ("over", "--over", "assign"),
    ("raise_", "--raise", "budget"),
    ("posted", "--posted", "sync"),
    ("spend", "--spend", None),
)


def refuse(action: str, text: str) -> ChantierError:
    return ChantierError(f"issues {action}: {text}", EXIT_PRECONDITION)


def check_args(args: argparse.Namespace) -> None:
    """Each option with its own action only, and each action with its own arguments."""
    for dest, flag, action in FLAGS:
        if getattr(args, dest) not in (False, None) and args.action != action:
            named = f"issues {action}" if action else "issues"
            raise ChantierError(f"{flag} goes with `{named}`", EXIT_USAGE)
    usage = TARGETS.get(args.action, "")
    if len(args.target) != len(usage.split()):
        words = " ".join(w for w in ("issues", args.action, usage) if w)
        raise ChantierError(f"usage: chantier {words}", EXIT_USAGE)


def number_of(action: str, text: str) -> str:
    """An issue's number as the record keys it."""
    bare = text.removeprefix("#")
    if not bare.isdigit() or not int(bare):
        raise refuse(action, f"not an issue number: {text}")
    return str(int(bare))


def listened(repo: Repo, action: str, off: str = OFF_ASSIGN) -> Place:
    """The repository listened to; refused while the listening is off."""
    if not listening.listening(repo):
        raise refuse(action, off)
    url = issue_comments.origin_url(repo)
    place = issue_comments.github_place(url)
    if place is None:
        raise refuse(action, f"only GitHub issues are read; origin is {url or 'not set'}")
    return place
