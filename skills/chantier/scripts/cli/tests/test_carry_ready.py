"""CR-640 at `handback ready`: a context-only move carries the verdict and owes the long gate,
`ship --conflict` voids the new path too, a description edited after its check is noted (never
refused). Real git, in-process, on a stack batch of two CRs."""

# ruff: noqa: F811 - the `stack` fixture of test_carry_ship, imported by its name
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Chantier, sh
from test_brief_once import brief_text, folder
from test_carry_moves import _f
from test_carry_ship import PR, events, judge, remote, stack  # noqa: F401
from test_gate_carry import commit, git_at

World = tuple[Path, Chantier, list[dict[str, Any]]]


def _judged_then_moved(stack: World) -> tuple[Path, Chantier, dict[str, Any], Path, str]:
    """B changes line 20 of f.txt and is judged there; main then changes line 18 and B is
    rebased onto it. Returns the repo, the CLI, B, its worktree and the judged head."""
    repo, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    main = commit(repo, "f.txt", _f(), "f")
    remote(repo, "main", main)
    git_at(wb, "rebase", "-q", main)
    judged = commit(wb, "f.txt", _f((20, "CR twenty")), "B")
    judge(repo, b, judged, main)
    moved = commit(repo, "f.txt", _f((18, "BASE eighteen")), "base")
    remote(repo, "main", moved)
    git_at(wb, "rebase", "-q", moved)
    remote(repo, b["branch"], sh("git", "rev-parse", "HEAD", cwd=wb))
    return repo, chantier, b, wb, judged


def _forget(repo: Path, *kinds: str) -> None:
    log = repo / ".agents" / "changes" / "4-batch" / "events.jsonl"
    kept = [
        ln
        for ln in log.read_text(encoding="utf-8").splitlines()
        if json.loads(ln)["kind"] not in kinds
    ]
    log.write_text("\n".join(kept) + "\n", encoding="utf-8", newline="\n")


def test_handback_ready_after_a_context_only_move_carries_the_verdict_and_owes_the_gate(
    stack: World,
) -> None:
    repo, chantier, b, _, judged = _judged_then_moved(stack)
    shipped = chantier("ship", b["id"], PR)
    assert shipped[0] == 0 and any("carried:" in ln for ln in shipped[1]), "\n".join(shipped[1])
    _forget(repo, "carry")  # the hand-back proves the carry itself
    code, _, err = chantier("handback", b["id"], "ready", PR)
    assert code != 0 and "no long gate passed" in err and "does not carry" in err, err
    assert "no verdict VERIFIED" not in err, err  # the verdict carries: only the gate is owed
    code, out, err = chantier("handback", b["id"], "ready", PR, "--no-gate", "test rule")
    assert code == 0, err
    (handed,) = events(repo, "handback")
    assert handed["verdict_from"] == judged and not handed.get("gate_from"), handed
    assert any(f"verdict carried from {judged[:7]}" in ln for ln in out), out
    assert not any("long gate carried" in ln or "long gate and verdict" in ln for ln in out), out


def test_a_ship_conflict_voids_the_carry_of_the_new_verdict_path_too(stack: World) -> None:
    repo, chantier, b, wb, _ = _judged_then_moved(stack)
    # the same move after a conflict resolution: nothing judged before it carries
    git_at(wb, "commit", "--allow-empty", "-qm", "resolved")
    assert chantier("ship", b["id"], PR, "--conflict")[0] == 0
    code, out, err = chantier("ship", b["id"], PR)
    assert code == 0, err
    assert not events(repo, "carry"), out
    assert not any(ln.startswith("carried:") for ln in out), out
    assert not any("no new inspector" in ln and "clean move" in ln for ln in out), out


@pytest.mark.parametrize("edit", ["words", "sha marks", "none"])
def test_handback_ready_notes_a_description_edited_after_its_check_and_never_refuses(
    stack: World, edit: str
) -> None:
    repo, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    main = sh("git", "rev-parse", "HEAD", cwd=repo)
    judge(repo, b, commit(wb, "b.txt", "b\n", "B"), main)
    body = folder(b["id"]) / "pr-body.md"
    body.write_text("## Body\nAt abcdef1 it works.\n", encoding="utf-8")
    brief_text(chantier, "verifier", b["id"], "--pass", "description")
    text = {"words": "## Body\nIt works, more.\n", "sha marks": "## Body\nAt fedcba9 it works.\n"}
    if edit != "none":
        body.write_text(text[edit], encoding="utf-8")
    assert chantier("ship", b["id"], PR)[0] == 0
    remote(repo, b["branch"], sh("git", "rev-parse", "HEAD", cwd=wb))
    code, out, err = chantier("handback", b["id"], "ready", PR, "--no-gate", "test rule")
    assert code == 0, err
    said = [ln for ln in out if ln.startswith("note: the description changed after its check")]
    assert bool(said) is (edit == "words"), out
    log = (repo / ".agents" / "changes" / "4-batch" / "events.jsonl").read_text(encoding="utf-8")
    drifts = [json.loads(ln) for ln in log.splitlines() if '"body-drift"' in ln]
    assert len(drifts) >= (1 if edit == "words" else 0)
