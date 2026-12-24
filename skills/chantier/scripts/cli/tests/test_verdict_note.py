"""`verdict VERIFIED` is refused unless the CR's `work/verify.md` names the head it records and has
a line for each point the specification's evidence section numbers."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from batch_helpers import changes, open_batch, record
from conftest import SKILL, Chantier, sh

from chantier.commands.delivery import unanswered_points
from chantier.core.errors import EXIT_PRECONDITION

STALE = "0123456789abcdef0123456789abcdef01234567"
# label, the note's text (None: no file; "{head}" is the worktree's head), code, part of stderr
CASES = [
    ("no file", None, EXIT_PRECONDITION, "no such file"),
    ("no Head line", "# Verify\nclaims\n", EXIT_PRECONDITION, "no Head: line"),
    ("short sha", "Head: {head7}\n", EXIT_PRECONDITION, "its Head: line names"),
    ("another commit", f"Head: {STALE}\n", EXIT_PRECONDITION, "its Head: line names"),
    ("full, indented, in backticks, trailing text", "  Head: `{head}` (worktree HEAD)\n", 0, ""),
    ("inside a head block", "# Verify\n\nVERIFIED\nHead: {head}\nopen: none\n\n## Claims\n", 0, ""),
]


def _verdicts(repo: Path) -> int:
    log = changes(repo) / "4-batch" / "events.jsonl"
    return sum('"verdict"' in ln for ln in log.read_text(encoding="utf-8").splitlines())


def _taken(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> tuple[str, Path, str]:
    """A taken CR with its worktree: its id, its folder and the worktree's head."""
    (one,) = open_batch(repo, chantier, monkeypatch, "Note one")
    assert chantier("take", one, "--epoch", 1)[0] == 0
    cr = record(repo)["crs"][0]
    sh("git", "worktree", "add", "-q", "-b", cr["branch"], cr["worktree"], "HEAD", cwd=repo)
    head = sh("git", "rev-parse", "HEAD", cwd=cr["worktree"])
    return one, changes(repo) / cr["path"], head


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_verified_needs_a_verify_note_naming_the_head(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str | None, int, str],
) -> None:
    label, text, code, part = case
    one, folder, head = _taken(repo, chantier, monkeypatch)
    note = folder / "work" / "verify.md"
    if text is not None:
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(text.format(head=head, head7=head[:7]), encoding="utf-8")
    before = _verdicts(repo)
    got, _, err = chantier("verdict", one, "VERIFIED")
    assert got == code and part in err, f"{label}: {got} {err}"
    assert _verdicts(repo) == before + (1 if code == 0 else 0), label
    if label == "no file":
        assert chantier("verdict", one, "NOT VERIFIED")[0] == 0
        assert _verdicts(repo) == before + 1


THREE = "# T\n\n## Evidence\n\n- **C1**: one.\n- **C2**: two.\n- **C3**: three.\n"


def test_verified_needs_a_line_for_each_point_to_prove(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, folder, head = _taken(repo, chantier, monkeypatch)
    spec, note = folder / "03-change-spec.md", folder / "work" / "verify.md"
    spec.write_text(THREE, encoding="utf-8")
    note.parent.mkdir(parents=True, exist_ok=True)
    proved = f"Head: {head}\nC2: proved at {head[:7]}: the output\n"
    note.write_text(proved, encoding="utf-8")
    before = _verdicts(repo)
    got, _, err = chantier("verdict", one, "VERIFIED")
    refusal = "work/verify.md for each point of 03-change-spec.md; none for C1, C3: start a line"
    assert got == EXIT_PRECONDITION and refusal in err, f"{got} {err}"
    assert _verdicts(repo) == before
    assert chantier("verdict", one, "NOT VERIFIED")[0] == 0
    carried = "C1: carried from 5d6e7f8: not touched\nC3: UNVERIFIED: no macOS here\n"
    note.write_text(proved + carried, encoding="utf-8")
    assert chantier("verdict", one, "VERIFIED")[0] == 0
    spec.unlink()  # no specification file: no check
    note.write_text(f"Head: {head}\n", encoding="utf-8")
    assert chantier("verdict", one, "VERIFIED")[0] == 0
    assert _verdicts(repo) == before + 3


# label, the specification, the note, the ids with no line
POINTS = [
    ("no ids", "## Evidence\n\n- the gate passes.\n", "", ""),
    ("no evidence section", "## What changes\n\n- **C1**: a line.\n", "", ""),
    (
        "ids outside the section",
        "- C6: before\n\n## Evidence\n\nNone.\n\n## Out of scope\n\n- C11: after\n",
        "",
        "",
    ),
    ("ids in a code block", "## Evidence\n\n```text\n- C1: a form\n```\n", "", ""),
    (
        "every form of point",
        "### The EVIDENCE\n\n1. C1) a\n* C2. b\n+ C3: c\n#### More\n2) **C4** d\n"
        "## Next\n- C5: e\n",
        "",
        "C1 C2 C3 C4",
    ),
    (
        "every form of answer",
        THREE + "- **C4**: four.\n",
        "- **C1**: x\n### C2: y\n| C3 | z |\n**C4** proved\n",
        "",
    ),
    ("C10 is not C1", "## Evidence\n\n- C10: b\n- C1: a\n", "C10: proved\n", "C1"),
    ("mid-line or in a code block", THREE, "As C1: says\n~~~\nC2: x\n~~~\nC3: y\n", "C1 C2"),
    ("one id a line", THREE, "C1: x\nC2, C3: both\n", "C3"),
]


@pytest.mark.parametrize("case", POINTS, ids=[c[0] for c in POINTS])
def test_the_points_of_a_specification_and_the_lines_that_answer_them(
    tmp_path: Path, case: tuple[str, str, str, str]
) -> None:
    label, spec_text, note_text, missing = case
    spec, note = tmp_path / "spec.md", tmp_path / "verify.md"
    spec.write_text(spec_text, encoding="utf-8")
    note.write_text(note_text, encoding="utf-8")
    assert unanswered_points(spec, note) == missing.split(), label


def test_the_cards_say_the_form_and_the_example_is_read_as_a_point(tmp_path: Path) -> None:
    writer = (SKILL / "references" / "spec-writer.md").read_text(encoding="utf-8")
    verifier = (SKILL / "references" / "verifier.md").read_text(encoding="utf-8")
    assert "an id is never renumbered or reused" in writer
    assert "has its own line starting with it" in verifier
    example = re.search(r"Under `## Evidence`[^`]*`(- \*\*C\d+\*\*: \.\.\.)`", writer)
    assert example, "the spec-writer's card gives no example point"
    spec, note = tmp_path / "spec.md", tmp_path / "verify.md"
    spec.write_text(f"## Evidence\n\n{example[1]}\n", encoding="utf-8")
    note.write_text("", encoding="utf-8")
    assert unanswered_points(spec, note) == ["C1"]
