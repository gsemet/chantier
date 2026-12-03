"""The eval audit's readers (`evals/kit/audit.py`): a T3 Code task's key, J5's stack-merge chain
and J1's brief line (CR-557); the Foreman's claim call, found when typed with the bare id."""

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
