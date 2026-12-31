"""`chantier` entry point: argparse, at most ten output lines, exit codes from ChantierError."""

from __future__ import annotations

import argparse
import shutil
import sys
import textwrap
from typing import Any, NoReturn

from chantier import __version__, plugin_files
from chantier.clients import remote as client
from chantier.commands.registry import GROUPS, OLD_NAMES
from chantier.core import repo
from chantier.core.errors import ChantierError
from chantier.core.ids import normalize_cr
from chantier.declare import (
    access,
    batch_status,
    board,
    brief,
    closing,
    conflicts,
    cost,
    delivery,
    driver,
    environments,
    facts,
    forge_stack,
    gate,
    help,
    host,
    intake,
    interests,
    issues,
    journal,
    judge,
    live,
    models,
    msg,
    next,
    opening,
    orders,
    park,
    preflight,
    release,
    remote,
    retro,
    rules,
    seat,
    serve,
    summary,
    sync,
    validate,
    watch,
    webui,
)
from chantier.near_misses import FOLDS, normalize
from chantier.plansync import lines as plansync_lines

MAX_LINES = 10
# The facts of a CR, a list of files, the whole batch, or what the user approves, is useless cut
# short.
FULL_OUTPUT = {
    "init",  # in a surface: each path, what differs and what is still missing
    "migrate",  # what moves, what is deleted and what is left to do
    "take",
    "board",  # a running board's lines, and on T3 Code the progress link's two
    "web",
    "round",
    "brief",  # the prompt, and below it the start block and a worker's step lines
    "issues",  # one line per issue, and the `gh` commands to run
    "seat",  # the arrivals no watcher told, listed once
    "surface",  # every project of the surface
    "wait",
    "handoff",
    "asks",
    "close",
    "pause",
    "agents",  # `agents set stack -` at the batch's end prints its cleanup
    "order",  # the end of the last CR prints its cleanup and the pause
    "handback",
    "cancel",
    "rules",
    "next",  # the due list, one line each
    "inbox",  # the unread messages, one line each
    "judge",  # an ask cut short would drop a gap
    "conflicts",  # one line per pair, then the ask
    "retro",  # a draft cut short would drop points
    "host",
    "help",
    "log",
    "status",
    "cost",
    "playbook",
    "models",
    "environments",  # one line per described environment
    "preflight",
    "watch",
    "validate",
    "interests",
    "journal",
    "sync",  # a conflict names its files
}


class Usage(Exception):
    """What a quiet parser raises in place of printing and exiting."""


class _Quiet(argparse.ArgumentParser):
    """A parser that raises `Usage` where argparse would print and exit: the server judges the
    arguments of a client's command with it (the subparsers are of its class)."""

    def error(self, message: str) -> NoReturn:
        raise Usage(message)

    def exit(self, status: int = 0, message: str | None = None) -> NoReturn:
        raise Usage((message or "").strip() or "this option prints and exits")

    def _print_message(self, message: str, file: Any = None) -> None:
        pass


_MODULES = (
    preflight,
    intake,
    opening,
    orders,
    park,
    seat,
    serve,
    webui,
    live,
    batch_status,
    brief,
    driver,
    access,
    next,
    msg,
    judge,
    conflicts,
    host,
    rules,
    models,
    environments,
    help,
    facts,
    gate,
    delivery,
    forge_stack,
    release,
    remote,
    closing,
    retro,
    cost,
    summary,
    interests,
    issues,
    journal,
    sync,
    validate,
    watch,
    board,  # last: it writes every fold's epilog lines
)
HELP_INDENT = 2
HELP_NAME = 22  # the column of the commands' help texts


