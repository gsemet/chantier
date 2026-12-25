"""The parser of the `driver` command(s); the handlers load when one runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import (
    ALSO_LEASE,
    BATCH,
    BATCH_EPOCH,
    LEASE_ALSO,
    PATH_FORMS,
    Subparsers,
    add_command,
    add_hold,
    add_lease,
)
from chantier.core.phases import PHASES


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    _register_take(sub)
    s = add_command(
        sub,
        "round",
        "chantier.commands.next_lines:round_",
        "count a round of the CR (exit 5 past the budget or the limit); its facts",
        BATCH,
    )
    s.add_argument("cr")
    s.add_argument("--note", help="the round's brief, kept in the log")
    add_lease(s, required=True)
    _register_record(sub)
    _register_notes(sub)
    _register_lease(sub)
    _register_wait(sub)


def _register_take(sub: Subparsers) -> None:
    s = add_command(
        sub,
        "take",
        "chantier.commands.driver:take",
        "a Driver takes the CR (or `stack`): the slot, then its facts",
        BATCH_EPOCH,
    )
    s.add_argument("cr", help="the CR, or `stack` for the stack driver")
    s.add_argument(
        "--note",
        help="why a ready or blocked CR goes back to a Driver, or a working CR "
        "restarts (needs `agents set <cr> - --epoch <n>` first)",
    )
    s.add_argument(
        "--reclaim",
        action="store_true",
        help="take a unit whose lease is live (only on the user's word) or not confirmed (once "
        "the host shows its Driver ended): ends that lease and logs it",
    )
    s.add_argument(
        "--environment",
        metavar="NAME",
        help="the CR's Driver runs on the machine that logged in under this name "
        "(chantier login --environment); a change or a fix only",
    )
    s.add_argument(
        "--why",
        help="one line: why the CR goes to (or waits for) another machine than the main one; "
        "asked once environments are described",
    )
    s.add_argument(
        "--later",
        action="store_true",
        help="with --environment and --why: start nothing, record that the CR waits for that "
        "machine; a later take ends the wait",
    )


def _register_wait(sub: Subparsers) -> None:
    s = add_command(
        sub,
        "wait",
        "chantier.commands.waits:wait",
        "a CR's typed waits: list, `<cr> add <type>`, `<cr> clear <id>`",
        BATCH_EPOCH,
        (*LEASE_ALSO, *PATH_FORMS),
    )
    s.add_argument("cr", nargs="?", help="a CR id, or a backlog CR folder")
    s.add_argument("action", nargs="?", choices=["add", "clear"])
    s.add_argument("args", nargs="*", help="add: the type; clear: the wait id")
    s.add_argument("--ref", help="add: the question, the sha or the link")
    s.add_argument("--link", help="add pipeline: the PR or MR link")
    s.add_argument("--note", help="add: why the CR waits")
    add_lease(s, how=ALSO_LEASE)


def _register_record(sub: Subparsers) -> None:
    s = add_command(
        sub,
        "handback",
        "chantier.commands.next_lines:handback",
        "a Driver's end: ready <link> or blocked <reason>",
        BATCH,
    )
    s.add_argument("cr")
    s.add_argument("result", choices=["ready", "blocked"])
    s.add_argument("note", nargs="*")
    s.add_argument(
        "--no-gate",
        metavar="REASON",
        help="ready: the project's rule that declares no long gate or exempts this CR "
        "from it; the steering session checks it",
    )
    s.add_argument(
        "--no-pr",
        action="store_true",
        help="ready: the CR opens no PR (its specification says so); the note says where its "
        "findings are, and the user's `order accept` ends it done",
    )
    add_lease(s, required=True)

    s.add_argument(
        "--wait",
        action="append",
        metavar="TYPE[=REF]",
        help="blocked: a typed wait the CR records (answer=<question>, approval, pipeline[=<sha>], "
        "merge[=<link>]); repeatable",
    )


def _register_notes(sub: Subparsers) -> None:
    s = add_command(
        sub,
        "note",
        "chantier.commands.driver_notes:note",
        "a line in the CR's record, shown in its STATUS.md",
        BATCH_EPOCH,
    )
    s.add_argument("cr")
    s.add_argument("text", nargs="*")
    s.add_argument("--draft", help="a file the user reviews and edits in place")
    add_lease(s)

    s = add_command(
        sub,
        "phase",
        "chantier.commands.driver_notes:phase",
        "record the step the CR is at, shown by the status, the board and the pane",
        BATCH,
        ('`phase <cr> "<step> <detail>"` = `phase <cr> <step> <detail>`',),
    )
    s.add_argument("cr")
    s.add_argument("phase", choices=PHASES)
    s.add_argument("detail", nargs="*", help="review: the step's name; gate, release: optional")
    s.add_argument(
        "--note", help="first record this note, as `note` does, and print the context: line"
    )
    add_hold(s)
    add_lease(s)

    s = add_command(
        sub, "log", "chantier.commands.facts:log", "the CR's events", BATCH_EPOCH, LEASE_ALSO
    )
    s.add_argument("cr")
    add_lease(s, how=ALSO_LEASE)


def _register_lease(sub: Subparsers) -> None:
    s = add_command(
        sub,
        "lease",
        "chantier.commands.leases:lease",
        "a unit's lease: `lease <unit>` shows it, `lease <unit> renew --lease <n>` renews it, "
        "`lease <unit> hold --lease <n> [--minutes N]` keeps it live for N minutes (1 to 90, 45 by "
        "default) and runs nothing",
        BATCH,
        (
            "`--lease N` before the unit (`lease --lease N CR-7 renew`)",
            "`lease <unit> --lease N` = `lease <unit> renew --lease N`",
        ),
    )
    s.add_argument("unit", help="a CR, `stack` or a QA order `O-k`")
    add_lease(s, how=ALSO_LEASE)
    s.add_argument(
        "rest",
        nargs=argparse.REMAINDER,
        help="[renew|hold] [--lease N] [--minutes N] [--batch B]: the form after the unit, as "
        "written in `lease --help`",
    )
