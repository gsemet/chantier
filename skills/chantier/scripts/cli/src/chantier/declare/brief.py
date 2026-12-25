"""The parser of the `brief` command; the handler loads when it runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import (
    BATCH_EPOCH,
    Subparsers,
    add_command,
    add_hold,
    add_offered,
    add_pass,
)

HELP = (
    "write one role's start brief (its card, the floor, its unit's facts, its host rows (a "
    "worker's whole, the other roles' by name)) in the git folder and print the short prompt "
    "that points at it, then a `=== start` block (agent, model, escalation, effort, read from "
    "the configuration now); for the retro critic it reads the points file --points names; it "
    "records nothing, except a worker's step, note and lease when the Driver passes --lease; a "
    "role that lists brief_options in roles.yaml needs "
    "them all (--kind, --crs, --commit, --record-cr) and gets them in its facts, the others "
    "refuse them; it saves, in the CR's work/scratch/, the diff an "
    "inspector reviews and the description a verifier's description pass checks"
)


def add_demo_options(s: argparse.ArgumentParser) -> None:
    """The options of a role that shows what was delivered (`brief_options` in roles.yaml)."""
    s.add_argument(
        "--kind",
        choices=["stack", "batch", "asked"],
        help="for a role that takes it: what the visit covers, one finished stack, the end of "
        "a batch or what the owner asked for",
    )
    s.add_argument(
        "--crs",
        dest="shown_crs",  # not `crs`: the parser's own pass reads that name as a list of CRs
        metavar="CR[,CR...]",
        help="for a role that takes it: the CRs to show (each found in the batch or in "
        "5-archives/)",
    )
    s.add_argument(
        "--commit",
        metavar="REV",
        help="for a role that takes it: the commit to show, printed as a full SHA",
    )
    s.add_argument(
        "--record-cr",
        metavar="CR",
        help="for a role that takes it: the CR whose folder carries the record; its work/demo/ "
        "is the output folder, found now, in the batch or in 5-archives/",
    )


def register(sub: Subparsers) -> None:
    """Declare `brief`."""
    s = add_command(sub, "brief", "chantier.commands.brief:brief", HELP, BATCH_EPOCH)
    s.add_argument("role", help="the role to brief")
    s.add_argument(
        "unit",
        nargs="?",
        help="the role's unit: a CR, the stack, a QA order (O-k) or a CR's folder; none for a "
        "role-only brief",
    )
    s.add_argument(
        "--lease",
        type=int,
        help="a Driver's lease number on its unit: its own brief checks it, never renews or takes "
        "it; a worker's brief records the worker's step and renews it",
    )
    add_hold(s)
    s.add_argument(
        "--note",
        help="for a worker, with --lease: first record this note, as `note` does, and print the "
        "context: line",
    )
    s.add_argument(
        "--cards",
        metavar="FOLDER",
        help="read the card and the floor from this folder (<card's file name>, floor.md)",
    )
    add_offered(s)
    add_pass(s)
    add_demo_options(s)
    s.add_argument(
        "--points",
        metavar="FILE",
        help="the retro critic's points: this file is read (a point is a '- ' item, its further "
        "lines indented), looked for in the planning folder, then in the working folder",
    )
