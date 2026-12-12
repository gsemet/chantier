"""`roles.yaml` and `just roles` (`scripts/roles_check.py`): the shipped data and the hand-written
agent files of both hosts agree, the data has its frame, and each kind of mismatch is refused. The
shipped files are read at the head under test; a prepared copy holds only the mismatches."""

from __future__ import annotations

import argparse
import contextlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, SKILL, load_script
from test_plugin_files import ALL_ROLES, agent_file

from chantier.cli import _parser as chantier_parser
from chantier.cli import main as chantier_main
from chantier.core.errors import ChantierError
from chantier.roles_data import KINDS, WRITES, load_roles

CHECK = load_script("roles_check", PLUGIN_ROOT / "scripts" / "roles_check.py")
AGREE = "roles: 22 roles, 18 wrappers on 2 hosts agree"
STEERING = ("chief-of-staff", "griller", "foreman", "issue-griller")
ROLE_COUNT = 22
CLAUDE, COPILOT = "agents/coder.md", "com.github.copilot/agents/chantier-coder.agent.md"
DATA = "skills/chantier/roles.yaml"


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    code = CHECK.main(list(argv))
    return code, capsys.readouterr().out


def test_the_shipped_files_agree(capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(capsys, "--root", str(PLUGIN_ROOT)) == (0, AGREE + "\n")


def test_the_data_has_its_frame() -> None:
    roles = load_roles()
    assert len(roles) == ROLE_COUNT
    assert {r.name for r in roles} == {*ALL_ROLES, *STEERING}
    assert all(r.kind in KINDS and r.writes in WRITES for r in roles)
    for host in ("claude", "copilot"):
        named = {r.hosts[host].wrapper for r in roles} - {None}
        shipped = {agent_file(r, host).relative_to(PLUGIN_ROOT).as_posix() for r in ALL_ROLES}
        assert named == shipped
    assert {r.name for r in roles if r.first is None} == set(STEERING)


def _edit(root: Path, rel: str, old: str, new: str) -> None:
    path = root / rel
    text = path.read_bytes().decode("utf-8")
    assert old in text, (rel, old)
    path.write_bytes(text.replace(old, new, 1).encode("utf-8"))


def _prepared(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for rel in ("agents", "com.github.copilot/agents", "skills/chantier/references"):
        shutil.copytree(PLUGIN_ROOT / rel, root / rel)
    for rel in (DATA, "skills/chief-of-staff/SKILL.md", "skills/griller/SKILL.md"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PLUGIN_ROOT / rel, root / rel)
    return root


CASES = {
    "description": (
        (COPILOT, "Implements one round", "Implements a round"),
        "roles: coder (copilot): description differs from roles.yaml's",
    ),
    "tool": ((COPILOT, ', "search"]', "]"), "roles: coder (copilot): tools "),
    "body": ((COPILOT, "whole brief", "whole briefs"), "roles: coder (copilot): body differs"),
    "first": (
        (DATA, "'chantier coder for <cr>", "'chantier coder on <cr>"),
        "roles: coder (claude): description differs from roles.yaml's",
    ),
    "card-name": (
        (DATA, "card: coder.md\n", "card: debugger.md\n"),
        "roles: coder (claude): the body's card is `coder.md`, not `debugger.md`",
    ),
    "card-file": (
        (DATA, "card: coder.md\n", "card: coder-gone.md\n"),
        "roles: coder (data): card coder-gone.md: no such file",
    ),
    "reply-heading": (
        (DATA, "'coder.md#Coder'", "'coder.md#Coders'"),
        "roles: coder (data): reply coder.md#Coders: no heading `Coders`",
    ),
    "extra-wrapper": (None, "roles: extra (claude): agents/extra.md has no entry in roles.yaml"),
    "missing-wrapper": (None, f"roles: coder (copilot): no file {COPILOT}"),
    "kind": (
        (DATA, "kind: review-step", "kind: reviewer"),
        "roles: roles.yaml: role inspector: kind: 'reviewer' is not one of",
    ),
    "no-commands": (
        (DATA, "    commands: [take, round, note, phase, gate, push, ship, handback, ", "    x: ["),
        "roles: roles.yaml: role cr-driver: no field commands",
    ),
    "empty-commands": (
        (DATA, "    commands: [lease, host, help]", "    commands: []"),
        "roles: roles.yaml: role qa-driver: commands: a non-empty list of commands expected",
    ),
}
LOAD_ERRORS = ("kind", "no-commands", "empty-commands")  # one line: the data does not load


@pytest.mark.parametrize("case", list(CASES))
def test_a_prepared_mismatch_is_refused(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, case: str
) -> None:
    root = _prepared(tmp_path)
    change, expected = CASES[case]
    if change:
        _edit(root, *change)
    elif case == "extra-wrapper":
        shutil.copyfile(root / CLAUDE, root / "agents" / "extra.md")
    else:
        (root / COPILOT).unlink()
    code, out = _run(capsys, "--root", str(root))
    assert code == 1 and expected in out, out
    assert re.search(r"^roles: \d+ problem\(s\)$", out, re.M) or case in LOAD_ERRORS, out


def _tracked() -> dict[str, bytes]:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "agents", "com.github.copilot/agents", "skills/chantier"],
        cwd=PLUGIN_ROOT,
        capture_output=True,
        check=True,
    )
    names = [n for n in listed.stdout.decode("utf-8").split("\0") if n]
    return {n: (PLUGIN_ROOT / n).read_bytes() for n in names if (PLUGIN_ROOT / n).is_file()}


