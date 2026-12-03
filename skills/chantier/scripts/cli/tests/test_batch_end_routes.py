"""The other routes of the end-of-batch cleanup: `pause` and `agents set stack -` clean the
merged CRs once every CR has ended, and `order merged` clears the agent of a CR that handed back."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, host, record, write_record
from conftest import Chantier, sh
from test_batch_end import cr, exists, handed_back, merge, patch, started

from chantier.commands import tidy
from chantier.commands.activity import _event_ages
from chantier.commands.cost.breakdown import _cr_agents
from chantier.core.records import EventRecord, read_events
from chantier.core.repo import Repo


@pytest.mark.parametrize("case", ["handed-back", "not-handed-back", "release"])
def test_order_merged_clears_the_agent_of_a_cr_that_handed_back_only(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    first, last = started(repo, chantier, monkeypatch, 2, 2)
    assert chantier("agents", "set", first, "agent-x", "--epoch", 1)[0] == 0
    if case == "handed-back":
        handed_back(repo, first)
    if case == "release":
        handed_back(repo, first)
        patch(repo, first, kind="release", status="ready", pr="https://example.com/pr/1")
    batch_id = record(repo)["id"]
    owners = (_cr_agents(Repo.find(), batch_id), _event_ages(read(repo))[1])
    assert owners == ({"agent-x": first}, {"agent-x": first})
    assert merge(chantier, first)[0] == 0
    cleared = case == "handed-back"
    assert cr(repo, first)["agent"] == (None if cleared else "agent-x")
    events = [e for e in read(repo) if e.kind == "agent" and e.cr == first]
    assert [e.agent for e in events] == (["agent-x", None] if cleared else ["agent-x"])
    # who ran the CR stays in the history `activity` and `cost` read
    assert (_cr_agents(Repo.find(), batch_id), _event_ages(read(repo))[1]) == owners
    if case == "release":
        return
    code, out, _ = merge(chantier, last)
    assert code == 0 and record(repo)["status"] == "paused"
    assert (f"cleanup: {first} kept: agent agent-x still held" in out) is not cleared
    assert exists(repo, first) == ((False, False) if cleared else (True, True))


def read(repo: Path) -> list[EventRecord]:
    return read_events(Repo.find().store, changes(repo) / "4-batch")


STACK = ("--mode", "stack")


def test_the_stack_drivers_clear_cleans_and_pause_finds_them_gone(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = started(repo, chantier, monkeypatch, 2, 2, *STACK)
    assert chantier("agents", "set", "stack", "stack-1", "--epoch", 1)[0] == 0
    for cr_id in ids:
        code, out, err = merge(chantier, cr_id)
        assert code == 0, err
        assert not any(line.startswith("cleanup:") for line in out)
    assert any("not paused: " in line and "stack driver stack-1" in line for line in out)
    code, out, err = chantier("agents", "set", "stack", "-", "--epoch", 1)
    assert code == 0, err
    assert out[0] == "stack → None" and len(out) == 1 + len(ids)
    for cr_id, line in zip(ids, out[1:], strict=True):
        assert line.startswith(f"cleanup: {cr_id} worktree") and line.endswith("removed")
        assert exists(repo, cr_id) == (False, False)
    assert not any("still held" in line or line.startswith("next:") for line in out)
    assert record(repo)["status"] == "running"
    code, out, err = chantier("pause", "--epoch", 1)
    assert code == 0, err
    assert out[: len(ids)] == [f"cleanup: {c} worktree and branch already gone" for c in ids]
    assert out[len(ids)].startswith(f"paused {record(repo)['id']}")
    assert record(repo)["status"] == "paused"
    assert not any(line.startswith(("next:", "kept:")) for line in out)


@pytest.mark.parametrize("count", [2, 1], ids=["paused", "running"])
def test_a_t3_stack_leaves_no_worktree_and_a_repeated_order_merged_records_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    """A stack on T3 Code, steered by a Foreman: every Driver handed back, the stack driver
    cleared, then the Chief of Staff's `order merged`, bottom first, of the first `count` CRs."""
    ids = started(repo, chantier, monkeypatch, 2, 2, *STACK)
    write_record(repo, {**record(repo), "host": "t3code"})
    host(monkeypatch, "t3code")
    assert chantier("agents", "set", "stack", "stack-1", "--epoch", 1)[0] == 0
    for cr_id in ids:
        agent = f"thread:delegated-task:command%3Amcp%3A{cr_id}"
        assert chantier("agents", "set", cr_id, agent, "--epoch", 1)[0] == 0
        handed_back(repo, cr_id)
        patch(repo, cr_id, status="ready")
    assert chantier("agents", "set", "stack", "-", "--epoch", 1)[0] == 0
    merged, out = ids[:count], []
    for cr_id in merged:
        code, lines, err = merge(chantier, cr_id, own=False)
        assert code == 0, err
        out += lines
    assert [cr(repo, c)["agent"] for c in merged] == [None] * count
    assert record(repo)["status"] == ("paused" if merged == ids else "running")
    if merged == ids:
        assert [exists(repo, c) for c in ids] == [(False, False)] * len(ids), out
        assert not any("kept:" in line or "still held" in line for line in out)

    def state() -> list[bytes]:
        return [
            (changes(repo) / "4-batch" / f).read_bytes() for f in ("batch.json", "events.jsonl")
        ]

    before = state()
    for cr_id in merged:
        for own in (False, True):
            code, lines, err = merge(chantier, cr_id, own)
            assert code == 0, err
            assert lines[0] == f"{cr_id} already merged"
            assert not any(line.startswith("[chief-of-staff→foreman]") for line in lines), lines
    assert state() == before


