"""A link in the planning folder (a symlink or a junction): a read through one that leaves the
root answers absent, a write is refused, a scan enters none, and only the link is ever removed."""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from batch_helpers import changes
from link_world import LINK_KINDS, link_file, link_of
from test_board_prs import Board, board  # noqa: F401 (the fixture)
from test_store_conformance import store, tree  # noqa: F401 (the fixture)

from chantier.board import fingerprint, griller_files
from chantier.board.state import project_state
from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.store import PlanStore

LINK_RELS = ["leaf", "a/leaf", "leaf/secret.md", "a/leaf/secret.md"]
# a read of a path through a link out: its answer for a missing path, no refusal
ABSENT_READS: dict[str, tuple[Callable[[PlanStore, str], object], object]] = {
    "exists": (lambda s, rel: s.exists(rel), False),
    "is_dir": (lambda s, rel: s.is_dir(rel), False),
    "is_file": (lambda s, rel: s.is_file(rel), False),
    "stat": (lambda s, rel: s.stat(rel), None),
    "glob": (lambda s, rel: s.glob(rel, "*"), []),
    "walk": (lambda s, rel: list(s.walk(rel)), []),
    "scan": (lambda s, rel: list(s.scan(rel)), []),
}
MISSING_READS: dict[str, Callable[[PlanStore, str], object]] = {
    "listdir": lambda s, rel: s.listdir(rel),
    "read_text": lambda s, rel: s.read_text(rel),
    "read_bytes": lambda s, rel: s.read_bytes(rel),
    "read_bytes-limit": lambda s, rel: s.read_bytes(rel, 3),
}
WRITES: dict[str, Callable[[PlanStore, str], object]] = {
    "write_text": lambda s, rel: s.write_text(rel, "x"),
    "write_json": lambda s, rel: s.write_json(rel, {}),
    "write_bytes": lambda s, rel: s.write_bytes(rel, b"x"),
    "make_folder": lambda s, rel: s.make_folder(rel, True),
    "move-from": lambda s, rel: s.move(rel, "ok"),
    "move-to": lambda s, rel: s.move("a/in.md", rel),
    "remove": lambda s, rel: s.remove(rel),
    "published": lambda s, rel: s.published(rel),
    "check_publish": lambda s, rel: s.check_publish([rel]),
}


def leaf_world(plan: PlanStore, tmp_path: Path, kind: str) -> Path:
    """`leaf` and `a/leaf`, two links to a folder outside the root that holds `secret.md`."""
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text("x", encoding="utf-8")
    plan.write_text("a/in.md", "x")
    for link in (plan.root / "leaf", plan.root / "a" / "leaf"):
        link_of(kind, link, outside)
    return outside


@pytest.mark.parametrize("kind", LINK_KINDS)
@pytest.mark.parametrize("rel", LINK_RELS)
def test_a_read_through_a_link_out_of_the_root_answers_absent(
    store: PlanStore,  # noqa: F811
    tmp_path: Path,
    kind: str,
    rel: str,
) -> None:
    leaf_world(store, tmp_path, kind)
    with store.reading():  # twice: a pass's second read answers as its first
        for name, (call, absent) in [*ABSENT_READS.items()] * 2:
            assert call(store, rel) == absent, name
        for missing in [*MISSING_READS.values()] * 2:
            with pytest.raises(FileNotFoundError):
                missing(store, rel)
    assert store.read_text("a/in.md") == "x"
    assert store.listdir("a") == ["in.md"] and store.listdir(".") == ["a"]


@pytest.mark.parametrize("kind", LINK_KINDS)
@pytest.mark.parametrize("rel", LINK_RELS)
def test_a_write_through_a_link_out_of_the_root_is_refused(
    store: PlanStore,  # noqa: F811
    tmp_path: Path,
    kind: str,
    rel: str,
) -> None:
    outside = leaf_world(store, tmp_path, kind)
    before = tree(outside)
    for name, call in WRITES.items():
        with pytest.raises(ChantierError, match="must be inside the planning folder") as e:
            call(store, rel)
        assert e.value.code == EXIT_USAGE, name
    assert tree(outside) == before
    assert store.read_text("a/in.md") == "x"


MANY = 1000


@pytest.mark.parametrize("kind", LINK_KINDS)
def test_a_scan_leaves_out_a_link_out_and_enters_no_link(
    store: PlanStore,  # noqa: F811
    tmp_path: Path,
    kind: str,
) -> None:
    outside, gone, big = tmp_path / "outside", tmp_path / "gone", tmp_path / "big"
    for folder in (outside, gone, big):
        folder.mkdir()
    (outside / "o.md").write_text("o", encoding="utf-8")
    for i in range(MANY):
        (big / f"n{i}.md").write_bytes(b"")
    for rel in ("s/plain/p.md", "s/f.md", "s/target/t.md"):
        store.write_text(rel, "x")
    here = store.root / "s"
    link_of(kind, here / "out", outside)
    link_of(kind, here / "dangling", gone)
    link_of(kind, here / "node_modules", big)
    link_of(kind, here / "in", here / "target")
    gone.rmdir()
    walked = sorted((f, sorted(d), sorted(n)) for f, d, n in store.walk("s"))
    assert walked == [
        ("s", ["in", "plain", "target"], ["f.md"]),
        ("s/plain", [], ["p.md"]),
        ("s/target", [], ["t.md"]),
    ]  # the link inside is listed and not entered; the links out and the dangling one are absent
    assert store.listdir("s") == ["f.md", "in", "plain", "target"]
    assert store.glob("s", "*") == ["f.md", "in", "plain", "target"]
    assert store.is_dir("s/in") and store.read_text("s/in/t.md") == "x"
    for rel in ("s/out", "s/dangling", "s/node_modules", "s/out/o.md", "s/node_modules/n1.md"):
        assert not store.exists(rel) and store.stat(rel) is None, rel


