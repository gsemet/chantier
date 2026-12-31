"""Command shapes stay fixed: the parser against a table of every command and subcommand.

A line holds the arguments in order, then the options. An argument is its name, its count (`?`,
`*`, `+`; none: exactly one) and its choices `{a,b}`. An option is its flag, `=` when it takes a
value, then count and choices. `!` marks a required option or subcommand.

The test fails when a command, argument, choice or option of the table is gone, renamed,
reordered or newly required; a new option or choice passes; a new command prints the line to add.
No command, argument or option is renamed, and no old form is removed: change a line of the table
only on the user's word to break a form.
"""

from __future__ import annotations

import argparse
import re
from typing import NamedTuple

import pytest

from chantier.cli import _parser

TABLE = """
chantier: --version --project= --profile= --skill= <sub>!
preflight: --project= --profile= --skill= --direct --mode={parallel,series,stack} --autonomous-releases= --grant-fixes
init: --project= --profile= --skill= --remote=
migrate: --project= --profile= --skill= --yes
file: --project= --profile= --skill= item --title= --slug= --unpublished
triage: --project= --profile= --skill= item --priority={P1,P2,P3,P4} --ready --inbox --running-batch --done --abandon --restore --note= --unpublished
abandon: --project= --profile= --skill= item
restore: --project= --profile= --skill= item --slug=
open: --project= --profile= --skill= items* --slots= --budget= --mode={parallel,series,stack} --delivery={continuous-stack,final} --release= --autonomous-releases= --grant-fixes --direct --default-branch= --remote=
order: --project= --profile= --skill= --batch= --epoch= kind cr? --note= --add= --remove= --fix-for= --unreachable --follow-up= --release --environment=
park: --project= --profile= --skill= --batch= --epoch= cr --wait= --note=
foreman: --project= --profile= --skill= --batch= --epoch= action{set,get,transcript} value?
seat: --project= --profile= --skill= action?{get,take,leave} session? --env= --title= --link= --over=
board: --project= --profile= --skill= --host= --port= --seat= --clock= --ui= --new-key --stop-idle --seatless --forge-always --restart
web: --project= --profile= --skill=
live: --project= --profile= --skill= --url= --only= --transport={auto,ws,http} --once
status: --project= --profile= --skill= --batch= --epoch= cr? --notes --refresh --since= --stop-heartbeat
asks: --project= --profile= --skill= --batch= --epoch= text* --read= --outside-stack=
agents: --project= --profile= --skill= --batch= --epoch= action{set} cr agent --reclaim
brief: --project= --profile= --skill= --batch= --epoch= role unit? --lease= --hold=? --note= --cards= --offered= --provider= --pass={normal,matrix,description,image} --image= --kind={stack,batch,asked} --crs= --commit= --record-cr= --points=
take: --project= --profile= --skill= --batch= --epoch= cr --note= --reclaim --environment= --why= --later
round: --project= --profile= --skill= --batch= cr --note= --lease=
handback: --project= --profile= --skill= --batch= cr result{ready,blocked} note* --no-gate= --no-pr --lease= --wait=
note: --project= --profile= --skill= --batch= --epoch= cr text* --draft= --lease=
phase: --project= --profile= --skill= --batch= cr phase{investigator,study,coder,inspector,review,debugger,conflict-resolver,rebase,gate,pr,ci,verifier,release} detail* --note= --hold=? --lease=
log: --project= --profile= --skill= --batch= --epoch= cr --lease=
lease: --project= --profile= --skill= --batch= unit --lease= rest...
wait: --project= --profile= --skill= --batch= --epoch= cr? action?{add,clear} args* --ref= --link= --note= --lease=
access: --project= --profile= --skill= --batch= --epoch= action_or_cr? cr? --lease=
next: --project= --profile= --skill= --batch= --epoch= cr? --lease=
msg: --project= --profile= --skill= --batch= target{steering} kind{anomaly,blocked,note} text+ --cr=! --lease= --read=?
inbox: --project= --profile= --skill= --batch= --epoch= --read=
judge: --project= --profile= --skill= --batch= --epoch= cr --local-gate --record=?
conflicts: --project= --profile= --skill= --batch= --epoch= cr
host: --project= --profile= --skill= --batch= capability?
rules: --project= --profile= --skill= --batch= --lease=
playbook: --project= --profile= --skill= --batch= --host={claude,copilot} --offered= --provider= --context
models: --project= --profile= --skill= words* --host={claude,copilot,t3code} --escalation --reset --surface
environments: --project= --profile= --skill= --batch=
help: --project= --profile= --skill= topic* --batch= --for= --host={claude,copilot,t3code}
handoff: --project= --profile= --skill= --batch= --epoch= cr --lease= --log
gate: --project= --profile= --skill= --batch= --epoch= cr name* --stop --first --resend --lease= --step={begin,queued,running,end}
verdict: --project= --profile= --skill= --batch= cr result+ --lease=
ship: --project= --profile= --skill= --batch= cr pr --hold=? --conflict --lease=
push: --project= --profile= --skill= --batch= cr --unit= --lease= --step={begin,end}
stack: --project= --profile= --skill= --batch= crs* --out-of-draft --draft --lease=
forge-stack: --project= --profile= --skill= --batch= action{create,show,rebuild,unstack} --stack= --lease=
release: --project= --profile= --skill= --batch= action{start,go,published} cr --note= --lease=
cancel: --project= --profile= --skill= --batch= --epoch= cr
login: --profile= --skill= link? --project= --environment= --no-default
logout: --project= --profile= --skill=
pause: --project= --profile= --skill= --batch= --epoch=
close: --project= --profile= --skill= --batch= --yes --stopped= --unpriced
retro: --project= --profile= --skill= --batch= --epoch= action{draft} --since= --write
cost: --project= --profile= --skill= --batch= --by={role,cr} --explain --summary
summary: --project= --profile= --skill= <sub>!
summary lint: --project= --skill= folders*
summary set: --project= --skill= folder --title= --summary= --unchanged --tracker={github,gitlab,jira} --unpublished
summary label: --project= --skill= folders+ --add= --remove=
summary group: --project= --skill= folders+ --name= --clear
interests: --project= --profile= --skill= --kind={pr,issue} --json
issues: --project= --profile= --skill= action?{on,off,assign,claim,release,budget,sync} target* --create-label --over --raise --posted=? --spend
journal: --project= --profile= --skill= <sub>!
journal add: --project= --skill= type --json=!
journal interests: --project= --profile= --skill= --kind={pr,issue} --json
sync: --project= --profile= --skill= action?{now}
validate: --project= --profile= --skill=
watch: --project= --profile= --skill= --after= --for= --once --stream --no-seat
surface: --project= --profile= --skill= action{read}
"""  # noqa: E501

