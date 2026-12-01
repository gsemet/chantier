"""A release that leaves a stack or a series, or is abandoned, with its PR not merged: the CRs
above it carry its changes until a head without them is shipped. They are not merged, nothing
starts on them and the restack is owed."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import changes
from conftest import Chantier, sh
from release_world import HEAD, PR, join, releases_after
from test_batch_end import cr, patch

from chantier.core.errors import EXIT_PRECONDITION

FOLDERS = {"trash": "6-trash", "ready": "3-ready", "p2": "2-backlog/P2"}
ACTED: dict[str, object] = {"release_actions": ["published: v1"]}


def world(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str, **release: object
) -> tuple[str, str, str, str]:
    """A merged CR A, the release handed back with a recorded head, C handed back above it, and D
    queued above C."""
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--mode", mode))
    patch(repo, rel, status="working", attempts=1)
    c, _ = join(repo, chantier, "Cee")
    d, _ = join(repo, chantier, "Dee")
    patch(repo, a, status="merged")
    fields: dict[str, object] = {"status": "ready", "pr": PR, "head": HEAD, **release}
    patch(repo, rel, **fields)
    patch(repo, c, status="ready", attempts=1, pr=PR + "1", pr_draft=False, stacked=True)
    return a, rel, c, d


def carried(repo: Path, cr_id: str) -> list[str]:
    return [x["release"] for x in cr(repo, cr_id).get("carries", [])]


def gone(chantier: Chantier, rel: str, way: str) -> str:
    """The release abandoned, or dropped to the folder `way` starts with; what the order
    printed."""
    verb, note = "drop", way.split("-", maxsplit=1)[0]
    if way == "abandon":
        verb, note = "abandon", "stop"
    code, out, err = chantier("order", verb, rel, "--note", note)
    assert code == 0, err
    return "\n".join(out)


def take_refused(chantier: Chantier, cr_id: str, reason: str) -> None:
    code, _, err = chantier("take", cr_id, "--epoch", 1)
    assert code == EXIT_PRECONDITION and reason in err, err


@pytest.mark.parametrize("way", [*FOLDERS, "abandon", "ready-working"])
@pytest.mark.parametrize("mode", ["stack", "series"])
def test_the_crs_above_a_release_that_is_gone_carry_its_changes(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str, way: str
) -> None:
    fields = ACTED if way == "abandon" else {}
    if way == "ready-working":  # it leaves while its Driver works, and is gone at `cancel`
        fields = {"status": "working", "pr": None}
    _, rel, c, d = world(repo, chantier, monkeypatch, mode, **fields)
    word = "abandoned" if way == "abandon" else "dropped"
    text = gone(chantier, rel, way)
    assert f"{c} carry {rel}'s changes: do not merge them until it is out" in text
    assert f"turn the PR of {c} back to draft first" in text
    stacked = mode == "stack"
    assert ("stack: `take stack --note" if stacked else "series, bottom up: `take") in text
    assert stacked or f"rebase: {rel} {word}" in text
    if way == "ready-working":
        assert cr(repo, rel)["status"] == "working" and carried(repo, c) == [rel]
        assert chantier("cancel", rel, "--epoch", 1)[0] == 0
    assert cr(repo, rel)["status"] == ("abandoned" if way == "abandon" else "cancelled")
    assert carried(repo, c) == [rel] and not carried(repo, d)
    code, out, err = chantier("status")
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("handed back:") and c in x]
    assert "PR in draft" in line and f"do not merge: carries {rel}'s changes" in line
    code, out, _ = chantier("next", "--epoch", 1)
    assert f"restack owed: {c} carries {rel}'s changes" in "\n".join(out)
    code, _, err = chantier("stack", "--out-of-draft", c)
    refusal = f"it stays a draft: it carries {rel}'s changes" if stacked else "not a stack"
    assert code == EXIT_PRECONDITION and refusal in err
    reason = f"{c} carries {rel}'s changes"
    if not stacked:  # D's predecessor is C
        take_refused(chantier, d, reason)
        return
    patch(repo, d, after=[c])
    take_refused(chantier, d, reason)
    patch(repo, d, after=[])
    code, _, err = chantier("take", d, "--epoch", 1)
    assert code == 0, err  # it starts, and not on C's branch
    assert cr(repo, d).get("start_on") != cr(repo, c)["branch"]


@pytest.mark.parametrize("below", ["merged", "ready"])
def test_a_working_cr_above_is_restacked_by_its_driver_on_the_cr_below(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, below: str
) -> None:
    a, rel, c, d = world(repo, chantier, monkeypatch, "stack")
    # D, never taken, comes under C in the order: it has no branch to stand on
    places = cr(repo, c)["order"], cr(repo, d)["order"]
    patch(repo, c, status="working", order=places[1])
    patch(repo, d, order=places[0])
    if below == "ready":
        patch(repo, a, status="ready", pr=PR + "2")
    note = f"rebase: stacked on {a if below == 'ready' else 'the default branch'}, without {rel}"
    assert f"[foreman→driver {c}] note {note}" in gone(chantier, rel, "ready")
    code, out, err = chantier("next", "--epoch", 1)
    assert code == 0, err
    (line,) = [x for x in out if x.startswith(f"due: restack owed: {c} ")]
    assert line.endswith(f"{c} carries {rel}'s changes: send its Driver the note `{note}`")


@pytest.mark.parametrize(
    "case",
    [
        ("parallel", "drop", {}),
        ("parallel", "abandon", ACTED),
        ("stack", "drop", {"head": None}),
        ("series", "drop", {"head": None}),
        ("stack", "abandon", {"merged_pr": PR}),
        ("series", "abandon", {"merged_pr": PR}),
    ],
    ids=lambda case: "-".join([case[0], case[1], *case[2]]),
)
def test_no_cr_is_marked_when_nothing_of_the_release_is_under_it(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, dict[str, object]],  # the mode, the order's verb, the release's record
) -> None:
    mode, verb, fields = case
    _, rel, c, d = world(repo, chantier, monkeypatch, mode, **fields)
    assert "carry" not in gone(chantier, rel, "abandon" if verb == "abandon" else "ready")
    assert not carried(repo, c) and not carried(repo, d)


@pytest.mark.parametrize("mode", ["stack", "series"])
def test_the_drop_of_another_cr_marks_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    _, _, c, d = world(repo, chantier, monkeypatch, mode)
    patch(repo, d, status="ready", attempts=1)
    code, out, err = chantier("order", "drop", c, "--note", "ready")
    assert code == 0, err
    assert "carry" not in "\n".join(out) and not carried(repo, d)


@pytest.mark.parametrize(
    "case",
    [
        ("stack", "trash", True),
        ("stack", "trash", False),
        ("stack", "abandon", True),
        ("series", "trash", True),
        ("series", "abandon", True),
    ],
    ids=lambda case: f"{case[0]}-{case[1]}-branch-{'kept' if case[2] else 'gone'}",
)
def test_the_mark_stays_on_a_cr_that_leaves_and_comes_back(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, bool],  # the mode, how the release goes, whether C's branch is kept
) -> None:
    mode, way, branch_kept = case
    fields = ACTED if way == "abandon" else {}
    _, rel, c, _ = world(repo, chantier, monkeypatch, mode, **fields)
    if branch_kept:
        sh("git", "branch", cr(repo, c)["branch"], cwd=repo)
    gone(chantier, rel, way)
    assert chantier("order", "drop", c, "--note", "ready")[0] == 0
    folder = changes(repo) / cr(repo, c)["path"]
    code, _, err = chantier("order", "add", "--note", folder)
    assert code == 0, err
    # a fresh branch holds nothing of the release
    assert carried(repo, c) == ([rel] if branch_kept else [])
    assert cr(repo, c)["status"] == "queued"
