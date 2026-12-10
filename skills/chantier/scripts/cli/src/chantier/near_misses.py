"""The forms argparse would refuse that can mean only one thing, rewritten to the canonical form
before it parses: `phase <cr> "gate preflight"` (one quoted word holding the step and its detail),
`--epoch N` before the command's name, and the new spellings of an old command (`FOLDS`), read as
the old command itself (`triage <item> --abandon` as `abandon <item>`). Every other argv comes back
unchanged. Light: it imports
no command and no model, so start-up time does not change."""

from __future__ import annotations

from chantier.core.phases import PHASES

# The commands that declare `--epoch` (`registry.BATCH_EPOCH`); a test keeps it equal to the
# parser's.
EPOCH_COMMANDS = (
    "access",
    "agents",
    "asks",
    "brief",
    "cancel",
    "conflicts",
    "foreman",
    "gate",
    "handoff",
    "inbox",
    "judge",
    "log",
    "next",
    "note",
    "order",
    "park",
    "pause",
    "retro",
    "status",
    "take",
    "wait",
)
ROOT_VALUE_OPTIONS = ("--project", "--profile", "--skill")
VALUE_OPTIONS = (*ROOT_VALUE_OPTIONS, "--lease", "--batch")
# The options of `order` that take a value, skipped to find its kind (`order park`).
ORDER_VALUE_OPTIONS = (
    *VALUE_OPTIONS,
    "--epoch",
    "--note",
    "--add",
    "--remove",
    "--fix-for",
    "--follow-up",
    "--wait",
)
# `triage`'s one-of group: `--abandon` or `--restore` is read as its old command only alone in it.
TRIAGE_CHOICES = ("--priority", "--ready", "--inbox", "--running-batch")
# The old names that a new spelling runs, with that spelling (`--help` and `chantier --help`'s
# last block print them). The `board` six are real nested parsers (`declare/board.py`); the other
# six are rewritten here, before parsing, to the old command's own argv.
FOLDS = (
    ("abandon <item>", "triage <item> --abandon"),
    ("restore <item> [--slug S]", "triage <item> --restore [--slug S]"),
    ("park <cr>", "order park <cr>"),
    ("inbox [--read SEQ|all]", "msg --read [SEQ|all]"),
    ("interests", "journal interests"),
    ("log <cr>", "handoff <cr> --log"),
    ("serve", "board serve"),
    ("webui", "board webui"),
    ("live", "board live"),
    ("login", "board login"),
    ("logout", "board logout"),
    ("watch", "board watch"),
)


def _epoch_before(argv: list[str]) -> tuple[int | None, list[int]]:
    """The command name's place, and the places of an `--epoch N` or `--epoch=N` before it. The
    command name is the first token that is not an option (nor a root option's value)."""
    at: list[int] = []
    i = 0
    while i < len(argv):
        t = argv[i]
        if t == "--epoch" and i + 1 < len(argv):
            at += [i, i + 1]
            i += 2
        elif t.startswith("--epoch="):
            at.append(i)
            i += 1
        elif t in ROOT_VALUE_OPTIONS:
            i += 2
        elif t.startswith("-"):
            i += 1
        else:
            return i, at
    return None, at


def _second_positional(argv: list[str], after: int) -> int | None:
    """The place of the second positional after the command's name, skipping options and the
    values of the ones that take one."""
    seen = 0
    i = after + 1
    while i < len(argv):
        t = argv[i]
        holds = t == "--hold" and i + 1 < len(argv) and argv[i + 1].isdigit()
        if t in (*VALUE_OPTIONS, "--note") or holds:
            i += 2
            continue
        if not t.startswith("-"):
            seen += 1
            if seen == 2:  # noqa: PLR2004 - the CR, then the step
                return i
        i += 1
    return None


def _phase(argv: list[str], name: int) -> list[str]:
    at = _second_positional(argv, name)
    if at is None:
        return argv
    first, space, rest = argv[at].partition(" ")
    if not space or first not in PHASES:
        return argv
    return [*argv[:at], first, *([rest] if rest.strip() else []), *argv[at + 1 :]]


def _first_positional(argv: list[str], after: int) -> int | None:
    """The place of the first positional after the command's name (`order`'s kind)."""
    i = after + 1
    while i < len(argv) and argv[i] != "--":
        t = argv[i]
        if t in ORDER_VALUE_OPTIONS:
            i += 2
        elif t.startswith("-"):
            i += 1
        else:
            return i
    return None


def _flag(argv: list[str], after: int, flag: str) -> int | None:
    """The place of `flag`, spelled whole, after the command's name and before a bare `--`."""
    for i in range(after + 1, len(argv)):
        if argv[i] == "--":
            return None
        if argv[i] == flag:
            return i
    return None


def _renamed(argv: list[str], name: int, old: str, drop: list[int]) -> list[str]:
    return [old if i == name else t for i, t in enumerate(argv) if i not in drop]


def _triage(argv: list[str], name: int) -> list[str]:
    rest = argv[name + 1 :]
    if any(t.split("=", 1)[0] in TRIAGE_CHOICES for t in rest):
        return argv  # the parser refuses two choices of the group
    found = {f: _flag(argv, name, f) for f in ("--abandon", "--restore")}
    if (found["--abandon"] is None) == (found["--restore"] is None):
        return argv
    old = "abandon" if found["--abandon"] is not None else "restore"
    return _renamed(argv, name, old, [found[f"--{old}"]])  # type: ignore[list-item]


def _msg(argv: list[str], name: int) -> list[str]:
    for i in range(name + 1, len(argv)):
        t = argv[i]
        if t == "--":
            return argv
        if t.startswith("--read="):
            return _renamed(argv, name, "inbox", [])
        if t == "--read":
            value = i + 1 < len(argv) and not argv[i + 1].startswith("-")
            return _renamed(argv, name, "inbox", [] if value else [i])
    return argv


def _folded(argv: list[str], name: int) -> list[str]:
    """A new spelling (`FOLDS`, but `board`'s) rewritten to its old command's argv."""
    cmd = argv[name]
    if cmd == "triage":
        return _triage(argv, name)
    if cmd == "msg":
        return _msg(argv, name)
    if cmd == "handoff" and (at := _flag(argv, name, "--log")) is not None:
        return _renamed(argv, name, "log", [at])
    if cmd in ("order", "journal"):
        at = _first_positional(argv, name)
        old = {"order": "park", "journal": "interests"}[cmd]
        if at is not None and argv[at] == old:
            return _renamed(argv, name, old, [at])
    return argv


def normalize(argv: list[str]) -> list[str]:
    """`argv` with the near-miss forms rewritten; any other argv, unchanged."""
    name, epoch = _epoch_before(argv)
    if name is None:
        return argv
    argv = _folded(argv, name)
    if epoch and argv[name] in EPOCH_COMMANDS:
        moved = [argv[i] for i in epoch]
        rest = [t for i, t in enumerate(argv) if i not in epoch]
        place = name - len(epoch) + 1
        argv = [*rest[:place], *moved, *rest[place:]]
        name -= len(epoch)
    if argv[name] == "phase":
        return _phase(argv, name)
    return argv
