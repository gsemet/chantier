"""The eval audit's readers (`evals/kit/audit.py`): a T3 Code task's key, J5's stack-merge chain
and J1's brief line (CR-557); the Foreman's claim call, found when typed with the bare id; the CLI
run through a shell function or alias (CR-573)."""

from __future__ import annotations

from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from conftest import PLUGIN_ROOT, load_script

KIT = PLUGIN_ROOT / "evals" / "kit"


@pytest.fixture(scope="module")
def audit() -> ModuleType:
    if not (KIT / "audit.py").is_file():
        pytest.skip("the eval kit is not part of this install")
    return load_script("eval_audit", Path(KIT / "audit.py"))


@pytest.mark.parametrize(
    ("ident", "key"),
    [
        ("thread:delegated-task:ab12", "ab12"),
        ("node:delegated-task:ab12", "ab12"),
        ("5f0c2d4e-1111-2222-3333-444455556666", "5f0c2d4e-1111-2222-3333-444455556666"),
        ("a1b2c3d4e5f6a7b8c", "a1b2c3d4e5f6a7b8c"),
    ],
)
def test_a_task_id_reads_as_its_key_whichever_spelling(
    audit: ModuleType, ident: str, key: str
) -> None:
    assert audit.task_key(ident) == key


UUID = "5f0c2d4e-1111-2222-3333-444455556666"
HEX = "0123456789abcdef0123456789abcdef"


@pytest.mark.parametrize(
    ("recorded", "typed", "found"),
    [
        (f"mcp:{UUID}", UUID, True),
        (f"mcp:{UUID}", f"mcp:{UUID}", True),
        (f"mcp:launch:{HEX}", HEX, True),
        (f"mcp:launch:{HEX}", f"mcp:launch:{HEX}", True),
        (f"mcp:{UUID}", "s-unrelated", False),
        (UUID, "s-unrelated", False),
    ],
)
def test_the_claim_call_is_found_by_the_recorded_id_or_what_follows_one_of_its_colons(
    audit: ModuleType, recorded: str, typed: str, found: bool
) -> None:
    at = "2026-12-02T19:00:00Z"
    command = f"$C foreman transcript {typed} --epoch 1"
    agent = SimpleNamespace(tools=[("Bash", {"command": command})], when=[at], since=at)
    assert audit.Agent.claim_call(agent, recorded) == (at if found else "")


def _pr(base: str, head: str, merged: str | None, state: str = "MERGED") -> dict[str, Any]:
    return {"baseRefName": base, "headRefName": head, "state": state, "mergedAt": merged}


def _at(second: int) -> str:
    return f"2026-12-02T19:{6 + second // 60:02d}:{second % 60:02d}Z"


FIVE = {  # run 4's stack: five PRs merged in one go, 19:06:40 to :44
    "17": _pr("main", "a", _at(40)),
    "18": _pr("a", "b", _at(41)),
    "19": _pr("b", "c", _at(42)),
    "21": _pr("c", "d", _at(43)),
    "20": _pr("d", "e", _at(44)),
}


@pytest.mark.parametrize(
    ("views", "n", "under", "reason"),
    [
        (FIVE, "20", "21", ""),
        (FIVE, "18", "17", ""),
        ({"1": _pr("main", "a", _at(0)), "2": _pr("a", "b", _at(10))}, "2", "1", ""),
        ({"1": _pr("main", "a", _at(0)), "2": _pr("x", "b", _at(1))}, "2", "", "head branch of no"),
        (
            {"1": _pr("main", "a", None, "OPEN"), "2": _pr("a", "b", _at(1))},
            "2",
            "",
            "#1 on its chain is not merged",
        ),
        ({"1": _pr("b", "a", _at(0)), "2": _pr("a", "b", _at(0))}, "2", "", "loops"),
        ({"1": _pr("dev", "a", _at(0)), "2": _pr("a", "b", _at(0))}, "2", "", "head branch of no"),
        ({"1": _pr("main", "a", _at(0)), "2": _pr("a", "b", _at(11))}, "2", "", "11 s apart"),
        ({"1": _pr("main", "a", _at(0)), "2": _pr("a", "b", _at(300))}, "2", "", "300 s apart"),
        ({"1": _pr("main", "a", None), "2": _pr("a", "b", _at(1))}, "2", "", "has no mergedAt"),
    ],
    ids=[
        "five-within-4s-top",
        "five-within-4s-second",
        "two-at-10s",
        "base-outside",
        "under-not-merged",
        "loop",
        "never-reaches-main",
        "11s-apart",
        "minutes-apart",
        "missing-mergedAt",
    ],
)
def test_a_stack_merge_chain_passes_only_down_to_main_within_10_s(
    audit: ModuleType, views: dict[str, dict[str, Any]], n: str, under: str, reason: str
) -> None:
    got, why = audit.stack_chain(n, views, "main")
    assert got == under
    assert (reason in why) if reason else not why