def test_write_prints_each_committed_wrapper_and_writes_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = _tracked()
    assert _run(capsys, "--write", "coder")[0] == 0
    for role in ALL_ROLES:
        for host in ("claude", "copilot"):
            path = agent_file(role, host)
            code, out = _run(capsys, "--write", role, "--host", host)
            committed = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
            head = f"=== {path.relative_to(PLUGIN_ROOT).as_posix()}\n"
            assert code == 0 and out == head + committed, (role, host)
    assert _tracked() == before
    assert _run(capsys, "--write", "foreman") == (1, "foreman has no wrapper\n")


def test_no_cli_command_is_named_roles(capsys: pytest.CaptureFixture[str]) -> None:
    with contextlib.suppress(SystemExit):
        chantier_main(["--help"])
    text = capsys.readouterr().out
    named = {ln.split()[0] for ln in text.splitlines() if ln.startswith("  ") and ln[2] != " "}
    assert "help" in named and "roles" not in named
    assert (SKILL / "roles.yaml").is_file()


def _parsers() -> dict[str, argparse.ArgumentParser]:
    """Every command's parser by its spelling: `board serve` and the other actions included."""

    def subs(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
        found = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
        return dict(found[0].choices) if found else {}

    root = subs(chantier_parser())
    return root | {f"board {a}": p for a, p in subs(root["board"]).items()}


def test_each_role_lists_commands_the_cli_takes() -> None:
    parsers = _parsers()
    for role in load_roles():
        assert role.commands, role.name
        for entry in role.commands:
            words = entry.split()
            name = " ".join(words[:2]) if words[0] == "board" else words[0]
            assert name in parsers and name != "board", (role.name, entry)
            taken = {o for a in parsers[name]._actions for o in a.option_strings}
            for option in (w for w in words if w.startswith("--")):
                assert option in taken, (role.name, entry, option)


# A card's `$CHANTIER <old>` is listed by its new spelling.
NEW_SPELLING = {
    "abandon": "triage",
    "restore": "triage",
    "park": "order",
    "inbox": "msg --read",
    "interests": "journal interests",
    "log": "handoff --log",
    **{n: f"board {n}" for n in ("serve", "webui", "live", "login", "logout", "watch")},
}


def test_each_command_a_role_card_runs_is_in_its_list() -> None:
    for role in load_roles():
        card = (SKILL / "references" / role.card).read_text(encoding="utf-8")
        for name in sorted(set(re.findall(r"\$CHANTIER ([a-z][a-z-]*)", card))):
            spelled = NEW_SPELLING.get(name, name)
            assert spelled in role.commands or spelled.split()[0] in role.commands, (
                role.name,
                name,
            )


def test_only_the_cr_release_and_stack_drivers_are_orchestration() -> None:
    assert {r.name for r in load_roles() if r.orchestration} == {
        "cr-driver",
        "pruning-driver",
        "release-driver",
        "stack-driver",
    }


def test_the_pruning_driver_is_a_cr_folder_driver_with_its_card() -> None:
    role = next(r for r in load_roles() if r.name == "pruning-driver")
    assert (role.kind, role.orchestration, role.writes) == ("driver", True, "cr-folder")
    assert role.card == "pruning-driver.md"
    assert role.hosts["claude"].wrapper == "agents/pruning-driver.md"
    assert role.hosts["copilot"].wrapper == (
        "com.github.copilot/agents/chantier-pruning-driver.agent.md"
    )


@pytest.mark.parametrize(
    ("kind", "value", "problem"),
    [
        ("worker", "true", "only a role of kind driver"),
        ("driver", "yes please", "true or false expected"),
    ],
)
def test_orchestration_is_a_boolean_on_a_driver_only(
    tmp_path: Path, kind: str, value: str, problem: str
) -> None:
    text = (SKILL / "roles.yaml").read_text(encoding="utf-8")
    first = text.index("  - name: ")
    end = text.index("  - name: ", first + 1)
    block = text[first:end].replace("kind: driver", f"kind: {kind}", 1)
    block = block.replace("orchestration: true", f"orchestration: {value}") + (
        f"    orchestration: {value}\n" if "orchestration:" not in block else ""
    )
    path = tmp_path / "roles.yaml"
    path.write_text(text[:first] + block + text[end:], encoding="utf-8")
    with pytest.raises(ChantierError, match=problem):
        load_roles(path)