def _parser(quiet: bool = False) -> argparse.ArgumentParser:
    """The root parser and the options every command shares; each module declares its own."""
    kind = _Quiet if quiet else argparse.ArgumentParser
    p = kind(
        prog="chantier",
        description="The chantier team's CLI.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _root_options(p)
    sub = p.add_subparsers(
        dest="cmd", required=True, metavar="<command>", help="one of the commands below"
    )
    for module in _MODULES:
        module.register(sub)
    p.epilog = _grouped(sub)
    return p


def _entry(name: str, help_: str | None, width: int) -> list[str]:
    """One command of the grouped help: its name, then its help text wrapped beside it."""
    head = " " * HELP_INDENT + name
    lines = textwrap.wrap(help_ or "", max(width - HELP_NAME, 20)) or [""]
    if len(head) >= HELP_NAME:
        return [head, *(" " * HELP_NAME + line for line in lines)]
    return [head.ljust(HELP_NAME) + lines[0], *(" " * HELP_NAME + line for line in lines[1:])]


def _grouped(sub: argparse._SubParsersAction) -> str:  # type: ignore[type-arg]
    """`chantier --help`'s commands, in `GROUPS`' six groups then the
    old names with their new spellings. The subparsers' own list, argparse's one block, is
    emptied: argparse groups no subcommand."""
    helps = {a.dest: a.help for a in sub._choices_actions}
    sub._choices_actions.clear()
    width = shutil.get_terminal_size().columns - 2
    out: list[str] = []
    for title, names in GROUPS:
        out += ["", f"{title}:"]
        for name in names:
            out += _entry(name, helps[name], width)
    out += ["", f"{OLD_NAMES}:"]
    pad = max(len(old) for old, _ in FOLDS)
    out += [" " * HELP_INDENT + f"{old.ljust(pad)}  = {new}" for old, new in FOLDS]
    return "\n".join(out[1:])


def _root_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--version", action="version", version=f"chantier {__version__}")
    p.add_argument(
        "--project",
        help="the project's folder in a planning surface "
        "(`<surface>/projects/<name>`, or the bare name); omitted: the project's own "
        ".agents/changes/, or the surface's only project",
    )
    p.add_argument(
        "--profile",
        help="the profile (`chantier login`) that runs this command on its server, or `local` "
        "to run it here; omitted: the default profile, for the projects it was logged in for",
    )
    p.add_argument(
        "--skill",
        help="the chantier skill's folder, needed when this code runs from uv's cache (a plugin "
        "install); omitted: CHANTIER_SKILL_DIR, else the folder this code lives in",
    )


def _one_spelling_of_a_cr(args: argparse.Namespace) -> None:
    for name in ("cr", "fix_for"):
        if hasattr(args, name):
            setattr(args, name, normalize_cr(getattr(args, name)))
    if getattr(args, "crs", None):
        args.crs = [normalize_cr(x) for x in args.crs]


TAIL = (
    "next: ",
    "watch: not running:",
)  # the last lines a cut and the planning sync's notes keep last


def _tail(lines: list[str]) -> int:
    """How many of the last two lines are a `next:` or a `watch: not running:` line."""
    n = 0
    while n < min(2, len(lines)) and lines[-1 - n].startswith(TAIL):
        n += 1
    return n


def cut(lines: list[str]) -> list[str]:
    """Past `MAX_LINES`, the output is cut from the end, but a last `next:` line and a last
    `watch: not running:` line (the Site Manager's trigger) stay last."""
    if len(lines) <= MAX_LINES:
        return lines
    if tail := _tail(lines):
        keep = MAX_LINES - 1 - tail
        return [*lines[:keep], f"… {len(lines) - keep - tail} more lines", *lines[-tail:]]
    return [*lines[: MAX_LINES - 1], f"… {len(lines) - MAX_LINES + 1} more lines"]


def with_notes(lines: list[str]) -> list[str]:
    """The `planning sync: <state>: not pushed yet (...)` lines of a command that wrote to a
    surface,
    before a last `next:` line and a last `watch: not running:` line."""
    notes = plansync_lines.notes()
    if not notes:
        return lines
    at = len(lines) - _tail(lines)
    return [*lines[:at], *notes, *lines[at:]]


def _keep_figures(args: argparse.Namespace, *, accepted: bool = False) -> None:
    """The spend a Driver's machine sent with the command, recorded before it runs and, once it
    is `accepted`, put on its CR."""
    from chantier.core import observation  # noqa: PLC0415 - pydantic, not at start-up

    if observation.figures() is None:
        return
    from chantier.commands.cost.sent_rows import keep  # noqa: PLC0415 - not at start-up

    keep(args, accepted=accepted)


def main(argv: list[str] | None = None) -> int:
    # Output holds `→` and paths: UTF-8 everywhere, not the Windows code page of a pipe.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = _parser()
    argv = normalize(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(argv)
    _one_spelling_of_a_cr(args)
    from chantier.core import observation  # noqa: PLC0415 - pydantic, not at start-up

    observation.receive(getattr(args, "cr", None))
    repo.PROJECT = args.project
    repo.COMMAND = " ".join(
        filter(
            None,
            (
                args.cmd,
                getattr(args, "kind", None) if args.cmd == "order" else None,
                getattr(args, "action", None) if args.cmd == "summary" else None,
                "set" if args.cmd == "models" and args.words[:1] == ["set"] else None,
            ),
        )
    )
    plugin_files.SKILL = args.skill
    plansync_lines.forget()
    try:
        sent = client.forward(args, argv, parser)
        if sent is not None:  # a profile's server ran it
            return sent
        _keep_figures(args)  # kept whatever the command then says
        result: Any = args.fn(args)
        _keep_figures(args, accepted=True)
        if observation.environment():  # a Driver's machine gets the CR's files with the answer
            from chantier.commands.holder import answer  # noqa: PLC0415 - not at start-up

            answer(args)
    except ChantierError as e:
        print(f"error: {e}", file=sys.stderr)
        return e.code
    lines, code = result if isinstance(result, tuple) else (result, 0)
    full = args.cmd in FULL_OUTPUT or (args.cmd == "order" and args.kind == "qa")  # a prompt
    if not full:
        lines = cut(lines)
    if args.cmd != "board":  # its routes write too, and its output is its own
        lines = with_notes(lines)
    if lines:  # `board` printed its own lines while it served
        print("\n".join(lines))
    return int(code)


if __name__ == "__main__":
    sys.exit(main())