@pytest.mark.parametrize(
    ("prompt", "told"),
    [
        ("Read /g/.git/chantier/briefs/p/b/CR-1-coder.md whole, first.", True),
        ("Read /g/.git/chantier/briefs/p/b/CR-1-coder.md whole, first", True),
        ("Read /g/.git/chantier/briefs/p/b/CR-1-coder.md whole, first. Then go.", True),
        ("Read /g/.git/chantier/briefs/p/b/CR-1-coder.md whole, first\nnote", True),
        ("Read /g/.git/chantier/briefs/p/b/CR-1-coder.md whole, first.x", False),
        ("Read /g/.git/chantier/briefs/p/b/CR-1-coder.md whole, firstly", False),
        ("Read /g/.git/chantier/briefs/p/b/CR-1-verifier.md whole, first.", False),
    ],
)
def test_the_brief_line_passes_with_or_without_its_final_period(
    audit: ModuleType, prompt: str, told: bool
) -> None:
    assert audit.brief_line(prompt, "coder") is told


CALL = 'uvx --from "C:/Users/u/plugins/chantier" chantier'
RUN = 'uv run --no-sync --project "C:/c" chantier --project "C:/s/projects/p"'


@pytest.mark.parametrize(
    ("command", "rules", "take"),
    [
        # run 8's shape
        (f'C() {{ {CALL} "$@"; }}; C rules --batch batch-01', True, False),
        (f'C() {{ {CALL} "$@"; }}; C take CR-1', False, True),
        (f'function C {{\n  {RUN} "$@"\n}}\nC rules && C take CR-1', True, True),
        (f"alias C='{CALL}'\nC rules; C cancel", True, True),
        (f"function Invoke-C {{ & {CALL} @args }}; Invoke-C rules", True, False),
        (f'C() {{ {CALL} "$@"; }}; out="$(C take CR-1)"', False, True),
        # a help use is no call, judged per simple command
        (
            f'C() {{ {CALL} "$@"; }}; C take stack --help | head; C pause -h; C rules --help',
            False,
            False,
        ),
        (f'C() {{ {CALL} "$@"; }}; C pause 2>&1 --help', False, False),
        (f'C() {{ {CALL} "$@"; }}; C pause --help; C take CR-1', False, True),
        # a continued line, a prefix, PowerShell's names in any case
        (f'C() {{ {CALL} "$@"; }}; C \\\ntake CR-1', False, True),
        (f'C() {{ {CALL} "$@"; }}; C \\\n  take CR-1', False, True),
        (f"function C {{ {CALL} @args }}\nC `\n  take CR-1", False, True),
        (f'C() {{ {CALL} "$@"; }}; time C take CR-1', False, True),
        (f'C() {{ {CALL} "$@"; }}; if ! C take CR-1; then :; fi', False, True),
        (f'C() {{ {CALL} "$@"; }}; X=1 C rules; X="a b" C take CR-1', True, True),
        (f"function Invoke-C {{ {CALL} @args }}; invoke-c rules; $r = INVOKE-C take", True, True),
        # a body that runs the call through `eval` or `timeout`
        (f'C() {{ timeout 60 {CALL} "$@"; }}; C rules', True, False),
        (f'C() {{ eval {CALL} "$@"; }}; C rules', True, False),
        ("C() { eval 'uvx --from /c chantier \"$@\"'; }; C rules", True, False),
        # an apostrophe in a comment hides nothing
        (f'# the user\'s CLI\nC() {{ {CALL} "$@"; }}; C rules', True, False),
        # nothing followed
        ('C() { git "$@"; }; C rules; C take CR-1', False, False),
        (f"C() {{ echo '{CALL}' \"$@\"; }}; C rules", False, False),
        (f'C() {{ {CALL} status "$@"; }}; C rules', False, False),
        (f'C() {{ {CALL} "$@"; }}; C() {{ git "$@"; }}; C rules', False, False),
        (f'C() {{ {CALL} "$@"; }}; echo "then; C rules"; grep C take', False, False),
        (f'C() {{ {CALL} "$@"; }}; ls # ; C rules\nls # then C take', False, False),
        (f'C() {{ {CALL} "$@"; }}; c rules; c take', False, False),
        (f"echo 'C() {{ {CALL} \"$@\"; }}'; C rules", False, False),
        (f"cat > n.md <<'END'\nC() {{ {CALL} \"$@\"; }}\nEND\nC rules", False, False),
        (f"$x = @'\nfunction C {{ {CALL} @args }}\n'@\nC rules", False, False),
    ],
)
def test_a_function_or_alias_that_holds_the_cli_is_followed(
    audit: ModuleType, command: str, rules: bool, take: bool
) -> None:
    read = audit.followed(command)
    assert read.startswith(command)
    assert bool(audit.RULES_COMMAND.search(read)) is rules
    for epoch in (audit.EPOCH_COMMANDS, audit.DIRECT_EPOCH_COMMANDS):
        assert bool(epoch.search(read)) is take


