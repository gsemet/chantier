"""A study (`kind: study` in its specification): how it joins, what its Driver's brief says, what
is refused on it, its place (none) in a stack, and what `judge`, the board and the reviewer read."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import FROM_AGENTS_MD, batch_of, host, prepared, record, write_record
from conftest import Chantier
from release_world import join
from test_driver_prompt import brief_facts, brief_of
from test_model_lists import block, offered
from test_no_pr_readers import FOUND, batch, entry

from chantier.board.backlog import _first_paragraph
from chantier.board.crs import _open_after as board_open_after
from chantier.core import no_pr
from chantier.core.no_pr_record import NoPr
from chantier.core.repo import Repo
from chantier.history import cr_entry, table_lines
from chantier.lifecycle.stages import cr_directory
from chantier.rails import waits_for
from chantier.stacks import _open_after, chain, forming, next_merge
from chantier.status.judge_words import findings_ask

JOIN = "refused: {cr} is a study (kind: study in its specification); it cannot join as a {kind}"


def study(repo: Path, chantier: Chantier, title: str) -> Path:
    folder = prepared(repo, chantier, title)
    spec = f"# {title}\n\nkind: study\n\nMeasure it.\n"
    (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
    return folder


def opened(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    *args: str,
    change_first: bool = False,
) -> list[str]:
    """A batch (parallel with no `args`) of a study and a change, the seat taken."""
    host(monkeypatch)
    folders = [study(repo, chantier, "Look into it"), prepared(repo, chantier, "Change it")]
    if change_first:
        folders.reverse()
    code, _, err = chantier("open", *folders, *args, *FROM_AGENTS_MD)
    assert code == 0, err
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    return [c["id"] for c in record(repo)["crs"]]


def test_a_study_joins_as_a_study_and_as_nothing_else(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened(repo, chantier, monkeypatch)
    assert [c["kind"] for c in record(repo)["crs"]] == ["study", "change"]
    later = study(repo, chantier, "Later study")
    for args, kind in [
        (("order", "add", "--note", later, "--release"), "release"),
        (("order", "add", "--fix-for", record(repo)["crs"][1]["id"], "--note", later), "fix"),
    ]:
        if kind == "fix":  # a fix is for a release
            d = record(repo)
            d["crs"][1]["kind"] = "release"
            write_record(repo, d)
        before = record(repo)
        code, _, err = chantier(*args)
        assert code != 0 and JOIN.format(cr="CR-103", kind=kind) in err, err
        assert record(repo) == before and later.is_dir()
    assert join(repo, chantier, "Plain")[0] == "CR-103"
    assert record(repo)["crs"][-1]["kind"] == "change"
    code, _, err = chantier("order", "add", "--note", later)
    assert code == 0, err
    added = record(repo)["crs"][-1]
    assert (added["id"], added["kind"]) == ("CR-104", "study")


def test_a_series_holds_a_study_back_for_its_own_after_only(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    below, found = opened(repo, chantier, monkeypatch, "--mode", "series", change_first=True)
    code, _, err = chantier("take", found, "--epoch", 1)
    assert code == 0, err
    held = entry(found, "queued", kind="study", after=[below])
    waiter = entry("CR-103", "queued", after=[found])
    crs = [entry(below, "queued"), held, waiter]
    assert waits_for(crs, held, "series") == [f"{below} queued"]
    assert waits_for(crs, waiter, "series") == [f"{found} queued", f"{below} queued"]


def test_open_release_refuses_a_study(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    folder = study(repo, chantier, "Look into it")
    code, _, err = chantier("open", folder, "--release", 1, *FROM_AGENTS_MD)
    assert code != 0 and JOIN.format(cr="CR-101", kind="release") in err, err
    assert folder.is_dir()


def test_a_studys_driver_reads_its_card_and_hands_back_with_no_pr_and_no_worktree(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _ = opened(repo, chantier, monkeypatch)
    code, out, err = chantier("take", first, "--epoch", 1)
    assert code == 0, err
    assert f" brief study-driver {first} --lease 1 " in "\n".join(out)
    short, facts = brief_of(chantier, out)
    assert short[0].startswith(f'chantier study-driver for {first} "Look into it" of batch ')
    cr = record(repo)["crs"][0]
    wt = f"worktree: {cr['worktree']} (detached, the study Driver's own, removed at its end)"
    assert wt in facts and wt in short
    assert not [ln for ln in facts if ln.startswith(("writes:", "Team:", "Rewrites:"))]
    assert "not created yet" not in "\n".join(facts)
    line = (
        f"refused: {first} is a study: it opens no PR; its Driver hands back with "
        f"handback {first} ready <report> --no-pr"
    )
    for args in [
        ("round", first),
        ("ship", first, "https://github.com/o/r/pull/1"),
        ("gate", first, "scenario"),
        ("push", first),
        ("handback", first, "ready", "04-study-report.md"),
    ]:
        before = record(repo)
        code, _, err = chantier(*args)
        assert code != 0 and line in err, (args, err)
        assert record(repo) == before
    code, out, err = chantier("next", first)
    assert code == 0 and any("write the report" in ln for ln in out), (out, err)
    assert not Path(cr["worktree"]).exists()
    code, out, err = chantier("handback", first, "ready", "04-study-report.md", "--no-pr")
    assert code == 0, err
    found = record(repo)["crs"][0]
    assert found["status"] == "ready" and found["no_pr"].get("warnings", []) == []
    assert not any("verdict" in ln for ln in out), out
    # the review: the study's folder in `4-batch/` is read, a change's there is not
    its, other = (cr_directory(Repo.find(), c) for c in batch_of(repo).crs)
    assert its.parent.parent.name == "4-batch"
    code, out, err = chantier("brief", "study-reviewer", its)
    assert code == 0, err
    assert its.as_posix() in "\n".join(brief_facts(out))
    code, _, err = chantier("brief", "study-reviewer", other)
    assert code != 0 and "is not a CR folder" in err, err


def test_a_study_reads_no_verdict_on_its_page_or_in_the_history_and_a_change_does(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = opened(repo, chantier, monkeypatch)
    for cr in ids:
        assert chantier("take", cr, "--epoch", 1)[0] == 0
        code, _, err = chantier("handback", cr, "ready", "04-study-report.md", "--no-pr")
        assert code == 0, err

    def done_lines() -> list[str]:
        """Each CR's `Handed back` line of its `STATUS.md`."""
        found = []
        for c in batch_of(repo).crs:
            page = cr_directory(Repo.find(), c) / "STATUS.md"
            lines = page.read_text(encoding="utf-8").splitlines()
            found += [ln for ln in lines if "Handed back" in ln]
        return found

    note = ": findings ready, no PR: 04-study-report.md"
    expected = [f"- [x] Handed back{note}", f"- [x] Handed back no verdict{note}"]
    assert done_lines() == expected
    for cr in ids:
        code, _, err = chantier("order", "accept", cr, "--note", "ok")
        assert code == 0, err
    assert done_lines() == expected
    history = table_lines([cr_entry(c, {}) for c in batch_of(repo).crs])[-2:]
    said = 'done with no PR, "ok". Findings: 04-study-report.md'
    assert history == [f"- {ids[0]} {said}", f"- {ids[1]} {said}; verdict: no verdict"]


