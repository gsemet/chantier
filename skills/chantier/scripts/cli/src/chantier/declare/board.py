"""The parser of `board`, the group of the surface server's commands: `board serve`, `webui`,
`live`, `login`, `logout` and `watch` are the new spellings of the six commands of those names,
each declared by the same module, with the same handler and the old name as its `cmd`. Registered
last, it also writes each fold's two "also accepted:" lines (`near_misses.FOLDS`)."""

from __future__ import annotations

import argparse

from chantier.commands.registry import Subparsers, add_also, new_spelling, old_name
from chantier.declare import live, remote, serve, watch, webui
from chantier.near_misses import FOLDS

HELP = "the surface server's commands: serve, webui, live, login, logout, watch"
ACTIONS = ("serve", "webui", "live", "login", "logout", "watch")
# Where each other fold's new spelling is declared: the old command's own parser and this one
# carry the two lines.
HOSTS = {
    "abandon": "triage",
    "restore": "triage",
    "park": "order",
    "inbox": "msg",
    "interests": "journal",
    "log": "handoff",
}


def register(sub: Subparsers) -> None:
    """Declare `board` and its actions; write the folds' epilog lines."""
    s: argparse.ArgumentParser = sub.add_parser(
        "board", help=HELP, description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    for name in ("--project", "--profile", "--skill"):
        s.add_argument(name, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    actions = s.add_subparsers(dest="cmd", required=True, metavar="{" + ",".join(ACTIONS) + "}")
    for module in (serve, webui, live, remote, watch):
        module.register(actions)
    for old, new in FOLDS:
        name = old.split()[0]
        add_also(sub.choices[name], new_spelling(old, new))
        if name in ACTIONS:
            add_also(actions.choices[name], old_name(old, new))
        else:
            add_also(sub.choices[HOSTS[name]], old_name(old, new))
    journal = next(
        a for a in sub.choices["journal"]._actions if isinstance(a, argparse._SubParsersAction)
    )
    add_also(journal.choices["interests"], old_name("interests", "journal interests"))
