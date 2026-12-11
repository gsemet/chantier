"""A study (`kind: study` in its specification, with or without `pr: yes`): how it joins, what its
Driver's brief says, what is refused on it, the steps of one that ends with a PR, and what `judge`,
the board and the reviewer read."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import FROM_AGENTS_MD, batch_of, host, prepared, record, write_record
from conftest import Chantier, sh
from release_world import join
from test_carry_ship import PR, judge, remote
from test_driver_prompt import PROJECT_SECTION, STEPS, brief_facts, brief_of
from test_gate_carry import commit
from test_model_lists import block, offered
from test_no_pr_readers import FOUND, batch, entry

from chantier.board.backlog import _first_paragraph
from chantier.commands import delivery
from chantier.core import no_pr
from chantier.core.no_pr_record import NoPr
from chantier.core.repo import Repo
from chantier.history import cr_entry, table_lines
from chantier.lifecycle.stages import cr_directory
from chantier.rails import waits_for
from chantier.status.judge_words import findings_ask

JOIN = "refused: {cr} is a study (kind: study in its specification); it cannot join as a {kind}"
DELIVERED = "\n## Delivered by the PR\n\n- `evals/bench.py`: the harness\n"


def study(repo: Path, chantier: Chantier, title: str, pr: bool = False) -> Path:
    folder = prepared(repo, chantier, title)
    marked, delivered = ("pr: yes\n", DELIVERED) if pr else ("", "")
    spec = f"# {title}\n\nkind: study\n{marked}\nMeasure it.\n{delivered}"
    (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
    return folder


def opened(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    *args: str,
    change_first: bool = False,
    pr: bool = False,
) -> list[str]:
    """A batch (parallel with no `args`) of a study (`pr`: one with a PR) and a change, the seat
    taken."""
    host(monkeypatch)
    folders = [
        study(repo, chantier, "Look into it", pr),
        prepared(repo, chantier, "Change it"),
    ]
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
        f'refused: {first} is a study with no PR (no "pr: yes" in its specification): its '
        f"Driver hands back with handback {first} ready <report> --no-pr"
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


def test_only_a_study_with_both_lines_records_study_pr_and_validate_names_a_stray_one(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    plain = study(repo, chantier, "Look into it")
    asking = study(repo, chantier, "Look and deliver", pr=True)
    stray = prepared(repo, chantier, "Change it")
    (stray / "03-change-spec.md").write_text("# Change it\n\npr: yes\n", encoding="utf-8")
    code, out, err = chantier("validate")
    assert code == 0, err
    said = [ln for ln in out if "`pr: yes` has no effect without a `kind: study` line" in ln]
    assert len(said) == 1 and stray.name in said[0], out
    code, _, err = chantier("open", plain, asking, stray, *FROM_AGENTS_MD)
    assert code == 0, err
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    assert [c.get("study_pr") for c in record(repo)["crs"]] == [None, True, None]
    code, _, err = chantier("order", "add", "--note", study(repo, chantier, "Later", pr=True))
    assert code == 0, err
    assert record(repo)["crs"][-1]["study_pr"] is True


@pytest.mark.parametrize("pr", [False, True])
def test_a_study_drivers_brief_holds_a_crs_lines_only_for_a_study_with_a_pr(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, pr: bool
) -> None:
    with (repo / "AGENTS.md").open("a", encoding="utf-8") as f:
        f.write(PROJECT_SECTION)
    first, _ = opened(repo, chantier, monkeypatch, pr=pr)
    code, out, err = chantier("take", first, "--epoch", 1)
    assert code == 0, err
    _, facts = brief_of(chantier, out)
    cr = record(repo)["crs"][0]
    tree = next(ln for ln in facts if ln.startswith("worktree: "))
    assert ("detached" in tree) == (not pr)
    on_default = f"worktree: {cr['worktree']} branch {cr['branch']} base origin/main"
    assert tree.startswith(on_default) == pr
    given = [ln.partition(":")[0] for ln in facts]
    assert [n in given for n in ("writes", "Team", "Rewrites", "workers")] == [pr] * 4
    if pr:
        team = next(ln for ln in facts if ln.startswith("Team: "))
        assert team.endswith(STEPS), team
        workers = next(ln for ln in facts if ln.startswith("workers: "))
        assert workers.endswith("(roles: inspector, verifier)"), workers
    code, out, err = chantier("next", first)
    assert code == 0, err
    steps = "`round " if pr else "answer the question in your detached worktree"
    assert any(steps in ln for ln in out), out


def test_a_study_with_a_pr_takes_a_crs_steps_to_a_hand_back_with_its_pr_and_report(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _ = opened(repo, chantier, monkeypatch, pr=True)
    assert chantier("take", first, "--epoch", 1)[0] == 0
    cr = record(repo)["crs"][0]
    wt = Path(cr["worktree"])
    sh("git", "worktree", "add", "-q", "-b", cr["branch"], cr["worktree"], "HEAD", cwd=repo)
    code, _, err = chantier("round", first, "--note", "round 1")
    assert code == 0, err
    assert record(repo)["crs"][0]["phase"] == "study"
    assert any("study r1" in ln for ln in chantier("status")[1])
    code, out, err = chantier("next", first)
    assert code == 0, err
    assert any("answer the question in your worktree" in ln for ln in out), out
    for args in [("push", first), ("gate", first, "scenario")]:  # refused, but not for a study
        assert "is a study" not in chantier(*args)[2], args
    base = sh("git", "rev-parse", "HEAD", cwd=repo)
    remote(repo, "main", base)
    head = commit(wt, "bench.py", "x\n", "bench")
    remote(repo, cr["branch"], head)
    monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
    code, _, err = chantier("ship", first, PR)
    assert code == 0, err
    back = ("handback", first, "ready", PR, "--no-gate", "docs only")
    before = record(repo)
    code, _, err = chantier(*back)
    assert code != 0 and "04-study-report.md is missing" in err and "verdict" in err, err
    assert record(repo) == before
    folder = cr_directory(Repo.find(), batch_of(repo).crs[0])
    (folder / "04-study-report.md").write_text("# Report\n", encoding="utf-8")
    code, _, err = chantier(*back)
    assert code != 0 and "verdict" in err and "04-study-report.md" not in err, err
    judge(repo, cr, head, base)
    code, out, err = chantier(*back)
    assert code == 0, err
    found = record(repo)["crs"][0]
    assert found["status"] == "ready" and found["pr"] == PR and "no_pr" not in found
    assert not any("findings ready" in ln for ln in out), out
    code, out, err = chantier("judge", first, "--epoch", 1)
    assert code == 0, err
    asked = next(ln for ln in out if ln.startswith("ask: "))
    assert "findings ready" not in asked and "04-study-report.md; delivered by the PR: " in asked
    assert "evals/bench.py" in asked, asked


def test_a_study_with_a_pr_handed_back_with_none_is_warned_and_reads_findings_ready(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _ = opened(repo, chantier, monkeypatch, pr=True)
    assert chantier("take", first, "--epoch", 1)[0] == 0
    code, out, err = chantier("handback", first, "ready", "04-study-report.md", "--no-pr")
    assert code == 0, err
    warned = f'{first}\'s specification asks for a PR ("pr: yes"); handed back with none'
    assert f"warning: {warned}" in out and f"{first} findings ready" in "\n".join(out), out
    assert record(repo)["crs"][0]["no_pr"]["warnings"] == [warned]
    for args in [("judge", first, "--epoch", 1), ("status",)]:
        code, out, err = chantier(*args)
        assert code == 0 and any(warned in ln for ln in out), (args, out, err)


def test_the_conflict_check_pairs_a_study_with_a_pr(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = opened(repo, chantier, monkeypatch, pr=True)
    data = record(repo)
    for n, cr in enumerate(data["crs"]):
        cr |= {"status": "ready", "pr": f"https://example.com/pr/{n}"}
    write_record(repo, data)
    code, out, err = chantier("conflicts", second, "--epoch", 1)
    assert code == 0, err
    assert any(ln.startswith(f"{second} x {first}: ") for ln in out), out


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


@pytest.mark.parametrize("host_name", ["claude", "copilot", "t3code"])
def test_a_study_with_a_pr_starts_its_inspector_and_verifier_as_a_change_does(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, host_name: str
) -> None:
    ids = opened(repo, chantier, monkeypatch, pr=True)
    write_record(repo, record(repo) | {"host": host_name})  # the batch's host is the record's
    host(monkeypatch, host_name)
    for cr in ids:
        assert chantier("take", cr, "--epoch", 1)[0] == 0
    words = []
    if host_name == "t3code":  # the one host where `brief` takes what the host offers
        words = [*offered("p/claude-sonnet-5-5"), "--provider", "p"]
    for role in ("inspector", "verifier"):
        asking, change = (block(chantier, role, cr, *words) for cr in ids)
        assert asking == change and any(ln.startswith("model: ") for ln in asking), asking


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
    assert {"session-shell", "lease", "steering-messages", "study-pr", "cr-path"} <= names
    assert "qa-results" not in names


def test_on_t3code_the_users_pick_for_a_studys_review_is_the_start_blocks_model(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "t3code")
    folder = study(repo, chantier, "Look into it")
    held = block(chantier, "study-reviewer", str(folder), *offered("p/claude-opus-5-5"))
    assert any(ln.startswith("model: p/claude-opus-5-5 skipped=") for ln in held), held
