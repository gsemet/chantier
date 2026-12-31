"""The parser of the `orders` command(s); the handlers load when one runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import BATCH_EPOCH, Subparsers, add_command


def _marks(s: argparse.ArgumentParser) -> None:
    """`order`'s options that only one kind reads."""
    s.add_argument("--fix-for", help="add: the release CR this fix is for")
    s.add_argument(
        "--unreachable",
        action="store_true",
        help="handover: the Driver could not be reached; adds the mark to the open handover "
        "(--note: the host's words)",
    )
    s.add_argument(
        "--follow-up",
        help="waive <cr>: the backlog folder (1-inbox, 2-backlog/P*, 3-ready) of the CR that "
        "runs the long gate on main afterwards",
    )
    s.add_argument(
        "--release",
        action="store_true",
        help="add: the folder is a release CR, which waits by default for every CR of the batch "
        "that has not ended, its fixes aside",
    )
    s.add_argument(
        "--repair",
        action="store_true",
        help="add: a repair CR, placed below every CR not ended (help repair-cr)",
    )
    s.add_argument(
        "--asked",
        help="add --repair --epoch: the Foreman's repair ask that got no answer",
    )
    s.add_argument("--environment", help=argparse.SUPPRESS)  # refused: `take` alone has it


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "order",
        "chantier.commands.next_lines:order",
        "the user's word, recorded at once; the Foreman does what needs its hands",
        BATCH_EPOCH,
    )
    s.add_argument(
        "kind",
        help="add [--release], after (--note replaces, --add/--remove change one), "
        "drop (--note trash|ready|P1..P4; a release too, unless it did what cannot be undone), "
        "merged, accept (a CR handed back with no PR: it ends done; the user's words in "
        "--note), handover|return (the user takes a CR from its Driver, then gives it back), "
        "hold|unhold (a live or queued CR, or a ready CR of a stack, out of the slots "
        "and the order, and back), note, rounds, slots, budget, qa, "
        "mode (any mode to any other), delivery (a stack's: continuous-stack|final), "
        "waive stack|<cr> [--follow-up] (the long gate; --note - withdraws); "
        "for a release CR: approve, grant, confirm, abandon (the user's words in --note: a "
        "release that did what cannot be undone ends where it is; `chantier abandon <folder>` "
        "is for a CR that no batch holds); the Foreman: done <O-k>, merged "
        "--epoch, add --fix-for --epoch, add --repair --asked <A-k> --epoch, slots --epoch "
        "(one more for one step, then the former number)",
    )
    s.add_argument("cr", nargs="?", default="-", help="the CR, or the order id for `done`")
    s.add_argument(
        "--note",
        help="add: <folder>, or a release's fix file; drop: trash, P1..P4 or ready (the next "
        "batch, 3-ready), where the CR goes (the user's word; never a default); "
        "after: the CRs it waits for, replacing the list (ids, slugs or paths, comma separated), "
        "or - for none; note: the line; abandon, accept: the user's words; rounds, "
        "slots, budget: the number; mode: parallel, series or stack; delivery: continuous-stack "
        "or final; qa: what to test; "
        "approve: the action; grant: releases=N fixes=on|off budget=N (the release's amount); "
        "confirm: the user's word to run the release procedure, once its waits are merged",
    )
    for flag, to in (("--add", "add to"), ("--remove", "take out of")):
        help_ = f"after: the CRs to {to} what it waits for, comma separated; the rest stays"
        s.add_argument(flag, help=help_)
    _marks(s)
