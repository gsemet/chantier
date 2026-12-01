"""The PRs page and releases: each release's place in the merge order, and a release CR whose PR
`order merged` moved to `merged_pr`, which the row still shows and a forge that sees it merged does
not report as a merge the record lacks."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import record, write_record
from conftest import Chantier
from release_world import PR, join, releases_after
from test_batch_end import patch
from test_board_prs import FIRST, LINK, Board, seen_lines, served

from chantier.board import prs
from chantier.board.crs import cr_rows, merge_order
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo


@pytest.fixture
def board(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> Board:
    return served(repo, chantier, monkeypatch)


@pytest.mark.parametrize(
    ("mode", "order"),
    [
        ("parallel", ("b", "a", "rel", "c")),  # the release right after the last CR it waits for
        ("series", ("a", "rel", "b", "c")),  # its place in the series, from the bottom
        ("stack", ("c", "b", "rel", "a")),  # the same places, read from the top
    ],
)
def test_the_page_merges_a_release_after_what_it_waits_for_and_not_last(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    order: tuple[str, ...],
) -> None:
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--mode", mode))
    patch(repo, rel, status="working", attempts=1)
    b, _ = join(repo, chantier, "Beta")
    c, _ = join(repo, chantier, "Gamma")
    ids = {"a": a, "rel": rel, "b": b, "c": c}
    for cr_id in ids.values():
        patch(repo, cr_id, status="ready", pr=PR, pr_draft=False, stacked=True)
    d = BatchRecord.model_validate(record(repo))
    rows = cr_rows(Repo.find(repo), d, [])
    handed_back = {b: "1", a: "2", c: "3", rel: "0"}
    for row in rows:
        row.update(to_review=True, handed_back_at=handed_back[row["cr"]])
    assert merge_order(d, rows) == [ids[x] for x in order]
    assert [x["cr"] for x in sorted(rows, key=lambda x: x["rank"])] == [a, rel, b, c]
    assert not any(x["apart"] for x in rows)


@pytest.mark.parametrize("release", [True, False])
def test_a_release_pr_merged_in_the_record_is_not_a_merge_the_record_lacks(
    board: Board, release: bool
) -> None:
    data = record(board.repo)
    first = data["crs"][0]
    if release:  # `order merged` moved the link to `merged_pr`; the release goes on, queued
        first.update(kind="release", status="queued", merged_pr=first["pr"], pr=None)
    write_record(board.repo, data)
    board.forge = {FIRST: {"state": "merged"}}
    row = board.rows()[board.ids[0]]
    if release:
        assert (row["state"], row["pr"], row["why"], row["disagrees"]) == (
            "merged",
            LINK.format(FIRST),
            None,
            None,
        )
        assert seen_lines(board) == []
    else:
        assert (row["why"], row["disagrees"]) == ("merged", prs.MERGED_NOT_RECORDED)
        assert len(seen_lines(board)) == 1
