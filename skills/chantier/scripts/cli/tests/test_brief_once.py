"""CR-640 in `brief`, `ship` and `handback`: the delta block of a repeat pass, the verifier's pass
kinds and the checks that are not its own, the copies saved in `work/scratch/` (no git write), the
description's drift and its count lines. Real git, in-process, on a stack batch of two CRs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from conftest import Chantier, sh
from test_carry_ship import PR, stack  # noqa: F401 - the fixture
from test_gate_carry import commit

from chantier.commands.crs import batch_cr, work
from chantier.core.repo import Repo

DELTA = "delta (a repeat pass)"
NOT_OWN = "checks that are not yours"


def folder(cr: str) -> Path:
    repo = Repo.find()
    _, _, c = batch_cr(repo, cr, None)
    return work(repo, c)


def verify_note(cr: str, name: str, wt: Path) -> Path:
    note = folder(cr) / name
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(f"Head: {sh('git', 'rev-parse', 'HEAD', cwd=wt)}\nVERIFIED\n", encoding="utf-8")
    return note


def brief_text(chantier: Chantier, role: str, cr: str, *words: str) -> str:
    code, out, err = chantier("brief", role, cr, *words)
    assert code == 0, err
    path = next(ln for ln in out if ln.startswith("Read ")).split(" ", 1)[1].rsplit(" whole", 1)[0]
    return Path(path).read_text(encoding="utf-8")


def test_a_second_normal_verifier_pass_gets_its_findings_and_the_interdiff(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
) -> None:
    _, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    commit(wb, "b.txt", "b\n", "B")
    first = brief_text(chantier, "verifier", b["id"])
    assert NOT_OWN in first and "way out" in first.lower() and DELTA not in first
    old = sh("git", "rev-parse", "HEAD", cwd=wb)
    note = verify_note(b["id"], "verify.md", wb)
    new = commit(wb, "b.txt", "b2\n", "B again")
    second = brief_text(chantier, "verifier", b["id"])
    assert DELTA in second and f"previous findings: {note.as_posix()}" in second
    assert f"git diff {old} {new}" in second and NOT_OWN in second
    matrix = folder(b["id"]) / "matrix-r2.md"  # a matrix probe written later is the previous one
    matrix.write_text("probe\n", encoding="utf-8")
    assert f"previous findings: {matrix.as_posix()}" in brief_text(chantier, "verifier", b["id"])


@pytest.mark.parametrize("kind", ["matrix", "description", "image"])
def test_a_short_pass_gets_no_delta_and_never_overwrites_the_previous_findings(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
    kind: str,
) -> None:
    _, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    commit(wb, "b.txt", "b\n", "B")
    note = verify_note(b["id"], "verify.md", wb)
    (folder(b["id"]) / "pr-body.md").write_text("## Body\n", encoding="utf-8")
    words = ["--image", str(wb / "a.png")] if kind == "image" else []
    text = brief_text(chantier, "verifier", b["id"], "--pass", kind, *words)
    assert DELTA not in text and NOT_OWN not in text
    if kind != "matrix":
        assert f"verify-{kind}.md" in text
    assert note.read_text(encoding="utf-8").startswith("Head: ")  # untouched
    code, _, err = chantier("brief", "verifier", b["id"], "--pass", "image")
    assert code != 0 and "--image" in err


def test_the_inspectors_round_two_gets_both_copies_untracked_files_included_and_no_git_write(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
) -> None:
    _, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    (wb / "new.txt").write_text("one\n", encoding="utf-8")
    assert DELTA not in brief_text(chantier, "inspector", b["id"])
    state = [sh("git", *a, cwd=wb) for a in (("status", "--porcelain"), ("ls-files", "-s"))]
    refs = sh("git", "for-each-ref", cwd=wb)
    (wb / "new.txt").write_text("two\n", encoding="utf-8")
    (folder(b["id"]) / "inspector-r1.json").write_text("{}", encoding="utf-8")
    text = brief_text(chantier, "inspector", b["id"])
    scratch = folder(b["id"]) / "scratch"
    assert DELTA in text and "inspector-r1.json" in text
    assert "git diff --no-index" in text and "inspector-diff-1.patch" in text
    assert "+one" in (scratch / "inspector-diff-1.patch").read_text(encoding="utf-8")
    assert "+two" in (scratch / "inspector-diff-2.patch").read_text(encoding="utf-8")
    assert brief_text(chantier, "inspector", b["id"]) == text  # the same state: the same brief
    assert state == [sh("git", *a, cwd=wb) for a in (("status", "--porcelain"), ("ls-files", "-s"))]
    assert refs == sh("git", "for-each-ref", cwd=wb)


def test_ship_and_handback_say_a_description_edited_after_its_check_not_a_sha_mark_and_count_lines(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
) -> None:
    repo, chantier, (_, b) = stack
    wb = Path(b["worktree"])
    commit(wb, "b.txt", "b\n", "B")
    body = folder(b["id"]) / "pr-body.md"
    body.write_text("## Body\nAt abcdef1 (carried from 1234567) it works.\n", encoding="utf-8")
    brief_text(chantier, "verifier", b["id"], "--pass", "description")
    body.write_text("## Body\nAt fedcba9 (carried from 7654321) it works.\n", encoding="utf-8")
    code, out, err = chantier("ship", b["id"], PR)
    assert code == 0, err
    assert not any("description changed" in ln or ln.startswith("advice:") for ln in out), out
    body.write_text("## Body\nIt works.\n12 files changed, 3 commits.\n", encoding="utf-8")
    code, out, err = chantier("ship", b["id"], PR)
    assert code == 0, err  # exit code unchanged
    assert any(ln.startswith("note: the description changed after its check") for ln in out)
    assert any(ln.startswith("advice: pr-body.md line 3 ") and "remove it" in ln for ln in out)
    log = (repo / ".agents" / "changes" / "4-batch" / "events.jsonl").read_text(encoding="utf-8")
    assert '"kind": "body-drift"' in log or '"kind":"body-drift"' in log


def test_a_matrix_probe_alone_has_no_previous_findings_and_no_delta(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
) -> None:
    _, chantier, (_, b) = stack
    commit(Path(b["worktree"]), "b.txt", "b\n", "B")
    assert not (folder(b["id"]) / "verify.md").exists()
    text = brief_text(chantier, "verifier", b["id"], "--pass", "matrix")
    assert "matrix probe" in text and DELTA not in text and "previous findings" not in text
    (folder(b["id"]) / "matrix-r1.md").write_text("probe\n", encoding="utf-8")
    assert "previous findings" not in brief_text(chantier, "verifier", b["id"], "--pass", "matrix")
