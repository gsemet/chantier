"""A study (`kind: study` in its specification) runs in a Researcher session, in no batch: what
refuses one, what a batch an earlier version recorded with one still does, the Researcher's and the
Study reviewer's briefs, and a study's three ends."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pytest
from batch_helpers import FROM_AGENTS_MD, batch_of, changes, host, prepared, record, write_record
from conftest import SKILL, Chantier, Surface
from release_world import join
from test_driver_prompt import brief_facts, brief_path, prompt_of
from test_model_lists import block, offered
from test_no_pr_readers import FOUND, batch, entry

from chantier.board.backlog import _first_paragraph
from chantier.commands import wait_view
from chantier.commands.brief_start import MARK
from chantier.core import no_pr
from chantier.core.no_pr_record import NoPr
from chantier.core.repo import Repo
from chantier.forge import batch_prs
from chantier.forge.waits import Waits
from chantier.history import cr_entry, table_lines
from chantier.lifecycle.stages import cr_directory
from chantier.rails import waits_for
from chantier.status.judge_words import findings_ask

WAY_OUT = (
    "a batch runs no study: run it in a Researcher session (/chantier:researcher {folder}), or "
    "remove the line if it is a change"
)
JOIN = "refused: {folder} is a study (kind: study in its specification); " + WAY_OUT
RECORDED = (
    "{cr} is a study, and a batch runs no study: `order drop {cr} --note P1..P4` on the user's "
    "word, then run it in a Researcher session (/chantier:researcher {folder})"
)
REPORT = "04-study-report.md"
NO_EFFECT = "`pr: yes` has no effect on any CR"


def study(repo: Path, chantier: Chantier, title: str) -> Path:
    folder = prepared(repo, chantier, title)
    spec = f"# {title}\n\nkind: study\n\nMeasure it.\n"
    (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
    return folder


def files(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}


def recorded(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, **fields: Mapping[str, object]
) -> list[str]:
    """A batch an earlier version recorded with studies: CR-101 to CR-103, each `crN=` of `fields`
    written over that CR's record, the seat taken."""
    host(monkeypatch)
    folders = [prepared(repo, chantier, t) for t in ("Look into it", "Measure it", "Change it")]
    code, _, err = chantier("open", *folders, *FROM_AGENTS_MD)
    assert code == 0, err
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    data = record(repo)
    for n, held in enumerate(data["crs"], 1):
        held.update(fields.get(f"cr{n}", {}))
    write_record(repo, data)
    return [c["id"] for c in data["crs"]]


