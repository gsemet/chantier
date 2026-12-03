"""The parser of the `closing` command(s); the handlers load when one runs."""

from __future__ import annotations

from chantier.commands.registry import BATCH, BATCH_EPOCH, Subparsers, add_command


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    add_command(
        sub,
        "pause",
        "chantier.commands.closing:pause",
        "pause the batch once its work is done: refused while anything is live or already "
        "paused; prints the cost to date",
        BATCH_EPOCH,
    )

    s = add_command(
        sub,
        "close",
        "chantier.commands.closing:close",
        "refused while anything of the batch runs (a held agent, the current Foreman included, "
        "whose transcript shows it still runs, or that cannot be read); the session's other "
        "subagents and replaced Foremans are listed, never a block; prints the final cost and "
        "what deleting a paused batch would remove; --yes deletes it; --stopped NAME passes a "
        "held agent that stopped without its hand-back, or whose transcript cannot be read, on "
        "the user's word; refused when the final cost cannot be priced, which --unpriced alone "
        "passes, on the user's word",
        BATCH,
    )
    s.add_argument("--yes", action="store_true", help="on the user's word")
    s.add_argument(
        "--stopped",
        action="append",
        metavar="NAME",
        help="(repeatable) an agent the batch holds (`agents set`, or the current Foreman's "
        "session id) that the user declares stopped: its transcript reads as running but it "
        "ended without its hand-back, or it cannot be read (refused while its unit holds a live "
        "lease); on the user's word only, recorded in the batch's record; it never passes a "
        "recorded stack agent, which always refuses: clear it with `agents set stack -`",
    )
    s.add_argument(
        "--unpriced",
        action="store_true",
        help="on the user's word only: close a batch whose final cost cannot be priced, or that "
        "stops on a subagent's .meta.json, with its cost unknown, kept in the batch's record "
        "(`closed_unpriced`; only the Chief of Staff's line when the rest can be priced); "
        "without --yes it shows what goes; refused on a batch whose cost can be priced, a floor "
        "included",
    )
