"""The parser of the `intake` command(s); the handlers load when one runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import (
    NO_BATCH,
    PATH_FORMS,
    ReadFirst,
    Subparsers,
    add_command,
    add_unpublished,
)


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "init",
        "chantier.commands.intake:init",
        "create the empty stage folders of the planning folder and its .gitignore; in a planning "
        "surface, also the project's project.md, checkout.yml and chantier.yaml when absent, and "
        "say what is still missing",
        NO_BATCH,
    )
    s.add_argument(
        "--remote",
        help="in a planning surface: the URL of the project's repository, or its local path",
    )

    s = add_command(
        sub,
        "migrate",
        "chantier.commands.migrate:migrate",
        "move the plan of the clone's .agents/changes/ into the planning folder of --project "
        "<surface>/projects/<name>, and delete the source; without --yes, check and list only",
        NO_BATCH,
    )
    s.add_argument("--yes", action="store_true", help="move and delete, on the user's yes")

    s = add_command(
        sub, "file", "chantier.commands.intake:file_cr", "file a request in the inbox", NO_BATCH
    )
    s.add_argument("item", help="request text, or @path to the raw request")
    s.add_argument(
        "--title",
        help="a short title (72 characters at most), filed as the `# ` heading, the text below it",
    )
    s.add_argument("--slug", help="folder name when the inferred slug is already used")
    add_unpublished(s)

    s = add_command(
        sub,
        "triage",
        "chantier.commands.intake:triage",
        "move an inbox, backlog or 3-ready CR to a priority of the backlog, to 3-ready, or back "
        "to the inbox; or mark a CR, at any stage of its grill, for the running batch; or archive "
        "one the grill answered (--done --note); --abandon and --restore run abandon and restore",
        NO_BATCH,
        PATH_FORMS,
    )
    _register_triage_choices(s)
    add_unpublished(s)
    _register_trash(sub)


def _register_triage_choices(s: argparse.ArgumentParser) -> None:
    s.add_argument(
        "item",
        help="path to the CR folder: 1-inbox/<item>, 2-backlog/P<n>/<item> or 3-ready/<item>",
    )
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--priority", choices=["P1", "P2", "P3", "P4"])
    g.add_argument(
        "--ready",
        action="store_true",
        help="the CR waits in 3-ready for the next batch; it joins no batch",
    )
    g.add_argument(
        "--inbox",
        action="store_true",
        help="the CR goes back to 1-inbox (from the backlog or 3-ready)",
    )
    g.add_argument(
        "--running-batch",
        action="store_true",
        help="mark an inbox or backlog CR, at any stage of its grill, for the open batch "
        "(work/running-batch); it moves nothing, and joins by `order add` once specified",
    )
    g.add_argument(
        "--done",
        action="store_true",
        help="the grill answered it: archive the CR straight to 5-archives with the user's "
        "justification (--note); only on the user's word",
    )
    g.add_argument(
        "--abandon",
        action=ReadFirst,
        nargs=0,
        const="abandon",
        default=False,
        help="move an explicitly abandoned CR to trash: runs `abandon <item>`",
    )
    g.add_argument(
        "--restore",
        action=ReadFirst,
        nargs=0,
        const="restore",
        default=False,
        help="bring a trashed CR (6-trash/<item>) back to the inbox: runs `restore <item>`, "
        "with its --slug S (accepted with --restore only)",
    )
    s.add_argument(
        "--note",
        help="--done: the justification and explanation, or @<file> for a long text",
    )


def _register_trash(sub: Subparsers) -> None:
    s = add_command(
        sub,
        "abandon",
        "chantier.commands.intake:abandon",
        "move an explicitly abandoned CR to trash",
        NO_BATCH,
        PATH_FORMS,
    )
    s.add_argument("item", help="path to the unclaimed CR folder, or its short name")

    s = add_command(
        sub,
        "restore",
        "chantier.commands.intake:restore",
        "bring a trashed CR back to the inbox",
        NO_BATCH,
    )
    s.add_argument("item", help="path to the folder directly under 6-trash")
    s.add_argument("--slug", help="the inbox name, when the old one is taken or to rename")
