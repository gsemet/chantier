"""The parser of the `opening` command(s); the handlers load when one runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import NO_BATCH, PATH_FORMS, Subparsers, add_command


def _release_options(s: argparse.ArgumentParser) -> None:
    """The options of a batch with a release CR."""
    s.add_argument(
        "--release",
        type=int,
        metavar="N",
        help="the item number of a release CR; by default it waits for every other CR (`order "
        "after` changes it until it acts: a PR, a pushed branch, an approval, the procedure "
        "word, a go, a publication): prepared above them in a stack or a series once they "
        "are handed back ready, after the merges in a parallel batch; its PR is the user's to "
        "merge unless its grant allows it",
    )
    s.add_argument(
        "--autonomous-releases",
        type=int,
        default=0,
        metavar="N",
        help="publications this release may make without asking (needs --budget)",
    )
    s.add_argument(
        "--grant-fixes",
        action="store_true",
        help="the Foreman starts and merges this release's fixes (needs --budget)",
    )


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    s = add_command(
        sub,
        "open",
        "chantier.commands.opening:open_batch",
        "open a batch: each prepared CR gets its folder, and a branch and worktree name; "
        "with no CR the batch is born paused",
        NO_BATCH,
        PATH_FORMS,
    )
    s.add_argument(
        "items",
        nargs="*",
        help="path to a prepared CR folder or specification; none opens the batch paused, "
        "with no CR (`order add` joins CRs to it)",
    )
    s.add_argument(
        "--slots",
        type=int,
        help="the Drivers that run at once; default: batch.slots of the configuration",
    )
    s.add_argument("--budget", type=float, help="USD; no Driver starts past it")
    s.add_argument(
        "--mode",
        choices=["parallel", "series", "stack"],
        default="parallel",
        help="parallel (default): independent CRs, each on the default branch; series: "
        "one after the other, in the order given, each on the previous one's "
        "branch; stack: independent CRs, then a stack driver stacks the PRs",
    )
    s.add_argument(
        "--delivery",
        choices=["continuous-stack", "final"],
        help="a stack's: when the user is asked to merge. continuous-stack (the default): as "
        "soon as a bottom part of the stack is mergeable; final: once, when everything the user "
        "has to merge is ready (`order delivery` changes it later)",
    )
    _release_options(s)
    s.add_argument(
        "--direct",
        action="store_true",
        help="no Foreman session: the Chief of Staff steers the batch itself",
    )
    s.add_argument("--default-branch", help="default: the remote's HEAD")
    s.add_argument("--remote", default="origin")
