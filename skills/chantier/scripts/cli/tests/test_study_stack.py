"""A study's place in a stack and a series: none until the stack driver places its PR; what a CR
after it waits for, its base, the release that waits for its merge, and what `stack` says of a CR
that takes no place."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import Chantier, sh
from test_gate_carry import git_at
from test_no_pr_readers import FOUND, batch, entry
from test_place_base import REPO
from test_stack_hold import PR

from chantier.board.crs import _open_after as board_open_after
from chantier.board.crs import base_of
from chantier.commands.driver_checks import check_release_branch
from chantier.commands.stack_rows import stack_lines
from chantier.core.errors import ChantierError
from chantier.core.no_pr_record import NoPr
from chantier.core.repo import Repo
from chantier.stacks import _open_after, chain, forming, next_merge, stack_base, start_base

NONE_BACK: dict[str, Any] = {"no_pr": NoPr(**FOUND)}  # handed back with no PR
ASKING: dict[str, Any] = {"study_pr": True, "branch": "b1"}
SHIPPED: dict[str, Any] = {**ASKING, "pr": "https://example.com/pr/1"}


@pytest.mark.parametrize(
    ("status", "fields", "waits", "forms"),
    [
        ("working", {}, True, False),
        ("blocked", {}, True, False),
        ("ready", NONE_BACK, False, True),
        ("done", NONE_BACK, False, True),
        ("working", ASKING, True, False),
        ("ready", SHIPPED, True, True),  # open until its merge, and ready for the CR above
        ("merged", SHIPPED, False, True),
    ],
)
def test_a_study_stands_in_no_stack_and_a_cr_after_it_still_waits(
    status: str, fields: dict[str, Any], waits: bool, forms: bool
) -> None:
    c = entry("CR-1", status, kind="study", **fields)
    above = entry("CR-2", "ready", after=["CR-1"], pr="https://example.com/pr/2", branch="b2")
    d = batch("stack", c, above)
    assert [x.id for x in chain(d)] == ["CR-2"]
    top = next_merge(d)
    assert top is not None and top.id == "CR-2"
    assert [x.id for x in _open_after(d, above)] == (["CR-1"] if waits else [])
    assert [x.id for x in board_open_after(d, above)] == (["CR-1"] if waits else [])
    assert [x.id for x in forming(d)] == (["CR-2"] if forms else [])
    # the base of the study and of the CR after it is the default branch: never the study's
    series = d.model_copy(update={"mode": "series"})
    for x in (c, above):
        assert base_of(d, x, REPO)["on"] == base_of(series, x, REPO)["on"] == "main"
        assert stack_base(d, x, REPO) == start_base(series, x, REPO) == "main"


@pytest.mark.parametrize("change", [False, True], ids=["no change under", "a change under"])
def test_a_release_in_an_ordered_batch_waits_for_the_merge_of_a_study_with_a_pr(
    repo: Path, change: bool
) -> None:
    under = [entry("CR-2", "ready", order=2, branch="b2")] if change else []
    after = ["CR-1", *(x.id for x in under)]
    release = entry("CR-3", "queued", kind="release", order=3, after=after)
    found = Repo.find()
    for mode in ("stack", "series"):
        for status, fields in [("merged", SHIPPED), ("done", NONE_BACK), ("ready", NONE_BACK)]:
            c = entry("CR-1", status, kind="study", order=1, **{**ASKING, **fields})
            check_release_branch(found, batch(mode, c, *under, release), release)
        c = entry("CR-1", "ready", kind="study", order=1, **SHIPPED)
        with pytest.raises(ChantierError, match=r"CR-1 is a study with a PR.*merge it first"):
            check_release_branch(found, batch(mode, c, *under, release), release)
        c = entry("CR-1", "blocked", kind="study", order=1, **SHIPPED)  # not ready: its drop
        with pytest.raises(ChantierError, match=r"CR-1 is a study.*`order drop CR-1 "):
            check_release_branch(found, batch(mode, c, *under, release), release)


@pytest.mark.parametrize("kind", ["study", "pruning"])
def test_a_study_or_pruning_cr_the_stack_driver_placed_stands_in_the_chain(kind: str) -> None:
    c = entry("CR-1", "ready", kind=kind, order=1, stacked=True, **SHIPPED)
    fields: dict[str, Any] = {"order": 2, "stacked": True, "after": ["CR-1"], "branch": "b2"}
    above = entry("CR-2", "ready", pr="https://example.com/pr/2", **fields)
    d = batch("stack", c, above)
    assert [x.id for x in chain(d)] == ["CR-1", "CR-2"]
    assert stack_base(d, c, REPO) == "main" and stack_base(d, above, REPO) == "b1"
    assert base_of(d, above, REPO)["on"] == "CR-1"


@pytest.mark.parametrize(
    ("kept", "told"),
    [
        ({}, True),
        ({"held": "O-1"}, False),
        ({"parked": "2026-12-01T10:00:00Z", "status": "blocked"}, False),
    ],
    ids=["in order", "waiting with a held CR", "waiting with a parked CR"],
)
def test_a_study_waiting_with_a_held_or_parked_cr_is_not_told_to_be_named(
    repo: Path, kept: dict[str, Any], told: bool
) -> None:
    under = entry("CR-1", order=1, branch="b0", **{"status": "working", **kept})
    c = entry("CR-2", "ready", kind="study", order=2, after=["CR-1"], **SHIPPED)
    lines = stack_lines(Repo.find(), "batch-01", batch("stack", under, c))
    assert any(x.startswith("not in the chain: CR-2 ") for x in lines) is told


def test_a_release_starts_over_a_placed_study_only_when_its_branch_holds_it(repo: Path) -> None:
    sh("git", "checkout", "-q", "-b", "b1", cwd=repo)
    git_at(repo, "commit", "-q", "--allow-empty", "-m", "study")
    held = sh("git", "rev-parse", "HEAD", cwd=repo)
    sh("git", "branch", "b2", cwd=repo)
    git_at(repo, "commit", "-q", "--allow-empty", "-m", "later")
    lost = sh("git", "rev-parse", "HEAD", cwd=repo)
    under = entry("CR-2", "ready", order=2, stacked=True, branch="b2")
    release = entry("CR-3", "queued", kind="release", order=3, after=["CR-1", "CR-2"])
    found = Repo.find()
    fields: dict[str, Any] = {"kind": "study", "order": 1, "stacked": True, **SHIPPED}
    c = entry("CR-1", "ready", head=held, **fields)
    check_release_branch(found, batch("stack", c, under, release), release)
    c = entry("CR-1", "ready", head=lost, **fields)
    with pytest.raises(ChantierError, match=r"b2 does not hold CR-1's head"):
        check_release_branch(found, batch("stack", c, under, release), release)


def test_stack_prints_the_chains_order_and_names_the_crs_that_take_no_place(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b, c = open_batch(repo, chantier, monkeypatch, "A", "B", "C", args=("--mode", "stack"))
    data = record(repo)
    for i, x in enumerate(data["crs"], 1):
        x.update(status="ready", order=i, branch=f"b/{i}", pr=f"{PR}{i}", pr_base="main")
    data["crs"][1].update(kind="study", pr=None)
    write_record(repo, data)
    code, out, err = chantier("stack", a, b, c)
    assert code == 0, err
    assert out[:2] == [f"stack order: {a} → {c}", f"not in the chain: {b} (study with no PR)"]
    assert not record(repo)["crs"][1].get("stacked")
    data = record(repo)
    data["crs"][1].update(pr=f"{PR}2", study_pr=True)
    write_record(repo, data)
    want = f'not in the chain: {b} (study, PR {PR}2 on main): name it in "stack <cr>…" to place it'
    assert want in chantier("stack")[1]
    code, out, err = chantier("stack", a, b, c)
    assert code == 0, err
    assert out[0] == f"stack order: {a} → {b} → {c}" and want not in chantier("stack")[1]
