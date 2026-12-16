"""The new spellings of six old commands (`near_misses.FOLDS`): each parses, after `normalize`,
to its old command's handler and arguments, `cmd` included; each old name still runs; the
Board's six commands never run through a profile or the server, and their old names are refused;
`chantier --help` prints every command in one of its six groups, then the old names."""

from __future__ import annotations

import argparse
import inspect
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_leases import Cli

from chantier import cli as cli_module
from chantier.board import cli_run
from chantier.clients import remote
from chantier.commands.registry import GROUPS, OLD_NAMES
from chantier.core import remote_wire
from chantier.near_misses import FOLDS, normalize

PAIRS = {
    "abandon": ("abandon 1-inbox/x", "triage 1-inbox/x --abandon"),
    "restore": ("restore 6-trash/x --slug y", "triage 6-trash/x --restore --slug y"),
    "park": ("park CR-1 --wait approval --note n", "order park CR-1 --wait approval --note n"),
    "inbox": ("inbox", "msg --read"),
    "inbox --read": ("inbox --read all", "msg --read all"),
    "interests": ("interests --kind pr --json", "journal interests --kind pr --json"),
    "log": ("log CR-1 --lease 2", "handoff CR-1 --log --lease 2"),
    "park --epoch": ("--epoch 3 park CR-1", "--epoch 3 order park CR-1"),
    "inbox --epoch": ("--epoch 3 inbox", "--epoch 3 msg --read"),
}
SERVER = ("board", "web", "live", "login", "logout", "watch")
GONE = ("serve", "webui")


def _parsed(line: str) -> tuple[str, dict[str, Any]]:
    """The handler's `module:function` and every other value the real parser gives."""
    found = vars(cli_module._parser().parse_args(normalize(line.split())))
    return inspect.getclosurevars(found.pop("fn")).nonlocals["path"], found


@pytest.mark.parametrize("pair", list(PAIRS))
def test_a_new_spelling_parses_as_its_old_name(pair: str) -> None:
    old, new = PAIRS[pair]
    assert _parsed(new) == _parsed(old)
    assert _parsed(new)[1]["cmd"] == pair.split(maxsplit=1)[0]


def test_every_fold_is_tested_and_the_table_names_six() -> None:
    assert len(FOLDS) == 6  # noqa: PLR2004 - the specification's table
    assert {old.split()[0] for old, _ in FOLDS} == {p.split()[0] for p in PAIRS}


def _subs(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    found = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    return dict(found[0].choices) if found else {}


def test_each_help_names_the_other_spelling_last() -> None:
    root = _subs(cli_module._parser())
    host = {"abandon": "triage", "restore": "triage", "park": "order", "inbox": "msg"}
    host |= {"interests": "journal", "log": "handoff"}
    for old, new in FOLDS:
        name = old.split()[0]
        assert (root[name].epilog or "").endswith(f"`{new}`: the new spelling of `{old}`"), name
        new_help = root[host[name]].epilog or ""
        assert f"`{old}`: the old name of `{new}`, still accepted" in new_help, name


def test_a_spelling_mixed_with_another_choice_is_refused_by_the_parser(
    chantier: Cli,
) -> None:
    for argv in (
        ["triage", "x", "--abandon", "--priority", "P1"],
        ["triage", "x", "--abandon", "--restore"],
        ["triage", "x", "--aband"],  # abbreviated: never read as triage
        ["handoff", "CR-1", "--lo"],
    ):
        with pytest.raises(SystemExit) as refused:
            chantier.bare(*argv)
        assert refused.value.code == 2, argv  # noqa: PLR2004 - argparse's usage exit


def test_old_and_new_names_run_alike(repo: Path, chantier: Cli) -> None:
    filed = [chantier("file", t)[1][0].removeprefix("filed ").split(";")[0] for t in ("a", "b")]
    code, out, _ = chantier("abandon", filed[0])
    assert code == 0 and out[0].startswith("abandoned ")
    code, new_out, _ = chantier("triage", filed[1], "--abandon")
    assert code == 0 and new_out[0].startswith("abandoned ")
    trashed = [line.removeprefix("abandoned ") for line in (out[0], new_out[0])]
    assert chantier("restore", trashed[0])[0] == 0
    assert chantier("triage", trashed[1], "--restore", "--slug", "b-again")[0] == 0
    assert (Path(filed[1]).parent / "b-again").is_dir() or (repo / filed[1]).parent.joinpath(
        "b-again"
    ).is_dir()
    for old, new in (
        (["interests", "--json"], ["journal", "interests", "--json"]),
        (["inbox", "--epoch", "1"], ["msg", "--read", "--epoch", "1"]),
        (["park", "CR-1", "--epoch", "1"], ["order", "park", "CR-1", "--epoch", "1"]),
        (["log", "CR-1"], ["handoff", "CR-1", "--log"]),
    ):
        assert chantier.bare(*new) == chantier.bare(*old), old


@pytest.mark.parametrize("name", SERVER)
def test_the_boards_six_answer_help_and_never_run_through_a_profile_or_the_server(
    name: str, chantier: Cli, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as shown:
        chantier.bare(name, "--help")
    assert shown.value.code == 0
    assert f"usage: chantier {name}" in capsys.readouterr().out
    ns = cli_module._parser().parse_args(normalize([name]))
    assert ns.cmd == name and name in remote_wire.NEVER_REMOTE
    assert remote.forward(ns, [name], cli_module._parser()) is None
    a = SimpleNamespace(argv=[name], env={}, project=None, stdin=None)
    assert cli_run.judge(a) == (name, f"cli.run: {name} does not run through the server")


@pytest.mark.parametrize(
    "argv",
    [
        ["serve"],
        ["webui"],
        ["board", "serve"],
        ["board", "webui"],
        ["board", "live"],
        ["board", "watch"],
        ["board", "login"],
    ],
)
def test_the_old_commands_and_the_board_group_are_refused(chantier: Cli, argv: list[str]) -> None:
    with pytest.raises(SystemExit) as refused:
        chantier.bare(*argv)
    assert refused.value.code == 2  # noqa: PLR2004 - argparse's usage exit


def _help(capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit):
        cli_module.main(["--help"])
    return capsys.readouterr().out


def test_every_command_is_in_one_group_or_among_the_old_names(
    capsys: pytest.CaptureFixture[str],
) -> None:
    grouped = [name for _, names in GROUPS for name in names]
    old = [o.split()[0] for o, _ in FOLDS]
    assert sorted(grouped + old) == sorted(set(grouped + old))
    assert set(grouped + old) == set(_subs(cli_module._parser()))
    text = _help(capsys)
    titles = [line[:-1] for line in text.splitlines() if re.fullmatch(r"[a-z ,]+:", line)]
    assert titles[-7:] == [*(t for t, _ in GROUPS), OLD_NAMES]
    assert "usage: chantier" in text and "<command>" in text and "{" not in text.split("\n\n")[0]
    for name in (n for _, names in GROUPS for n in names):
        assert re.search(rf"^  {re.escape(name)} ", text, re.M), name
    for o, n in FOLDS:
        assert re.search(rf"^  {re.escape(o)} *  = {re.escape(n)}$", text, re.M), o