TOKEN = re.compile(
    r"(?P<name>[^={?*+!.]+)(?P<value>=?)(?P<count>\?|\*|\+|\.\.\.)?(?:\{(?P<choices>[^}]*)\})?"
    r"(?P<required>!?)"
)


class Arg(NamedTuple):
    name: str
    value: str
    times: str
    choices: frozenset[str]
    required: str


def _args(line: str) -> list[Arg]:
    found = []
    for token in line.split():
        m = TOKEN.fullmatch(token)
        assert m, token
        choices = frozenset((m["choices"] or "").split(",")) - {""}
        found.append(Arg(m["name"], m["value"], m["count"] or "", choices, m["required"]))
    return found


def _lines(table: str) -> dict[str, str]:
    return dict(line.split(": ", 1) for line in table.strip().splitlines())


def _token(a: argparse.Action, name: str) -> str:
    value = "=" if a.option_strings and a.nargs != 0 else ""
    count = "" if a.nargs in (None, 0) else str(a.nargs)
    choices = "{" + ",".join(map(str, a.choices)) + "}" if a.choices else ""
    required = "!" if a.option_strings and a.required else ""
    return f"{name}{value}{count}{choices}{required}"


def _walk(path: str, parser: argparse.ArgumentParser) -> dict[str, str]:
    """A parser's line, then its subcommands'."""
    tokens: list[str] = []
    below: dict[str, str] = {}
    for a in parser._actions:
        if isinstance(a, argparse._HelpAction):
            continue
        if isinstance(a, argparse._SubParsersAction):
            tokens.append("<sub>" + ("!" if a.required else ""))
            for name, sub in a.choices.items():
                below.update(_walk(f"{path} {name}".strip(), sub))
            continue
        tokens += [_token(a, name) for name in a.option_strings or [a.dest]]
    return {path or "chantier": " ".join(tokens), **below}