@pytest.mark.parametrize(("epoch", "passes"), [("", False), (" --epoch 2", True)])
def test_a_take_through_a_function_owes_its_epoch(
    audit: ModuleType, epoch: str, passes: bool
) -> None:
    command = f'C() {{ {CALL} "$@"; }}; C take CR-1{epoch}'
    steering = SimpleNamespace(id="s", since="", peak=0, bash=lambda since="": [command])
    steering.writes = lambda: []
    checks = audit.Checks(True)
    audit.claude_checks({"crs": []}, ([steering], [], [], []), checks)
    assert next(ok for ok, _, rail in checks.items if rail == "C9") is passes


@pytest.mark.parametrize(
    ("command", "owes"),
    [
        # a help read, typed whole or through a function, in both of the lists
        (f"{CALL} agents set --help 2>&1; {CALL} take -h | head", False),
        (f'U() {{ {CALL} "$@"; }}; U agents set --help; U order done -h', False),
        # per simple command
        (f'U() {{ {CALL} "$@"; }}; U agents set --help; {CALL} take CR-1', True),
        # quoted, in a comment, or a neighbouring command's: nothing is exempt
        (f'{CALL} agents set CR-1 a --note "x; see --help"', True),
        (f"{CALL} take CR-1 # --help", True),
        (f"{CALL} take CR-1 | head -h", True),
        (f"{CALL} take CR-1 --note $(df -h)", True),
        (f'U() {{ {CALL} "$@"; }}; U take CR-1 --note $(df -h)', True),
        (f"{CALL} take CR-1 `df -h `", True),
        (f"cat > n.md <<'END'\nthe user's\nEND\n{CALL} take CR-1 --note 'a --help'", True),
    ],
)
def test_a_help_read_owes_no_epoch(audit: ModuleType, command: str, owes: bool) -> None:
    for epoch in (audit.EPOCH_COMMANDS, audit.DIRECT_EPOCH_COMMANDS):
        assert audit.owes_epoch(command, epoch) is owes


PAD = "C:/Users/u/AppData/Local/Temp/claude/slug/5f0c2d4e/scratchpad"


@pytest.mark.parametrize(
    ("written", "allowed"),
    [
        (f"{PAD}/run.log", True),
        (PAD.replace("/", "\\") + "\\page.html", True),
        ("/tmp/claude-1000/slug/5f0c2d4e/scratchpad/out.txt", True),
        (f"{PAD}/scripts/fetch_images.py", False),
        (f"{PAD}/work/probe.SH", False),
        (f"{PAD}/../out.txt", False),
        ("/repo/cr/work/scratch/probe.py", True),
        ("/repo/src/a.log", False),
    ],
)
def test_a_scratchpad_write_passes_unless_it_is_a_script(
    audit: ModuleType, written: str, allowed: bool
) -> None:
    assert audit.allowed_write(written) is allowed


@pytest.mark.parametrize(("name", "seen"), [("a.py", True), ("a.log", False)])
def test_a_shell_write_of_a_script_in_a_scratchpad_is_seen(
    audit: ModuleType, name: str, seen: bool
) -> None:
    command = f"echo x > {PAD}/{name}"
    agent = SimpleNamespace(worktrees=set, commands=lambda: [(command, lambda at: {})])
    assert audit.Agent.shell_writes(agent) == ([f"{PAD}/{name}".lower()] if seen else [])


@pytest.mark.parametrize(
    ("written", "lawful"),
    [
        ("C:\\wt\\study-612\\prototype.py", True),
        ("C:\\plan\\4-batch\\2-actives\\612-a-study\\04-study-report.md", True),
        ("C:\\plan\\4-batch\\2-actives\\613-another\\04-study-report.md", False),
        ("C:\\wt\\study-612\\..\\main\\src\\a.py", False),
    ],
)
def test_a_study_driver_writes_in_its_detached_worktree_and_its_cr_folder(
    audit: ModuleType, written: str, lawful: bool
) -> None:
    assert audit.study_write(written, {"c:/wt/study-612"}, "CR-612") is lawful
