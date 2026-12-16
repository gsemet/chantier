"""Writes each fold's "also accepted:" lines (`near_misses.FOLDS`): the new spelling on the old
command's parser, the old name on the one that runs it. Registered last, after every command it
reaches. (`board` itself is the Chantier Board's command, declared by `declare/serve.py`.)"""

from __future__ import annotations

import argparse

from chantier.commands.registry import Subparsers, add_also, new_spelling, old_name
from chantier.near_misses import FOLDS

# Where each fold's new spelling is declared: the old command's own parser and this one carry the
# two lines.
HOSTS = {
    "abandon": "triage",
    "restore": "triage",
    "park": "order",
    "inbox": "msg",
    "interests": "journal",
    "log": "handoff",
}


def register(sub: Subparsers) -> None:
    """Write the folds' epilog lines."""
    for old, new in FOLDS:
        name = old.split()[0]
        add_also(sub.choices[name], new_spelling(old, new))
        add_also(sub.choices[HOSTS[name]], old_name(old, new))
    journal = next(
        a for a in sub.choices["journal"]._actions if isinstance(a, argparse._SubParsersAction)
    )
    add_also(journal.choices["interests"], old_name("interests", "journal interests"))