def stack_study(status: str, **fields: Any) -> tuple[Any, Any, Any]:
    c = entry("CR-1", status, kind="study", **fields)
    above = entry("CR-2", "ready", after=["CR-1"], pr="https://example.com/pr/2", branch="b2")
    return batch("stack", c, above), c, above


@pytest.mark.parametrize(
    ("status", "back", "waits"),
    [
        ("working", False, True),
        ("blocked", False, True),
        ("ready", True, False),
        ("done", True, False),
    ],
)
def test_a_study_stands_in_no_stack_and_a_cr_after_it_still_waits(
    status: str, back: bool, waits: bool
) -> None:
    d, _, above = stack_study(status, **({"no_pr": NoPr(**FOUND)} if back else {}))
    assert [x.id for x in chain(d)] == ["CR-2"]
    top = next_merge(d)
    assert top is not None and top.id == "CR-2"
    assert [x.id for x in _open_after(d, above)] == (["CR-1"] if waits else [])
    assert [x.id for x in board_open_after(d, above)] == (["CR-1"] if waits else [])
    assert [x.id for x in forming(d)] == ([] if waits else ["CR-2"])


def test_judge_names_the_study_and_its_report_and_no_model(tmp_path: Path) -> None:
    c = entry("CR-1", "ready", kind="study", no_pr=NoPr(**{**FOUND, "warnings": []}))
    ask = findings_ask(Repo(tmp_path, tmp_path / ".git", {}), batch("parallel", c), c)
    assert ask.startswith("findings-ready CR-1 slug") and "(" not in ask.split(";")[0]
    assert "a study; its report: " in ask and "x/1-slug/04-study-report.md;" in ask
    assert "verdict" not in ask and "claude" not in ask.lower()
    assert no_pr.verdict_words(c) == ""


def test_the_boards_excerpt_of_a_study_is_the_paragraph_after_its_kind_line() -> None:
    assert _first_paragraph("# T\n\nkind: study\n\nMeasure it.\n") == "Measure it."


def test_help_for_the_study_driver_lists_its_topics_and_not_the_qa_results(
    chantier: Chantier,
) -> None:
    code, out, err = chantier("help", "--for", "study-driver")
    assert code == 0, err
    names = {ln.split()[0].rstrip(":") for ln in out if ln.strip()}
    assert {"session-shell", "lease", "steering-messages"} <= names
    assert "qa-results" not in names


def test_on_t3code_the_users_pick_for_a_studys_review_is_the_start_blocks_model(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "t3code")
    folder = study(repo, chantier, "Look into it")
    held = block(chantier, "study-reviewer", str(folder), *offered("p/claude-opus-5-5"))
    assert any(ln.startswith("model: p/claude-opus-5-5 skipped=") for ln in held), held