def test_a_file_symlink_out_of_the_root_is_absent(
    store: PlanStore,  # noqa: F811
    tmp_path: Path,
) -> None:
    secret = tmp_path / "secret.md"
    secret.write_text("x", encoding="utf-8")
    store.write_text("s/in.md", "i")
    link_file(store.root / "s" / "secret.md", secret)
    link_file(store.root / "s" / "near.md", store.root / "s" / "in.md")
    assert store.listdir("s") == ["in.md", "near.md"]
    assert store.glob("s", "*.md") == ["in.md", "near.md"]
    assert [(f, sorted(n)) for f, _, n in store.walk("s")] == [("s", ["in.md", "near.md"])]
    assert not store.exists("s/secret.md") and not store.is_file("s/secret.md")
    assert store.stat("s/secret.md") is None
    for call in (store.read_text, store.read_bytes):
        with pytest.raises(FileNotFoundError):
            call("s/secret.md")
    assert store.read_text("s/near.md") == "i"


@pytest.mark.parametrize("kind", LINK_KINDS)
def test_remove_link_removes_the_link_never_its_target(
    store: PlanStore,  # noqa: F811
    tmp_path: Path,
    kind: str,
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.md").write_text("k", encoding="utf-8")
    store.write_text("c/work/scratch/b/plain/p.md", "p")
    link_of(kind, store.root / "c" / "work" / "scratch" / "b" / "node_modules", outside)
    assert store.links("c") == ["c/work/scratch/b/node_modules"]
    for rel in ("c/work/scratch/b/plain", "c/work/scratch/b/plain/p.md"):
        with pytest.raises(ChantierError, match="not a link") as refused:
            store.remove_link(rel)
        assert refused.value.code == EXIT_USAGE
    with pytest.raises(ChantierError, match="must be inside the planning folder"):
        store.remove_link("../x/y")
    store.remove_link("c/work/scratch/b/node_modules")
    assert store.links("c") == []
    assert (outside / "keep.md").read_text(encoding="utf-8") == "k"
    assert store.read_text("c/work/scratch/b/plain/p.md") == "p"


@pytest.mark.parametrize("kind", LINK_KINDS)
def test_the_turns_folder_scan_lists_and_cleans_nothing_through_a_link(
    tmp_path: Path, kind: str
) -> None:
    folder, outside = tmp_path / "cr", tmp_path / "outside"
    (outside / "deep").mkdir(parents=True)
    for rel in ("a.md", "deep/b.md"):
        (outside / rel).write_text("x", encoding="utf-8")
    (folder / "work" / "scratch" / "b").mkdir(parents=True)
    (folder / "01-intent.md").write_text("i", encoding="utf-8")
    link_of(kind, folder / "work" / "scratch" / "b" / "node_modules", outside)
    before = griller_files.listing(folder)
    assert list(before) == ["01-intent.md"]  # none of the target's files
    (folder / "new.md").write_text("n", encoding="utf-8")  # appeared after the turn started
    left = griller_files.clean(folder, before, 0)
    assert left == ["01-intent.md"] and not (folder / "new.md").exists()
    assert sorted(p.relative_to(outside).as_posix() for p in outside.rglob("*")) == [
        "a.md",
        "deep",
        "deep/b.md",
    ]  # nothing unlinked or removed in the target
    assert (folder / "work" / "scratch" / "b" / "node_modules").exists()


@pytest.mark.parametrize("dangling", [False, True])
@pytest.mark.parametrize("kind", LINK_KINDS)
def test_a_link_out_in_a_done_crs_scratch_never_stops_the_state(
    board: Board,  # noqa: F811
    tmp_path: Path,
    kind: str,
    dangling: bool,
) -> None:
    """The report's case (0.15.1): a junction under `4-batch/3-done/<cr>/work/scratch/b/` to a
    folder outside: the fingerprint and the state are read with no error, the fingerprint as
    without the link; and the same once its target is gone."""
    repo = Repo.find(readonly=True)
    root = changes(board.repo)
    scratch = root / "4-batch" / "3-done" / "cr-x" / "work" / "scratch" / "b"
    scratch.mkdir(parents=True)
    (scratch / "a.md").write_text("a", encoding="utf-8")
    target = tmp_path / "node_modules"
    (target / "pkg").mkdir(parents=True)
    (target / "pkg" / "index.js").write_text("x", encoding="utf-8")
    # A lock the fingerprint leaves out holds the link's place: on macOS (APFS) a folder's own
    # size follows its entry count, so `before` counts as many entries as with the link.
    placeholder = scratch / ".long-gate.x"
    placeholder.write_text("", encoding="utf-8")
    stamp = scratch.stat().st_mtime_ns
    before = fingerprint.fingerprint(repo.store, root)
    placeholder.unlink()
    link_of(kind, scratch / "node_modules", target)
    if dangling:
        shutil.rmtree(target)
    os.utime(scratch, ns=(stamp, stamp))  # the folder's own time, as without the link
    assert fingerprint.fingerprint(repo.store, root) == before
    state = project_state(board.id, repo, False, None)
    assert state["batch"] is not None
