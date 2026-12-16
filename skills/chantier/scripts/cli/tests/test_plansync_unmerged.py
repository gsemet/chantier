"""The planning sync and a file git holds unmerged (CR-571): an autostash git could not
reapply (an edit just before the planning sync's `merge_ff` or `rebase`) or a hand `git stash pop`
that
conflicts. Nothing is committed or pushed while it lasts; one `sync-blocked@1`, one
`sync-resumed@1` once it is resolved and a cycle completes."""

from __future__ import annotations

import subprocess
from collections.abc import Callable

import pytest
from conftest import sh
from plansync_rig import QUIET, Rig

from chantier.forge.lock import wake
from chantier.plansync.git_ops import Failed, Git

MARKED = "projects/demo/changes/notes.md"  # a file the planning sync publishes
LATER = "projects/demo/changes/later.md"


def _start(r: Rig) -> None:
    r.seat()
    r.repo.store.ensure_gitignore()
    r.write(MARKED, "base\n")
    r.until("synced")


def _theirs(r: Rig, rel: str = MARKED) -> None:
    """The other machine changes a file (MARKED: the surface's own edit then conflicts)."""
    sh("git", "pull", "-q", cwd=r.other)
    r.write(rel, "theirs\n", where=r.other)
    sh("git", "add", rel, cwd=r.other)
    sh("git", "commit", "-qm", "theirs", cwd=r.other)
    sh("git", "push", "-q", "origin", "main", cwd=r.other)


def _once_before(monkeypatch: pytest.MonkeyPatch, name: str, first: Callable[[], None]) -> None:
    """`first` runs just before the first call of this `Git` method."""
    real = getattr(Git, name)
    done: list[bool] = []

    def wrapped(self: Git, *args: str) -> None:
        if not done:
            done.append(True)
            first()
        real(self, *args)

    monkeypatch.setattr(Git, name, wrapped)