@pytest.mark.parametrize("case", ["clean", "dirty", "race"])
def test_pause_cleans_the_merged_crs_outside_the_lock_before_it_pauses(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    first, last = started(repo, chantier, monkeypatch, 2, 2)
    for cr_id in (first, last):  # merged in the record: no end-of-batch trigger fired
        patch(repo, cr_id, status="merged")
    if case == "dirty":
        (Path(cr(repo, first)["worktree"]) / "wip.txt").write_text("uncommitted\n")
    if case == "race":  # an order added between the two checks
        clean = tidy.clean_merged

        def then_an_order(*a: Any) -> tuple[list[str], list[str]]:
            done = clean(*a)
            assert chantier("order", "note", "--note", "think about it")[0] == 0
            return done

        monkeypatch.setattr(tidy, "clean_merged", then_an_order)
    code, out, err = chantier("pause", "--epoch", 1)
    removed = [f"cleanup: {c} worktree" for c in (first, last)]
    if case == "race":
        assert code != 0 and "cannot pause" in err and "orders pending O-" in err
        assert all(any(r in line for line in err.splitlines()) for r in removed), err
        assert err.index("cleanup:") < err.index("cannot pause")
        assert record(repo)["status"] == "running"
        assert exists(repo, first) == (False, False)
        return
    assert code == 0, err
    paused = next(i for i, line in enumerate(out) if line.startswith("paused "))
    assert all(line.startswith("cleanup:") for line in out[:2]) and paused >= len(removed)
    assert record(repo)["status"] == "paused"
    assert not any(line.startswith("next:") for line in out)
    assert exists(repo, last) == (False, False)
    if case == "dirty":
        assert any(line.startswith(removed[0]) and "not removed:" in line for line in out)
        assert exists(repo, first) == (True, True) and out[2].startswith("kept: remove them")
    else:
        assert exists(repo, first) == (False, False) and paused == len(removed)


@pytest.mark.parametrize("cause", ["not-merged", "order", "stack"])
def test_a_refused_pause_cleans_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, cause: str
) -> None:
    first, last = started(repo, chantier, monkeypatch, 2, 2)
    patch(repo, first, status="merged")
    if cause != "not-merged":
        patch(repo, last, status="merged")
    if cause == "order":
        assert chantier("order", "note", "--note", "think about it")[0] == 0
    if cause == "stack":
        write_record(repo, {**record(repo), "stack_agent": "stack-1"})
    code, out, err = chantier("pause", "--epoch", 1)
    assert code != 0 and "cannot pause" in err
    assert "cleanup:" not in err and not any("cleanup:" in line for line in out)
    assert exists(repo, first) == (True, True) and exists(repo, last) == (True, True)


@pytest.mark.parametrize("case", ["not-merged", "pending", "paused"])
def test_the_stack_drivers_clear_says_one_line_when_the_batch_has_not_ended(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    first, last = started(repo, chantier, monkeypatch, 2, 2, *STACK)
    assert chantier("agents", "set", "stack", "stack-1", "--epoch", 1)[0] == 0
    patch(repo, first, status="merged")
    if case != "not-merged":
        patch(repo, last, status="merged")
    if case == "pending":
        assert chantier("order", "note", "--note", "think about it")[0] == 0
    if case == "paused":
        write_record(repo, {**record(repo), "stack_agent": None})
        assert chantier("pause", "--epoch", 1)[0] == 0
        sh("git", "worktree", "add", "-q", cr(repo, first)["worktree"], "HEAD", cwd=repo)
    code, out, err = chantier("agents", "set", "stack", "-", "--epoch", 1)
    assert code == 0, err
    assert out == ["stack → None"]
    assert Path(cr(repo, first)["worktree"]).exists()
