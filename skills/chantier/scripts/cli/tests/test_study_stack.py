"""A study's place in a stack and a series: none, with or without a PR; what a CR after it waits
for, its base, and the release that waits for its merge."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_no_pr_readers import FOUND, batch, entry
from test_place_base import REPO

from chantier.board.crs import _open_after as board_open_after
from chantier.board.crs import base_of
from chantier.commands.driver_checks import check_release_branch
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
