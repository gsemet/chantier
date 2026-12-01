"""Any CR that leaves a batch, or a release that is abandoned, with its PR not merged: the started
CRs stacked on it (above it in a stack or a series, waiting for it, or waiting with it while it was
held or parked) carry its changes until a head without them is shipped. They are not merged,
nothing starts on them and the restack is owed."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import changes, open_batch
from conftest import Chantier, sh
from release_world import HEAD, PR, join, release, releases_after
from test_batch_end import cr, patch

from chantier.core.errors import EXIT_PRECONDITION

FOLDERS = {"trash": "6-trash", "ready": "3-ready", "p2": "2-backlog/P2"}
ACTED: dict[str, object] = {"release_actions": ["published: v1"]}
KINDS = ["release", "change"]  # the kind of the CR that leaves: a release, or an ordinary CR


def world(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    kind: str = "release",
    **release: object,
) -> tuple[str, str, str, str]:
    """A merged CR A, the release (or, `kind` "change", an ordinary CR) handed back with a
    recorded head, C handed back above it, and D queued above C."""
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--mode", mode))
    patch(repo, rel, status="working", attempts=1)
    c, _ = join(repo, chantier, "Cee")
    d, _ = join(repo, chantier, "Dee")
    patch(repo, a, status="merged")
    fields: dict[str, object] = {"status": "ready", "pr": PR, "head": HEAD, "kind": kind, **release}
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


@pytest.mark.parametrize(
    ("kind", "way"),
    [
        (k, w)
        for k in KINDS
        for w in [*FOLDERS, "abandon", "ready-working"]
        if k == "release" or w != "abandon"  # `order abandon` takes a release only
    ],
)
@pytest.mark.parametrize("mode", ["stack", "series"])
def test_the_crs_above_a_cr_that_is_gone_carry_its_changes(  # noqa: PLR0913, PLR0917 - one per row
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str, kind: str, way: str
) -> None:
    fields = ACTED if way == "abandon" else {}
    if way == "ready-working":  # it leaves while its Driver works, and is gone at `cancel`
        fields = {"status": "working", "pr": None}
    _, rel, c, d = world(repo, chantier, monkeypatch, mode, kind, **fields)
    word = "abandoned" if way == "abandon" else "dropped"
    text = gone(chantier, rel, way)
    assert f"{c} carry {rel}'s changes: do not merge them until it is out" in text
    assert f"turn the PR of {c} back to draft first" in text
    stacked = mode == "stack"
    assert ("stack: `take stack --note" if stacked else "series, bottom up: `take") in text
    assert stacked or f"rebase: {rel} {word}" in text
    if way == "ready-working":
        assert cr(repo, rel)["status"] == "working" and carried(repo, c) == [rel]
        code, out, err = chantier("cancel", rel, "--epoch", 1)
        assert code == 0, err
        assert not any("carry" in x for x in out)  # the route was printed by the order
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


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("below", ["merged", "ready"])
def test_a_working_cr_above_is_restacked_by_its_driver_on_the_cr_below(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, below: str, kind: str
) -> None:
    a, rel, c, d = world(repo, chantier, monkeypatch, "stack", kind)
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
        ("stack", "drop", {"head": None, "kind": "change"}),  # it never shipped
        ("series", "drop", {"head": None, "kind": "change"}),
        ("stack", "abandon", {"merged_pr": PR}),
        ("series", "abandon", {"merged_pr": PR}),
    ],
    ids=lambda case: "-".join([case[0], case[1], *map(str, case[2].values())]),
)
def test_no_cr_is_marked_when_nothing_of_the_leaving_cr_is_under_it(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, dict[str, object]],  # the mode, the order's verb, the release's record
) -> None:
    mode, verb, fields = case
    kind = str(fields.get("kind", "release"))
    rest = {k: v for k, v in fields.items() if k != "kind"}
    _, rel, c, d = world(repo, chantier, monkeypatch, mode, kind, **rest)
    assert "carry" not in gone(chantier, rel, "abandon" if verb == "abandon" else "ready")
    assert not carried(repo, c) and not carried(repo, d)


@pytest.mark.parametrize("mode", ["stack", "series"])
def test_a_cr_dropped_in_the_middle_marks_only_the_started_crs_above_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    a, b, c = open_batch(repo, chantier, monkeypatch, "A", "B", "C", args=("--mode", mode))
    rel = release(repo, chantier, "Release one")  # above them all, not started
    for i, x in enumerate((a, b)):
        patch(repo, x, status="ready", attempts=1, pr=f"{PR}{i}", head=HEAD)
    patch(repo, c, status="ready", attempts=1, pr=PR + "9", pr_draft=True)
    text = gone(chantier, b, "ready")
    assert f"{c} carry {b}'s changes: do not merge them until it is out" in text
    assert "turn the PR" not in text  # C's PR is a draft already
    assert carried(repo, c) == [b] and not carried(repo, a) and not carried(repo, rel)


@pytest.mark.parametrize("kind", KINDS)
def test_in_a_parallel_batch_the_started_crs_waiting_for_the_leaving_cr_carry_its_changes(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    a, b, c, d = open_batch(repo, chantier, monkeypatch, "A", "B", "C", "D")
    patch(repo, a, status="ready", attempts=1, pr=PR + "1", head=HEAD)  # started, waits for none
    patch(repo, b, status="ready", attempts=1, pr=PR, head=HEAD, kind=kind)
    patch(repo, c, status="ready", attempts=1, pr=PR + "3", after=[b])
    patch(repo, d, after=[b])  # never started
    text = gone(chantier, b, "ready")
    assert f"{c} carry {b}'s changes: do not merge them until it is out" in text
    assert f'`take {c} --note "rebase: {b} dropped"`' in text and "series, bottom up" not in text
    assert carried(repo, c) == [b] and not carried(repo, a) and not carried(repo, d)
    code, out, err = chantier("status")
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("handed back:") and c in x]
    assert f"do not merge: carries {b}'s changes" in line


def test_a_cr_reads_and_keeps_two_marks_each_of_its_own(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, rel, c, _ = world(repo, chantier, monkeypatch, "stack")
    patch(repo, a, status="ready", pr=PR + "2", head=HEAD)  # A under the release, not merged
    gone(chantier, rel, "ready")
    text = gone(chantier, a, "ready")  # the CR under it leaves too
    assert f"{c} carry {a}'s changes" in text
    assert carried(repo, c) == [rel, a]
    code, out, err = chantier("status")
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("handed back:") and c in x]
    assert f"do not merge: carries {rel}, {a}'s changes" in line


@pytest.mark.parametrize(
    "case",
    [
        ("stack", "trash", True, "release"),
        ("stack", "trash", False, "release"),
        ("stack", "abandon", True, "release"),
        ("series", "trash", True, "release"),
        ("series", "abandon", True, "release"),
        ("stack", "trash", True, "change"),
        ("series", "trash", False, "change"),
    ],
    ids=lambda case: f"{case[3]}-{case[0]}-{case[1]}-branch-{'kept' if case[2] else 'gone'}",
)
def test_the_mark_stays_on_a_cr_that_leaves_and_comes_back(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, bool, str],  # mode, how the CR goes, C's branch kept, the CR's kind
) -> None:
    mode, way, branch_kept, kind = case
    fields = ACTED if way == "abandon" else {}
    _, rel, c, _ = world(repo, chantier, monkeypatch, mode, kind, **fields)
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
