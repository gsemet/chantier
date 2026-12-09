"""A CR that opens no PR: `handback ready --no-pr`, `order accept`, and the refusals around them
(`order merged`, `release go`, `triage --done`); a refusal changes nothing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, prepared, record, write_record
from conftest import Chantier, sh
from stack_world import Batch, stack_of


def started(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A parallel batch of two CRs, both taken, each with its real worktree."""
    batch = Batch("no-pr-2", ("Look 0", "Look 1"), ("--mode", "parallel"))
    return [c["id"] for c in stack_of(batch, repo, chantier, monkeypatch)]


def cr(repo: Path, cr_id: str) -> dict[str, Any]:
    return next(c for c in record(repo)["crs"] if c["id"] == cr_id)


def patch(repo: Path, cr_id: str, **fields: Any) -> None:
    crs = [{**c, **fields} if c["id"] == cr_id else c for c in record(repo)["crs"]]
    write_record(repo, {**record(repo), "crs": crs})


def no_pr_back(chantier: Chantier, cr_id: str) -> tuple[int, list[str], str]:
    return chantier("handback", cr_id, "ready", "work/findings.md", "--no-pr")


@pytest.mark.parametrize(
    ("case", "words"),
    [
        ("blocked", "--no-pr is for a ready hand-back"),
        ("dirty", "has uncommitted changes or untracked files"),
    ],
)
def test_a_hand_back_with_no_pr_refuses_and_changes_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str, words: str
) -> None:
    first, _ = started(repo, chantier, monkeypatch)
    if case == "dirty":
        (Path(cr(repo, first)["worktree"]) / "loose.txt").write_text("x", encoding="utf-8")
        args: tuple[str, ...] = ("handback", first, "ready", "work/findings.md", "--no-pr")
    else:
        args = ("handback", first, "blocked", "stuck", "--no-pr")
    before = record(repo)
    code, _, err = chantier(*args)
    assert code != 0 and words in err
    assert record(repo) == before


