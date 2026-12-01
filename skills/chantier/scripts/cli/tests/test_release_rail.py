"""`ship` refuses a head that still holds the changes of a CR which left the batch, or a release
that was abandoned, unmerged: its commits or a copy of their patch, each mark on its own, in any
mode. A head without them clears the mark."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import record, write_record
from conftest import Chantier, sh
from stack_world import Batch
from test_carry_ship import remote
from test_gate_carry import git_at
from test_stack_chain import World, build, push, refused


def as_series(w: World) -> None:
    """The same batch as a series: each CR started on its predecessor's branch."""
    data = record(w.repo)
    data["mode"] = "series"
    for below, c in zip(data["crs"], data["crs"][1:], strict=False):
        c.update(start_on=below["branch"], stacked=False)
    write_record(w.repo, data)


def as_parallel(w: World) -> None:
    """The same batch as a parallel one: C waits for the CR under it, and stands on no branch."""
    data = record(w.repo)
    data["mode"] = "parallel"
    for c in data["crs"]:
        c.update(stacked=False, start_on=None)
    data["crs"][2]["after"] = [data["crs"][1]["id"]]
    write_record(w.repo, data)


def stood_on_a_release(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    names: tuple[str, ...] = ("a", "rel", "c"),
) -> tuple[World, list[str]]:
    """A, a release that waits for A, then the CRs of `names`, each shipped on the one below it;
    their heads."""
    titles = tuple(f"Cr {x}" for x in names)
    w = build(repo, chantier, monkeypatch, Batch("rail-" + "-".join(names), titles))
    tips: list[str] = []
    for i, name in enumerate(names):
        if tips:
            git_at(w.wt(i), "reset", "-q", "--hard", tips[-1])
        tips.append(push(w, i, name))
        code, _, err = w.ship(i)
        assert code == 0, err
        if i == 0 and mode == "stack":
            assert chantier("stack", *(c["id"] for c in w.crs))[0] == 0
        if i == 0 and mode == "series":
            as_series(w)
    w.edit(0, status="ready")
    w.edit(1, kind="release", after=[w.crs[0]["id"]], status="ready")
    return w, tips


def gone(w: World, way: str) -> str:
    """The release abandoned, or dropped to the trash; its id."""
    release = str(w.crs[1]["id"])
    note = "trash"
    if way == "abandon":
        w.edit(1, release_actions=["published: v1"])
        note = "stop there"
    code, _, err = w.chantier("order", way, release, "--note", note)
    assert code == 0, err
    return release


def moved(w: World, i: int, base: str, *picks: str) -> str:
    """CR i's branch again on `base`, with these commits copied onto it, pushed; its head."""
    git_at(w.wt(i), "reset", "-q", "--hard", base)
    for pick in picks:
        git_at(w.wt(i), "cherry-pick", pick)
    head = sh("git", "rev-parse", "HEAD", cwd=w.wt(i))
    remote(w.repo, w.crs[i]["branch"], head)
    return head


@pytest.mark.parametrize(
    ("mode", "way"),
    [("stack", "drop"), ("stack", "abandon"), ("series", "drop"), ("series", "abandon")],
)
def test_ship_refuses_the_releases_changes_until_a_head_without_them(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str, way: str
) -> None:
    w, (a, release_head, c_head) = stood_on_a_release(repo, chantier, monkeypatch, mode)
    release, c = gone(w, way), w.crs[2]["id"]
    assert [x["release"] for x in w.cr(2)["carries"]] == [release]
    why = "was abandoned" if way == "abandon" else "left the batch"
    refused(w, 2, f"{c}: its head {c_head[:7]} still holds changes of {release}, which {why}")

    git_at(w.wt(2), "reset", "-q", "--hard", a)
    (w.wt(2) / "pad.txt").write_text("pad\n", encoding="utf-8")
    git_at(w.wt(2), "add", "pad.txt")
    git_at(w.wt(2), "commit", "-q", "-m", "pad")
    pad = sh("git", "rev-parse", "HEAD", cwd=w.wt(2))
    moved(w, 2, pad, release_head, c_head)  # the release's patch under another commit
    refused(w, 2, f"still holds changes of {release}")

    head = moved(w, 2, a, c_head)
    code, _, err = w.ship(2)
    assert code == 0, err
    assert "carries" not in w.cr(2) and w.cr(2)["head"] == head


@pytest.mark.parametrize(("mode", "way"), [("stack", "drop"), ("series", "abandon")])
def test_a_cr_below_that_still_carries_the_release_excuses_none_of_its_commits(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str, way: str
) -> None:
    names = ("a", "rel", "b", "c")
    w, (a, _, b_head, c_head) = stood_on_a_release(repo, chantier, monkeypatch, mode, names)
    release, b, c = gone(w, way), w.crs[2]["id"], w.crs[3]["id"]
    # C stands on B's recorded head, which still holds the release's commit
    refused(
        w,
        3,
        f"{c}: its head {c_head[:7]} still holds changes of {release}",
        f"{b} under it carries them too",
        f"rebase this CR onto {w.crs[2]['branch']}",
    )

    b_new = moved(w, 2, a, b_head)  # bottom up: B first
    code, _, err = w.ship(2)
    assert code == 0, err
    assert "carries" not in w.cr(2)
    refused(w, 3, "branch not based on")  # C still on B's old head

    moved(w, 3, b_new, c_head)
    code, _, err = w.ship(3)
    assert code == 0, err
    assert "carries" not in w.cr(3)


def test_a_cr_the_stack_never_placed_is_cleared_on_the_cr_under_the_release(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    w, (a, _, c_head) = stood_on_a_release(repo, chantier, monkeypatch, "stack")
    w.edit(2, stacked=False, start_on=w.crs[1]["branch"])  # taken on the release's branch
    gone(w, "drop")
    moved(w, 2, a, c_head)  # on A, ready and not merged
    code, _, err = w.ship(2)
    assert code == 0, err
    assert "carries" not in w.cr(2)


def test_in_a_parallel_batch_the_cr_waiting_for_a_dropped_cr_ships_without_its_changes(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    w, (a, _, c_head) = stood_on_a_release(repo, chantier, monkeypatch, "parallel")
    w.edit(1, kind="change")  # an ordinary CR that waits for A
    as_parallel(w)
    b, c = gone(w, "drop"), w.crs[2]["id"]
    assert [x["release"] for x in w.cr(2)["carries"]] == [b]
    refused(w, 2, f"{c}: its head {c_head[:7]} still holds changes of {b}, which left the batch")
    moved(w, 2, a, c_head)  # on A, which the dropped CR waited for: A's commits are not B's
    code, _, err = w.ship(2)
    assert code == 0, err
    assert "carries" not in w.cr(2)


def test_ship_clears_two_marks_each_on_its_own(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    w, (a, _, c_head) = stood_on_a_release(repo, chantier, monkeypatch, "stack")
    release = gone(w, "drop")
    code, _, err = w.chantier("order", "drop", w.crs[0]["id"], "--note", "trash")
    assert code == 0, err
    first, c = w.crs[0]["id"], w.crs[2]["id"]
    assert [x["release"] for x in w.cr(2)["carries"]] == [release, first]
    refused(w, 2, f"still holds changes of {release}")
    moved(w, 2, a, c_head)  # without the release's commits, still on A's
    refused(w, 2, f"{c}: its head", f"still holds changes of {first}, which left the batch")
    main = sh("git", "rev-parse", "refs/remotes/origin/main", cwd=w.repo)
    moved(w, 2, main, c_head)
    code, _, err = w.ship(2)
    assert code == 0, err
    assert "carries" not in w.cr(2)
