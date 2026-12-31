"""How a command module declares itself: `add_command` and the options every command shares."""

from __future__ import annotations

import argparse
import importlib
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from chantier.core.phases import HOLD_DEFAULT, HOLD_MAX

if TYPE_CHECKING:
    Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]
else:
    Subparsers = argparse._SubParsersAction
Handler = Callable[[argparse.Namespace], Any]

NO_BATCH = "no-batch"  # the command reads no batch
OWN_PROJECT = "own-project"  # no batch, and its own `--project` (`login`: repeatable)
BATCH = "batch"  # `--batch` picks the batch
BATCH_EPOCH = "batch-epoch"  # `--batch`, and the Foreman's `--epoch`


def lazy(path: str) -> Handler:
    """The handler named `module:function`, imported when the command runs, not at start-up."""

    def run(args: argparse.Namespace) -> Any:
        module, _, name = path.partition(":")
        handler: Handler = getattr(importlib.import_module(module), name)
        return handler(args)

    return run


ALSO_LEASE = (
    "accepted on this command too: a valid one renews, a stale one exits 3 (`claim lost`); "
    "without it nothing is checked"
)
IGNORED_LEASE = "accepted and ignored: `rules` names no unit"


def add_unpublished(s: argparse.ArgumentParser) -> None:
    """`--unpublished`: the write is kept on this machine when no planning sync runs."""
    s.add_argument(
        "--unpublished",
        action="store_true",
        help="inbox and backlog only: with no planning sync running, write anyway, unpublished (an "
        "isolated Griller: `help griller-offline`)",
    )


def add_lease(
    s: argparse.ArgumentParser, required: bool = False, *, how: str | None = None
) -> None:
    """`--lease <n>`: the number `take` (or `order qa`) printed, on a Driver's command. `how`: the
    help of a command that accepts it only as a near miss (`ALSO_LEASE`, `IGNORED_LEASE`)."""
    s.add_argument(
        "--lease",
        type=int,
        metavar="N",
        help=how
        or (
            "the lease number `take` printed: "
            + ("required" if required else "optional")
            + " when the unit has a lease; a valid one renews it, a stale one exits 3 "
            "(`claim lost`)"
        ),
    )


def add_hold(s: argparse.ArgumentParser) -> None:
    """`--hold [N]`: after the command's own claim, what `lease <unit> hold` does."""
    s.add_argument(
        "--hold",
        type=int,
        nargs="?",
        const=HOLD_DEFAULT,
        metavar="N",
        help=f"then keep your lease live N minutes (1 to {HOLD_MAX}, {HOLD_DEFAULT} by default), "
        "as `lease hold` does; needs --lease",
    )


LEASE_ALSO = ("`--lease N`, renewed when valid",)
LEASE_IGNORED = ("`--lease N`, ignored",)
EPOCH_FORM = "`--epoch N` before the command name"
PATH_FORMS = (
    "a path repeating the planning prefix (`projects/<name>/changes/1-inbox/<cr>`)",
    "a path from a shell inside the planning folder (`.`)",
    "the CR's short name",
)


def also_text(forms: list[str]) -> str | None:
    """A command's `--help` epilog: one line per near-miss form it accepts."""
    return "\n".join(["also accepted:", *(f"  {f}" for f in forms)]) if forms else None


def add_command(  # noqa: PLR0913, PLR0917 - the command's words
    sub: Subparsers, name: str, fn: str, help_: str, scope: str = BATCH, also: tuple[str, ...] = ()
) -> argparse.ArgumentParser:
    """Add one command: its handler (`module:function`), `--project` and `--profile` (accepted after
    the command too), and its scope."""
    forms = [*also, *([EPOCH_FORM] if scope == BATCH_EPOCH else [])]
    s: argparse.ArgumentParser = sub.add_parser(
        name,
        help=help_,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=also_text(forms),
    )
    s.set_defaults(fn=lazy(fn))
    if scope != OWN_PROJECT:
        s.add_argument("--project", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    s.add_argument("--profile", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    s.add_argument("--skill", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    if scope not in (NO_BATCH, OWN_PROJECT):
        s.add_argument(
            "--batch",
            help="batch number, 4 or batch-04 (default: $CHANTIER_BATCH, else the only running "
            "one)",
        )
    if scope == BATCH_EPOCH:
        s.add_argument(
            "--epoch",
            type=int,
            help=(
                "the steering session's number in the batch (Foreman n°<n>): missing on a "
                "steering command exits 2, stale exits 3"
            ),
        )
    return s


# `chantier --help`'s groups, in order; every name the root parser accepts is in one of them or
# among the old names (`near_misses.FOLDS`), which its last block lists.
GROUPS = (
    (
        "session",
        (
            "preflight",
            "init",
            "migrate",
            "seat",
            "rules",
            "playbook",
            "models",
            "environments",
            "host",
            "help",
            "brief",
            "access",
            "surface",
        ),
    ),
    ("backlog", ("file", "triage", "summary", "validate")),
    ("batch", ("open", "order", "status", "asks", "cost", "retro", "close", "cancel")),
    (
        "steering",
        ("foreman", "next", "judge", "conflicts", "agents", "msg", "stack", "forge-stack", "pause"),
    ),
    (
        "unit",
        (
            "take",
            "round",
            "note",
            "phase",
            "gate",
            "push",
            "ship",
            "verdict",
            "handback",
            "handoff",
            "lease",
            "wait",
            "release",
        ),
    ),
    ("board", ("board", "web", "live", "login", "logout", "watch", "sync", "journal", "issues")),
)
OLD_NAMES = "old names, still accepted"


def add_also(s: argparse.ArgumentParser, form: str) -> None:
    """One more line at the end of a command's "also accepted:" epilog."""
    s.epilog = f"{s.epilog}\n  {form}" if s.epilog else also_text([form])


def new_spelling(old: str, new: str) -> str:
    """The epilog line of an old name: its new spelling."""
    return f"`{new}`: the new spelling of `{old}`"


def old_name(old: str, new: str) -> str:
    """The epilog line of a new spelling: the old name it runs."""
    return f"`{old}`: the old name of `{new}`, still accepted"


class ReadFirst(argparse.Action):
    """An option of a new spelling that `near_misses.normalize` reads before parsing, spelled
    whole (`triage <item> --abandon`, `const`: the old command it runs): reaching the parser, it
    was abbreviated or mixed with what the old command does not take, and is refused."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        parser.error(
            f"argument {self.option_strings[0]}: runs `{self.const}`: spell it whole, with only "
            f"the options `{self.const}` takes"
        )


def add_offered(parser: argparse.ArgumentParser) -> None:
    """`--offered` and `--provider`: what a T3 Code session says it can start."""
    parser.add_argument(
        "--offered",
        action="append",
        metavar="PROVIDER/MODEL",
        help="T3 Code only, repeatable: a model of an enabled provider of "
        "orchestrator_capabilities",
    )
    parser.add_argument(
        "--provider", help="T3 Code only: the starting thread's own provider instance"
    )


def add_pass(parser: argparse.ArgumentParser) -> None:
    """`--pass` and `--image`: which pass a verifier's brief is for."""
    parser.add_argument(
        "--pass",
        dest="pass_kind",
        choices=["normal", "matrix", "description", "image"],
        help="the verifier's pass (default normal): matrix probe, the posted description, or "
        "the images named by --image",
    )
    parser.add_argument(
        "--image", action="append", metavar="PATH", help="an image of an image pass, repeatable"
    )
