"""What `ship` says of a move before and after the first verdict, from the state `phase rebase`
and `ship` record, in-process on a prepared repository."""

# ruff: noqa: F811 - the `stack` fixture of test_carry_ship, imported by its name
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from conftest import Chantier, sh
from test_carry_ship import PR, events, judge, remote, stack  # noqa: F401
from test_gate_carry import commit, git_at

F_LINES = [f"line {i}" for i in range(1, 31)]


def _f(*edits: tuple[int, str]) -> str:
    lines = list(F_LINES)
    for at, new in edits:
        lines[at - 1] = new
    return "\n".join(lines) + "\n"


def _context_move(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],
    *,
    phase: bool,
    ships: int = 0,
    between: Callable[[dict[str, Any]], object] | None = None,
) -> tuple[Path, Chantier, dict[str, Any], Path]:
    """B commits a change of line 20 of f.txt; main then changes line 18 and B is rebased onto it
    (a move that leaves B's own change as it was). `phase`: `phase rebase` ran before the move;
    `ships`: `ship` ran once before the move; `between` runs on B just before it."""
    repo, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    main = commit(repo, "f.txt", _f(), "f")
    remote(repo, "main", main)
    git_at(wb, "rebase", "-q", main)
    commit(wb, "f.txt", _f((20, "CR twenty")), "B")
    if ships:
        assert chantier("ship", b["id"], PR)[0] == 0
    if phase:
        assert chantier("phase", b["id"], "rebase")[0] == 0
    if between:
        between(b)
    moved = commit(repo, "f.txt", _f((18, "BASE eighteen")), "base")
    remote(repo, "main", moved)
    git_at(wb, "rebase", "-q", moved)
    return repo, chantier, b, wb


def _ship_lines(chantier: Chantier, b: dict[str, Any]) -> list[str]:
    code, out, err = chantier("ship", b["id"], PR)
    assert code == 0, err
    return out


@pytest.mark.parametrize(
    ("phase", "ships", "said"),
    [
        (True, 0, "no new inspector is owed (clean move); the first verifier still is"),
        (False, 1, "no new inspector is owed (clean move); the first verifier still is"),
        (False, 0, "not proved clean; a delta inspection is owed"),
    ],
)
def test_a_move_before_the_first_verdict_is_compared_with_the_recorded_state(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],
    phase: bool,
    ships: int,
    said: str,
) -> None:
    repo, chantier, b, _ = _context_move(stack, phase=phase, ships=ships)
    out = _ship_lines(chantier, b)
    assert any(said in ln for ln in out), out
    recorded = events(repo, "ship")[-1]
    assert recorded["base_sha"] == sh("git", "rev-parse", "origin/main", cwd=repo)
    if phase:  # the state `phase rebase` recorded: the committed head and its base
        seen = [e for e in events(repo, "phase") if e["phase"] == "rebase"][-1]
        assert seen["head"] != recorded["head"] and seen["base_sha"] != recorded["base_sha"]


def test_a_clean_move_after_a_verdict_owes_no_inspector_and_no_verifier(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],
) -> None:
    repo, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    main = commit(repo, "f.txt", _f(), "f")
    remote(repo, "main", main)
    git_at(wb, "rebase", "-q", main)
    judge(repo, b, commit(wb, "f.txt", _f((20, "CR twenty")), "B"), main)
    moved = commit(repo, "f.txt", _f((18, "BASE eighteen")), "base")
    remote(repo, "main", moved)
    git_at(wb, "rebase", "-q", moved)
    out = _ship_lines(chantier, b)
    assert any(ln.startswith("carried: verdict from ") for ln in out), out  # the gate's is not
    assert "no new inspector and no new verifier is owed (clean move)" in out
    assert not any("off: no state" in ln for ln in out), out