def test_no_batch_takes_a_study_and_it_joins_once_its_line_is_gone(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    folder = study(repo, chantier, "Look into it")
    other = prepared(repo, chantier, "Change it")
    said = JOIN.format(folder=folder.name)
    before = files(folder)
    for words in ([folder, other], [folder, "--release", 1]):
        code, _, err = chantier("open", *words, *FROM_AGENTS_MD)
        assert code != 0 and said in err, err
        assert files(folder) == before and other.is_dir()
    code, _, err = chantier("open", other, *FROM_AGENTS_MD)
    assert code == 0, err
    data = record(repo)
    data["crs"][0]["kind"] = "release"  # a fix is filed for a release
    write_record(repo, data)
    for added in (
        ("order", "add", "--note", folder),
        ("order", "add", "--fix-for", "CR-101", "--note", folder),
    ):
        code, _, err = chantier(*added)
        assert code != 0 and said in err, (added, err)
        assert record(repo) == data and files(folder) == before
    (folder / "03-change-spec.md").write_text("# Look into it\n\nChange it.\n", encoding="utf-8")
    assert join(repo, chantier, "Plain")[0] == "CR-102"
    code, _, err = chantier("order", "add", "--note", folder)
    assert code == 0, err
    assert record(repo)["crs"][-1]["kind"] == "change"


def test_a_recorded_study_starts_nothing_and_still_leaves_the_batch(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = {**FOUND, "warnings": [], "verdict": ""}  # a study has no verdict
    ready = {"kind": "study", "status": "ready", "no_pr": seen}
    first, second, third = recorded(repo, chantier, monkeypatch, cr1={"kind": "study"}, cr2=ready)
    folder = cr_directory(Repo.find(), batch_of(repo).crs[0]).name
    way_out = RECORDED.format(cr=first, folder=folder)
    before = record(repo)
    for words in (
        ("take", first, "--epoch", 1),
        ("round", first),
        ("brief", "cr-driver", first, "--lease", 1),
    ):
        code, _, err = chantier(*words)
        assert code != 0 and f"refused: {way_out}" in err, (words, err)
    assert record(repo) == before
    code, out, err = chantier("next", first)
    assert code == 0 and out == [f"next: {way_out}"], (out, err)
    code, out, err = chantier("next", "--epoch", 1)  # the way out, and no `take` of a study
    assert code == 0 and [ln for ln in out if first in ln] == [f"due: {way_out}"], (out, err)
    for left in (
        ("order", "drop", first, "--note", "P2"),
        ("order", "accept", second, "--note", "ok"),
        ("order", "drop", third, "--note", "P2"),
    ):
        code, _, err = chantier(*left)
        assert code == 0, (left, err)
    done = table_lines([cr_entry(batch_of(repo).crs[1], {})])[-1]
    assert done == f'- {second} done with no PR, "ok". Findings: {FOUND["findings"]}'
    code, out, err = chantier("close", "--unpriced", "--yes")
    assert code == 0, (out, err)


PAST = "2020-01-01T00:00:00Z"
PR = "https://example.com/pr/1"
WAIT = {"id": "W-1", "type": "merge", "ref": "PR 9", "since": PAST, "cleared_at": PAST}
LAPSED = {"n": 1, "taken": PAST, "renewed": PAST, "expires": PAST, "ended": None}
BLOCKED = {"status": "blocked", "blocked_reason": "question: which one", "waits": [WAIT]}


@pytest.mark.parametrize(
    "held",
    [
        BLOCKED,
        {**BLOCKED, "blocked_reason": "waits: the fix"},
        {"status": "blocked", "blocked_reason": "unheld: order O-1"},
        {"status": "blocked", "blocked_reason": "parked: PR 9", "parked": PAST, "waits": [WAIT]},
        {"status": "working", "lease": LAPSED},
    ],
    ids=["cleared wait", "waits", "unheld", "parked", "lease not confirmed"],
)
def test_nothing_offers_to_take_or_merge_a_recorded_study_not_ready(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, held: dict[str, object]
) -> None:
    first = recorded(repo, chantier, monkeypatch, cr1={"kind": "study", **held})[0]
    folder = cr_directory(Repo.find(), batch_of(repo).crs[0]).name
    way_out = RECORDED.format(cr=first, folder=folder)
    code, out, err = chantier("next", first)
    assert code == 0 and out == [f"next: {way_out}"], (out, err)
    code, out, err = chantier("next", "--epoch", 1)
    assert code == 0 and [ln for ln in out if first in ln] == [f"due: {way_out}"], (out, err)
    code, _, err = chantier("take", first, "--epoch", 1)  # with no `--note`: none is asked for
    assert code != 0 and f"refused: {way_out}" in err, err
    code, out, err = chantier("judge", first, "--epoch", 1)  # a working CR words nothing
    assert held["status"] == "working" or f"no ask: {way_out}" in out, (out, err)
    assert not [ln for ln in out if ln.startswith(("ask:", "decide:"))], out
    code, out, err = chantier("status")
    assert code == 0, err
    said = [ln for ln in out if first in ln]
    assert not [ln for ln in said if "take it back" in ln or "`take " in ln], said
    assert not [ln for ln in said if "help merge" in ln or "to take back" in ln], said


def test_no_wait_cleared_line_tells_to_take_a_recorded_study_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    wait = {**WAIT, "cleared_at": None, "link": "https://github.com/o/r/pull/9"}
    study = entry("CR-1", "blocked", kind="study", waits=[wait])
    asking = entry("CR-3", "ready", kind="study", study_pr=True, pr=PR, waits=[wait])
    d = batch("parallel", study, entry("CR-2", "blocked", waits=[wait]), asking)
    assert wait_view.open_keys(d) == {("CR-2", "W-1"), ("CR-3", "W-1")}  # `status`
    monkeypatch.setattr(batch_prs, "followed_batch", lambda _: d)
    watched = Waits().collect(Repo(tmp_path, tmp_path / ".git", {}))  # the watcher's event
    assert [i.by for i in watched] == ["b CR-2 W-1", "b CR-3 W-1"]  # one ready keeps its merge's


def test_a_recorded_study_ready_with_a_pr_keeps_its_merge_ask_and_its_merge(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    ready = {"status": "ready", "branch": "b1", "pr": PR, "pr_draft": False, "head": "a" * 40}
    asking = {"kind": "study", "study_pr": True, **ready}
    beside = {**ready, "branch": "b2", "pr": "https://example.com/pr/2"}
    first, second, _ = recorded(repo, chantier, monkeypatch, cr1=asking, cr2=beside)
    folder = cr_directory(Repo.find(), batch_of(repo).crs[0])
    delivered = "\n## Delivered by the PR\n\n- `evals/bench.py`: the harness\n"
    spec = f"# T\n\nkind: study\npr: yes\n\nMeasure it.\n{delivered}"
    (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
    asked = f"ready-to-merge {first} "
    code, out, err = chantier("next", first)
    assert code == 0 and out == ["next: The merge, then the archive."], (out, err)
    code, out, err = chantier("next", "--epoch", 1)
    assert code == 0 and any(f"{first} handed back ready-to-merge, no ask yet" in ln for ln in out)
    code, out, err = chantier("status")
    back = [ln for ln in out if ln.startswith("handed back: ") and first in ln]
    assert code == 0 and len(back) == 1 and f"ready to merge {first}" in back[0], (out, err)
    assert PR in back[0] and "`help merge`" in back[0] and "long gate" in back[0], back
    code, out, err = chantier("judge", first, "--epoch", 1)
    assert code == 0, err
    ask = next(ln for ln in out if ln.startswith("ask: "))
    assert ask.startswith(f"ask: {asked}") and PR in ask, ask
    assert f"{REPORT}; delivered by the PR: evals/bench.py;" in ask, ask
    assert back[0] in out and not [ln for ln in out if "order drop" in ln or "`take " in ln], out
    code, out, err = chantier("judge", first, "--epoch", 1, "--record")
    assert code == 0 and asked in record(repo)["asks"][-1]["text"], (out, err)
    code, out, err = chantier("conflicts", second, "--epoch", 1)
    assert code == 0 and any(ln.startswith(f"{second} x {first}: ") for ln in out), (out, err)
    for words in (("take", first, "--epoch", 1), ("handback", first, "ready", PR)):
        code, _, err = chantier(*words)
        assert code != 0 and "is a study" in err and "order drop" not in err, (words, err)
        assert PR in err and f"`order merged {first}`" in err, (words, err)
    code, _, err = chantier("order", "merged", first)
    assert code == 0 and record(repo)["crs"][0]["status"] == "merged", err


def test_the_refusals_on_a_study_handed_back_with_no_pr_name_its_acceptance(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = {**FOUND, "warnings": [], "verdict": ""}
    ready = {"kind": "study", "status": "ready", "no_pr": seen}
    first = recorded(repo, chantier, monkeypatch, cr1=ready)[0]
    for words in (
        ("take", first, "--epoch", 1),
        ("handback", first, "ready", REPORT, "--no-pr"),
        ("handback", first, "blocked", "question: which one"),
    ):
        code, _, err = chantier(*words)
        assert code != 0 and f"`order accept {first}`" in err, (words, err)
        assert "order drop" not in err, (words, err)


def test_a_recorded_studys_round_and_wait_read_as_before(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    working = {"kind": "study", "study_pr": True, "status": "working", "phase": "study", "round": 1}
    recorded(repo, chantier, monkeypatch, cr1=working)
    code, out, err = chantier("status")
    assert code == 0 and any("study r1" in ln for ln in out), (out, err)
    # in a series a study waits for its own `after` alone, and the CRs above wait for it
    below, held = entry("CR-101", "queued"), entry("CR-102", "queued", kind="study")
    held.after = [below.id]
    waiter = entry("CR-103", "queued", after=[held.id])
    crs = [below, held, waiter]
    assert waits_for(crs, held, "series", frozenset()) == ["CR-101 queued"]
    assert waits_for(crs, waiter, "series", frozenset()) == ["CR-102 queued", "CR-101 queued"]


def test_validate_names_a_study_line_and_a_stray_pr_line_but_not_a_done_study(
    repo: Path, chantier: Chantier
) -> None:
    asking = study(repo, chantier, "Look into it")
    stray = prepared(repo, chantier, "Change it")
    (stray / "03-change-spec.md").write_text("# Change it\n\npr: yes\n", encoding="utf-8")
    over = study(repo, chantier, "Over and done")
    assert chantier("triage", over, "--done", "--note", "kept")[0] == 0
    code, out, err = chantier("validate")
    assert code == 0, err
    gaps = [ln for ln in out if "`kind: study`" in ln or "`pr: yes`" in ln]
    named = sorted(ln.partition("/03-change-spec.md: ")[2] for ln in gaps)
    assert named == ["`kind: study`: " + WAY_OUT.format(folder=asking.name), NO_EFFECT], out
    assert any(stray.name in ln and NO_EFFECT in ln for ln in gaps), out


def test_judge_names_the_study_and_its_report_and_no_model(tmp_path: Path) -> None:
    c = entry("CR-1", "ready", kind="study", no_pr=NoPr(**{**FOUND, "warnings": []}))
    ask = findings_ask(Repo(tmp_path, tmp_path / ".git", {}), batch("parallel", c), c)
    assert ask.startswith("findings-ready CR-1 slug") and "(" not in ask.split(";")[0]
    assert "a study; its report: " in ask and f"x/1-slug/{REPORT};" in ask
    assert "verdict" not in ask and "claude" not in ask.lower()
    assert no_pr.verdict_words(c) == ""


def test_the_boards_excerpt_of_a_study_is_the_paragraph_after_its_kind_line() -> None:
    assert _first_paragraph("# T\n\nkind: study\n\nMeasure it.\n") == "Measure it."


@pytest.mark.parametrize("where", ["none", "inbox", "backlog"])
def test_the_researchers_brief_holds_its_card_title_worktrees_and_folder(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    host(monkeypatch)
    words: list[Path] = []
    if where != "none":
        folder = prepared(repo, chantier, "Look into it")
        if where == "backlog":
            assert chantier("triage", folder, "--priority", "P2")[0] == 0
            folder = next(changes(repo).glob(f"2-backlog/P2/{folder.name}"))
        words = [folder]
    code, out, err = chantier("brief", "researcher", *words)
    assert code == 0, err
    text = brief_path(out).read_text(encoding="utf-8")
    card = (SKILL / "references" / "researcher.md").read_text(encoding="utf-8")
    assert text.startswith(card.rstrip("\n") + "\n\n=== floor\n")
    facts = brief_facts(out)
    slug = words[0].name if words else "<slug>"
    assert any(ln.startswith("session title: ") and "Researcher" in ln for ln in facts)
    assert any(ln.startswith("worktrees: ") and f"study-{slug}[-<n>]" in ln for ln in facts)
    held = [ln for ln in facts if ln.startswith("CR folder: ")]
    assert held == ([f"CR folder: {words[0].as_posix()}"] if words else [])
    assert not [ln for ln in facts if ln.startswith(("issue", "budget", "comments"))], facts


@pytest.mark.parametrize("stage", ["inbox", "backlog"])
def test_the_study_reviewer_reads_a_study_folder_with_no_specification(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    host(monkeypatch)
    folder = prepared(repo, chantier, "Look into it")
    (folder / "03-change-spec.md").unlink()
    if stage == "backlog":
        assert chantier("triage", folder, "--priority", "P2")[0] == 0
        folder = next(changes(repo).glob(f"2-backlog/P2/{folder.name}"))
    code, out, err = chantier("brief", "study-reviewer", folder)
    assert code == 0, err
    root = Repo.find().root.as_posix()
    first = f"chantier study-reviewer for the Researcher, in the project {root}."
    assert prompt_of(out)[0] == first
    assert folder.as_posix() in "\n".join(brief_facts(out))


def test_on_t3code_the_owners_pick_for_a_review_is_the_start_blocks_model(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "t3code")
    folder = prepared(repo, chantier, "Look into it")
    held = block(chantier, "study-reviewer", str(folder), *offered("p/claude-opus-5-6"))
    assert any(ln.startswith("model: p/claude-opus-5-6 skipped=") for ln in held), held


@pytest.mark.parametrize("host_name", ["claude", "copilot", "t3code"])
def test_a_chantier_yaml_sets_the_researchers_model_and_the_study_drivers_is_gone(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, host_name: str
) -> None:
    host(monkeypatch, host_name)
    model = "claude-sonnet-5.6" if host_name == "copilot" else "claude-sonnet-5-6"
    text = f"hosts:\n  {host_name}:\n    roles:\n      study-driver:\n        model: {model}\n"
    path = surface.clone / "chantier.yaml"
    path.write_text(text, encoding="utf-8")
    code, out, err = chantier("playbook")
    said = 'role "study-driver" is gone, ignored: set its models under "researcher"'
    assert code == 0 and any(said in ln for ln in out), (out, err)
    path.write_text(text.replace("study-driver", "researcher"), encoding="utf-8")
    words = [*offered(f"p/{model}"), "--provider", "p"] if host_name == "t3code" else []
    code, out, err = chantier("brief", "researcher", *words)
    assert code == 0, err
    held = out[out.index(MARK) + 1 :]
    assert any(ln.startswith("model: ") and model in ln for ln in held), held


@pytest.mark.parametrize("end", ["nothing", "one", "several"])
def test_a_study_ends_in_nothing_one_cr_or_several(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, end: str
) -> None:
    host(monkeypatch)
    code, _, err = chantier("file", "Why is it slow", "--title", "Why is it slow")
    assert code == 0, err
    folder = next(changes(repo).glob("1-inbox/*why-is-it-slow"))
    (folder / REPORT).write_text("# Report\n", encoding="utf-8")
    if end == "one":  # the study's folder becomes the CR, its report beside it
        spec = "# Make it fast\n\nCache it.\n"
        (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
        code, _, err = chantier("open", folder, *FROM_AGENTS_MD)
        assert code == 0, err
        kept = cr_directory(Repo.find(), batch_of(repo).crs[0])
        assert (kept / REPORT).is_file() and batch_of(repo).crs[0].kind == "change"
        return
    for title in ["Cache the reads", "Drop the scan"] if end == "several" else []:
        request = f"{title}: from {folder.name}, {REPORT}"
        code, _, err = chantier("file", request, "--title", title)
        assert code == 0, err
    code, _, err = chantier("triage", folder, "--done", "--note", "the owner's words")
    assert code == 0, err
    done = next(changes(repo).glob("5-archives/*why-is-it-slow"))  # no batch: archived
    assert (done / REPORT).is_file() and not folder.exists()
    filed = [p.name for p in changes(repo).glob("1-inbox/*")]
    assert len(filed) == (2 if end == "several" else 0), filed