def _edit_before(r: Rig, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """An edit of MARKED written just before the planning sync's `merge_ff` or `rebase` runs: after
    the
    cycle's `git status`, so git's autostash takes it and cannot reapply it."""
    _once_before(monkeypatch, name, lambda: r.write(MARKED, "mine\n"))
    _theirs(r)


def _before_merge(r: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    _edit_before(r, monkeypatch, "merge_ff")


def _hand_commit(r: Rig) -> None:
    r.write("projects/demo/changes/hand.md")  # a local commit: the planning sync rebases
    r.git("add", "projects/demo/changes/hand.md")
    r.git("commit", "-qm", "by hand")


def _before_rebase(r: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    _hand_commit(r)
    _edit_before(r, monkeypatch, "rebase")


def _stash_ready(r: Rig) -> None:
    """An edit of MARKED in the stash, then MARKED changed by a commit of its own."""
    r.write(MARKED, "stashed\n")
    r.git("stash", "push", "-q", "--", MARKED)
    r.write(MARKED, "by hand\n")
    r.git("commit", "-qam", "by hand")
    r.until("synced")


def _pop(r: Rig) -> None:
    popped = subprocess.run(["git", "stash", "pop"], cwd=r.root, capture_output=True, check=False)
    assert popped.returncode != 0  # the hand pop conflicts, and git keeps the stash


def _stash_pop(r: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    _stash_ready(r)
    _pop(r)


def _refuse_commits(monkeypatch: pytest.MonkeyPatch, times: int) -> list[int]:
    """`git commit` refused `times` times; the list's item is the refusals left (set it to 0 to
    let the next commits through)."""
    left, real = [times], Git.commit

    def commit(self: Git, message: str, paths: list[str]) -> bool:
        if left[0] > 0:
            left[0] -= 1
            raise Failed(("commit",), "refused by the hook")
        return real(self, message, paths)

    monkeypatch.setattr(Git, "commit", commit)
    return left


def _resolve(r: Rig) -> None:
    r.write(MARKED, "resolved\n")  # a file the planning sync publishes: resolved, then added
    r.git("add", MARKED)


@pytest.mark.parametrize("way", [_before_merge, _before_rebase, _stash_pop])
def test_an_unmerged_file_is_never_published_and_blocks_until_resolved(
    rig: Callable[[], Rig],
    monkeypatch: pytest.MonkeyPatch,
    way: Callable[[Rig, pytest.MonkeyPatch], None],
) -> None:
    r = rig()
    _start(r)
    way(r, monkeypatch)
    published = r.git("rev-list", "--count", "main", "--", MARKED, cwd=r.origin)
    for _ in range(4):  # enough cycles for the base to commit and push the markers
        r.tick()
    assert "<<<<<<<" not in r.git("show", f"main:{MARKED}", cwd=r.origin)
    assert r.git("rev-list", "--count", "main", "--", MARKED, cwd=r.origin) == published
    entry = r.entry()
    assert (entry["state"], entry["reason"]) == ("blocked", "unmerged")
    assert MARKED in entry["text"]
    assert r.types().count("sync-blocked@1") == 1 and "sync-resumed@1" not in r.types()
    assert r.git("stash", "list")
    _resolve(r)
    assert r.until("synced")["state"] == "synced"
    assert r.git("show", f"main:{MARKED}", cwd=r.origin) == "resolved"
    assert r.types().count("sync-blocked@1") == 1 and r.types().count("sync-resumed@1") == 1


def test_a_hand_pop_after_an_unrelated_failed_step_tells_its_own_episode(
    rig: Callable[[], Rig], monkeypatch: pytest.MonkeyPatch
) -> None:
    r = rig()
    _start(r)
    _stash_ready(r)
    left = _refuse_commits(monkeypatch, 99)
    r.write(LATER)
    r.tick()
    r.tick(QUIET)
    assert r.tick()["reason"] == "git-error" and r.types() == ["sync-blocked@1"]
    _pop(r)
    assert (r.tick()["state"], r.entry()["reason"]) == ("blocked", "unmerged")
    assert r.types() == ["sync-blocked@1", "sync-blocked@1"]
    assert r.lines()[-1]["reason"] == "unmerged"
    left[0] = 0
    _resolve(r)
    assert r.until("synced")["state"] == "synced"
    assert r.types() == ["sync-blocked@1", "sync-blocked@1", "sync-resumed@1", "sync-resumed@1"]


def test_a_resolved_hand_pop_is_told_resumed_only_once_a_cycle_completes(
    rig: Callable[[], Rig], monkeypatch: pytest.MonkeyPatch
) -> None:
    r = rig()
    _start(r)
    _stash_pop(r, monkeypatch)
    assert r.tick()["reason"] == "unmerged" and r.types() == ["sync-blocked@1"]
    _resolve(r)
    _refuse_commits(monkeypatch, 1)
    wake(r.repo.git_dir)  # asked: the resolution is committed in this cycle, and refused
    entry = r.tick()
    assert entry["state"] != "blocked" and entry["failure"]["cycles"] == 1
    assert r.types() == ["sync-blocked@1"]  # nothing unmerged, but no cycle completed
    assert r.until("synced")["state"] == "synced"
    assert r.types() == ["sync-blocked@1", "sync-resumed@1"]
    assert r.git("show", f"main:{MARKED}", cwd=r.origin) == "resolved"


def test_a_push_refused_after_the_stash_conflict_commits_nothing_unmerged(
    rig: Callable[[], Rig], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same cycle: its rebase leaves MARKED unmerged, its push is refused, and the loop
    integrates again with a change still pending: `_commit` must not take the markers."""
    r = rig()
    _start(r)
    _hand_commit(r)
    _theirs(r)
    r.write(LATER)  # pending at the cycle's reads, gone before its first commit: still pending
    _once_before(monkeypatch, "fetch", (r.root / LATER).unlink)
    _once_before(monkeypatch, "rebase", lambda: r.write(MARKED, "mine\n"))
    _once_before(monkeypatch, "push", lambda: _theirs(r, "projects/demo/changes/other.md"))
    for _ in range(3):
        r.tick()
    assert "<<<<<<<" not in r.git("log", "-p", "main", "--", MARKED, cwd=r.origin)
    assert "<<<<<<<" not in r.git("log", "-p", "HEAD", "--", MARKED)
    entry = r.entry()
    assert (entry["state"], entry["reason"]) == ("blocked", "unmerged")
    assert r.types() == ["sync-blocked@1"]
    _resolve(r)
    assert r.until("synced")["state"] == "synced"
    assert r.git("show", f"main:{MARKED}", cwd=r.origin) == "resolved"
    assert r.types() == ["sync-blocked@1", "sync-resumed@1"]


def test_a_failed_read_of_the_unmerged_paths_aborts_the_rebase_and_fails_the_step(
    rig: Callable[[], Rig], monkeypatch: pytest.MonkeyPatch
) -> None:
    r = rig()
    r.write(MARKED, "base\n")
    r.until("synced")
    _theirs(r)
    r.write(MARKED, "mine\n")
    real = Git.unmerged

    def failing(self: Git) -> list[str]:
        if self.busy():  # only the read made while the rebase stands on its conflict
            raise Failed(("diff",), "cannot read the index")
        return real(self)

    monkeypatch.setattr(Git, "unmerged", failing)
    r.tick()
    entry = r.tick(QUIET)
    assert not (r.root / ".git" / "rebase-merge").exists()
    assert not (r.root / ".git" / "rebase-apply").exists()
    assert entry["state"] != "conflict" and entry["conflict"] is None
    assert entry["failure"]["text"] == "cannot read the index"