def test_a_hand_back_with_no_pr_is_accepted_and_the_cr_ends_done(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _ = started(repo, chantier, monkeypatch)
    code, out, err = no_pr_back(chantier, first)
    assert code == 0, err
    assert any(line.endswith("(`help no-pr-accept`)") for line in out), out
    c = cr(repo, first)
    assert c["status"] == "ready" and c["no_pr"]["findings"] and not c.get("pr")
    code, _, err = chantier("order", "merged", first, "--epoch", 1)
    assert code != 0 and "order accept" in err
    code, out, err = chantier("order", "accept", first, "--note", "fine as findings")
    assert code == 0, err
    assert any(line.startswith(f"done {first}: accepted with no PR") for line in out)
    c = cr(repo, first)
    assert c["status"] == "done" and c["no_pr"]["accepted"]
    done = changes(repo) / "4-batch" / "3-done"
    delivery = next(done.glob("*/delivery.md")).read_text(encoding="utf-8")
    assert "Result: done without a PR" in delivery and "fine as findings" in delivery
    for args, words in [
        (("order", "accept", first, "--note", "again"), "already done"),
        (("order", "merged", first, "--epoch", 1), "it is done, accepted with no PR"),
    ]:
        code, _, err = chantier(*args)
        assert code != 0 and words in err, err


@pytest.mark.parametrize(
    ("state", "words"),
    [
        ("open", "--no-pr"),
        ("pr", "order merged"),
        ("no-note", "the user's words"),
    ],
)
def test_order_accept_refuses_what_was_not_handed_back_with_no_pr(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, state: str, words: str
) -> None:
    first, _ = started(repo, chantier, monkeypatch)
    if state == "pr":
        patch(repo, first, status="ready", pr="https://example.com/pr/1")
    note = () if state == "no-note" else ("--note", "yes")
    before = record(repo)
    code, _, err = chantier("order", "accept", first, *note)
    assert code != 0 and words in err, err
    assert record(repo) == before


def test_release_go_refuses_a_fix_handed_back_with_no_pr(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _ = started(repo, chantier, monkeypatch)
    found = {"head": "abc", "findings": "work/f.md"}
    patch(repo, first, kind="fix", status="ready", no_pr=found)
    before = record(repo)
    code, _, err = chantier("release", "go", first, "--note", "merge it")
    assert code != 0 and "handed back with no PR" in err, err
    assert record(repo) == before


@pytest.mark.parametrize(
    ("note", "words"),
    [("", "the note says why"), ("dup", None)],
)
def test_triage_done_archives_an_item_with_its_justification(
    repo: Path, chantier: Chantier, note: str, words: str | None
) -> None:
    folder = prepared(repo, chantier, "Already done elsewhere")
    if words:
        code, _, err = chantier("triage", folder.name, "--done", "--note", note)
        assert code != 0 and words in err and folder.exists()
        return
    code, _, err = chantier("triage", folder.name, "--ready", "--note", "no done")
    assert code != 0 and "--note goes with" in err and folder.exists()
    code, out, err = chantier("triage", folder.name, "--done", "--note", "done in CR-1")
    assert code == 0, err
    assert not folder.exists() and out[0].startswith("archived ")
    archived = next((changes(repo) / "5-archives").glob(f"*-{folder.name}"))
    assert "done in CR-1" in (archived / "delivery.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("case", "words"),
    [
        ("pending", "is a CR of a batch"),
        ("actives", "is a CR of a batch"),
        ("done", "is a CR of a batch"),
        ("claimed", "`order accept` there"),
    ],
)
def test_triage_done_refuses_a_cr_of_a_batch_and_changes_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str, words: str
) -> None:
    first, _ = started(repo, chantier, monkeypatch)
    batches = changes(repo) / "4-batch"
    if case == "claimed":
        folder = prepared(repo, chantier, "Claimed elsewhere")
        patch(repo, first, path=folder.relative_to(changes(repo)).as_posix())
    else:
        actives = changes(repo) / cr(repo, first)["path"]
        folder = batches / {"pending": "1-pending", "actives": "2-actives", "done": "3-done"}[case]
        folder = folder / actives.name
        if folder != actives:
            folder.parent.mkdir(parents=True, exist_ok=True)
            actives.rename(folder)
    before = (record(repo), sorted(p.as_posix() for p in changes(repo).rglob("*")))
    code, _, err = chantier("triage", folder.name, "--done", "--note", "done in CR-1")
    assert code != 0 and words in err, err
    assert (record(repo), sorted(p.as_posix() for p in changes(repo).rglob("*"))) == before


def test_a_done_cr_with_commits_of_its_own_keeps_its_worktree(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, last = started(repo, chantier, monkeypatch)
    wt = cr(repo, first)["worktree"]
    Path(wt, "probe.txt").write_text("x", encoding="utf-8")
    sh("git", "add", "probe.txt", cwd=Path(wt))
    who = ("-c", "user.name=t", "-c", "user.email=t@example.com")
    sh("git", *who, "commit", "-q", "-m", "probe", cwd=Path(wt))
    assert no_pr_back(chantier, first)[0] == 0
    assert chantier("order", "accept", first, "--note", "keep the probe")[0] == 0
    assert chantier("order", "drop", last, "--note", "trash")[0] == 0
    data = record(repo)  # the Foreman's `order done` for each order
    write_record(
        repo, {**data, "orders": [{**o, "done": "2026-01-01T00:00:00Z"} for o in data["orders"]]}
    )
    out = chantier("cancel", last, "--epoch", 1)[1]
    assert Path(wt).exists(), out
    assert any(line.startswith("kept: a done CR's worktree") for line in out), out


def test_triage_done_names_the_pr_of_a_cr_restored_from_the_trash(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _ = started(repo, chantier, monkeypatch)
    pr = "https://github.com/o/r/pull/7"
    patch(repo, first, pr=pr)
    assert chantier("order", "drop", first, "--note", "trash")[0] == 0
    data = record(repo)  # the Foreman's `order done`
    write_record(
        repo, {**data, "orders": [{**o, "done": "2026-01-01T00:00:00Z"} for o in data["orders"]]}
    )
    assert chantier("cancel", first, "--epoch", 1)[0] == 0
    trashed = changes(repo) / cr(repo, first)["path"]
    code, out, err = chantier("triage", trashed.as_posix(), "--restore")
    assert code == 0, err
    restored = repo / out[0].removeprefix("restored ")
    code, out, err = chantier("triage", restored.name, "--done", "--note", "done elsewhere")
    assert code == 0, err
    assert any(pr in line for line in out), out
    archived = next((changes(repo) / "5-archives").glob(f"*-{restored.name}"))
    assert pr in (archived / "delivery.md").read_text(encoding="utf-8")