def _argument_gaps(table: list[Arg], found: list[Arg]) -> list[str]:
    """Arguments are matched by their place; only an optional one may follow the table's."""
    gaps = []
    for i, was in enumerate(table):
        if i >= len(found):
            gaps.append(f"argument {was.name} is gone")
            continue
        now = found[i]
        if now.name != was.name:
            gaps.append(f"argument {was.name} is renamed or reordered: now {now.name}")
            continue
        if (now.times, now.required) != (was.times, was.required):
            gaps.append(f"argument {was.name}: count or required changed to {now.times or 1}")
        gaps += _choice_gaps(was, now)
    gaps += [
        f"argument {now.name} is newly required"
        for now in found[len(table) :]
        if now.times not in ("?", "*")
    ]
    return gaps


def _choice_gaps(was: Arg, now: Arg) -> list[str]:
    if not was.choices:
        return [f"{was.name} is newly limited to choices"] if now.choices else []
    gone = sorted(was.choices - now.choices) if now.choices else []
    return [f"{was.name}: choice {c} is gone" for c in gone]


def _option_gaps(table: dict[str, Arg], found: dict[str, Arg]) -> list[str]:
    gaps = []
    for name, was in table.items():
        now = found.get(name)
        if now is None:
            gaps.append(f"option {name} is gone")
            continue
        if (now.value, now.times) != (was.value, was.times):
            gaps.append(f"option {name} no longer takes its value the same way")
        if now.required and not was.required:
            gaps.append(f"option {name} is newly required")
        gaps += _choice_gaps(was, now)
    gaps += [
        f"option {name} is new and required"
        for name, now in found.items()
        if name not in table and now.required
    ]
    return gaps


def differences(table: dict[str, str], found: dict[str, str]) -> list[str]:
    """What breaks a form of the table, and each command the table has no line for."""
    gaps = [f"`{path}` is gone" for path in table if path not in found]
    for path, line in found.items():
        if path not in table:
            gaps.append(f"`{path}` has no line in TABLE, add: {path}: {line}")
            continue
        was, now = _args(table[path]), _args(line)
        flags = [{a.name: a for a in x if a.name.startswith("-")} for x in (was, now)]
        words = [[a for a in x if not a.name.startswith("-")] for x in (was, now)]
        said = [*_argument_gaps(words[0], words[1]), *_option_gaps(flags[0], flags[1])]
        gaps += [f"`{path}`: {gap}" for gap in said]
    return gaps


def test_the_parser_keeps_every_shape_of_the_table() -> None:
    assert differences(_lines(TABLE), _walk("", _parser())) == []


@pytest.mark.parametrize(
    ("path", "old", "new", "said"),
    [
        # the table holds what the parser lacks: a removed option or choice
        ("push", " --unit=", " --unit= --force", "`push`: option --force is gone"),
        ("handback", "{ready,blocked}", "{ready,blocked,done}", "choice done is gone"),
        ("ship", " cr pr ", " cr link ", "`ship`: argument link is renamed or reordered: now pr"),
        ("ship", " cr pr ", " pr cr ", "argument pr is renamed or reordered: now cr"),
        # the table holds it optional: newly required
        ("round", " cr ", " cr? ", "`round`: argument cr: count or required changed to 1"),
        ("msg", "--cr=!", "--cr=", "`msg`: option --cr is newly required"),
        ("push", "", "", ""),
        # what is new passes
        ("push", " --unit=", "", ""),
        ("handback", "{ready,blocked}", "{ready}", ""),
    ],
    ids=[
        "option",
        "choice",
        "renamed",
        "reordered",
        "positional",
        "required",
        "same",
        "new-option",
        "new-choice",
    ],
)
def test_an_altered_copy_of_the_table_says_the_difference(
    path: str, old: str, new: str, said: str
) -> None:
    table = _lines(TABLE)
    altered = dict(table)
    if path in altered:
        assert old in altered[path]
        altered[path] = altered[path].replace(old, new)
    found = differences(altered, _walk("", _parser()))
    assert found == [] if not said else len(found) >= 1 and any(said in x for x in found), found


def test_a_command_without_a_line_prints_the_line_to_add() -> None:
    table = _lines(TABLE)
    line = table.pop("push")
    assert differences(table, _walk("", _parser())) == [
        f"`push` has no line in TABLE, add: push: {line}"
    ]
