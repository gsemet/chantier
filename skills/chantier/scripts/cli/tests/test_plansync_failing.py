"""A planning sync that fails (CR-528): any exception a cycle raises is a failed cycle, told in the
entry with since when and how many cycles, never `synced`; and `Repo._external` says what git
said when it cannot read a project's folder."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from conftest import sh
from plansync_rig import EVERY, QUIET, Rig

from chantier.core import clock
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.plansync import lines
from chantier.plansync.cycle import PlanSync

INCIDENT = r"C:\s\projects\agentic-planning-surface is not inside a git repository (the surface)"

START = "2026-11-27T09:10:00Z"  # the first failing cycle of the episode


def _at(monkeypatch: pytest.MonkeyPatch, minute: int) -> None:
    """Pin the clock at 09:<minute> UTC, the incident's morning."""
    monkeypatch.setattr(clock, "_fixed", [clock.parse(f"2026-11-27T09:{minute:02d}:00Z")])


def _cycle(r: Rig, gap: float = EVERY) -> dict[str, Any]:
    """One poll as `PlanSyncThread._run` drives it: what the cycle raises goes to `note_error`."""
    try:
        r.tick(gap)
    except Exception as e:  # the thread's own catch
        r.loop.note_error(e)
    return r.entry()


def _raising(monkeypatch: pytest.MonkeyPatch, place: str, error: Exception) -> list[bool]:
    """`PlanSync.<place>` raises `error` while the returned flag holds True."""
    real = getattr(PlanSync, place)
    on = [True]

    def maybe(self: PlanSync, *args: Any, **kw: Any) -> Any:
        if on[0]:
            raise error
        return real(self, *args, **kw)

    monkeypatch.setattr(PlanSync, place, maybe)
    return on


def _push_theirs(r: Rig) -> None:
    r.write("projects/demo/changes/1-inbox/theirs/01-intent.md", where=r.other)
    sh("git", "add", ".", cwd=r.other)
    sh("git", "commit", "-qm", "theirs", cwd=r.other)
    sh("git", "push", "-q", "origin", "main", cwd=r.other)


@pytest.mark.parametrize(
    ("place", "error", "step"),
    [
        ("_projects", ChantierError(INCIDENT), 1),
        ("_projects", OSError("disk gone"), 1),
        ("_commit", OSError("disk gone"), 4),
        ("_integrate", ChantierError(INCIDENT), 6),
    ],
    ids=["before-reads-chantier", "before-reads-os", "commit-os", "integrate-chantier"],
)
def test_an_exception_in_a_cycle_is_a_failed_cycle_by_where_it_comes_from(
    rig: Callable[[], Rig],
    monkeypatch: pytest.MonkeyPatch,
    place: str,
    error: Exception,
    step: int,
) -> None:
    r = rig()
    r.seat()
    r.repo.store.ensure_gitignore()
    _at(monkeypatch, 9)
    r.tick()  # a good cycle: the projects are known
    if place == "_integrate":
        _push_theirs(r)
    r.write("projects/demo/changes/1-inbox/idea/01-intent.md")  # changes wait, unpublished
    if place == "_commit":
        r.tick()  # the change seen; committed once quiet
    _raising(monkeypatch, place, error)
    gap = {"_projects": EVERY, "_commit": QUIET, "_integrate": 61.0}[place]  # 61: a fetch
    seen = []
    for minute, wait in ((10, gap), (11, EVERY), (12, EVERY)):
        _at(monkeypatch, minute)
        seen.append(_cycle(r, wait))
    failures = [e["failure"] for e in seen]
    assert [f["cycles"] for f in failures] == [1, 2, 3]
    assert {f["since"] for f in failures} == {START}  # kept across cycles and `syncing` steps
    assert {(f["step"], f["text"]) for f in failures} == {(step, str(error))}
    states = [(e["state"], e["reason"]) for e in seen]
    if step == 1:  # before the reads: blocked at once
        assert states == [("blocked", "git-error")] * 3
    else:  # after them: a failed git step, blocked at the second cycle in a row
        assert states[0][0] == "pending" and states[1:] == [("blocked", "git-error")] * 2
    hhmm = clock.local_hhmm(START)
    shown = [lines.state_line(e) for e in seen]
    assert shown[2].startswith(
        f"planning sync: blocked (git-error) since {hhmm}, 3 cycles: {error}; "
    )
    assert step != 1 or shown[0].startswith(
        f"planning sync: blocked (git-error) since {hhmm}, 1 cycle: "
    )
    assert not any(x.startswith("planning sync: synced") for x in shown)


def test_a_failing_episode_keeps_its_start_tells_once_and_ends_at_a_completed_cycle(
    rig: Callable[[], Rig], monkeypatch: pytest.MonkeyPatch
) -> None:
    r = rig()
    r.seat()
    r.repo.store.ensure_gitignore()
    _at(monkeypatch, 9)
    r.tick()
    on = _raising(monkeypatch, "_projects", ChantierError(INCIDENT))
    _at(monkeypatch, 10)
    assert _cycle(r)["state"] == "blocked"
    assert r.types() == []  # queued by `note_error`: written at the next cycle's end
    _at(monkeypatch, 11)
    _cycle(r)
    assert r.types() == ["sync-blocked@1"]
    on[0] = False
    r.git("checkout", "-q", "--detach")  # a cycle that returns early, between two failures
    _at(monkeypatch, 12)
    early = _cycle(r)
    assert (early["state"], early["reason"]) == ("blocked", "not-a-branch")
    assert (early["failure"]["cycles"], early["failure"]["since"]) == (2, START)  # not ended
    r.git("checkout", "-q", "main")
    on[0] = True
    _at(monkeypatch, 13)
    again = _cycle(r)
    assert (again["failure"]["cycles"], again["failure"]["since"]) == (3, START)
    assert "sync-resumed@1" not in r.types()
    on[0] = False
    _at(monkeypatch, 14)
    done = _cycle(r)
    assert done["state"] == "synced" and done["failure"] is None
    assert r.types() == ["sync-blocked@1", "sync-blocked@1", "sync-resumed@1"]
    assert [x.get("reason") for x in r.lines()[:2]] == ["git-error", "not-a-branch"]
    assert r.lines()[-1]["after"] == "blocked"


def test_a_cycle_that_raises_before_any_good_one_tells_no_one(
    rig: Callable[[], Rig], monkeypatch: pytest.MonkeyPatch
) -> None:
    r = rig()
    r.seat()
    on = _raising(monkeypatch, "_projects", ChantierError(INCIDENT))
    for _ in range(2):
        assert _cycle(r)["state"] == "blocked"
    assert r.types() == []  # no project known yet: no journal line, the entry says it
    on[0] = False
    done = _cycle(r)
    assert done["state"] in ("synced", "pending") and done["failure"] is None
    assert r.types() == []  # nothing told, nothing resumed


@pytest.mark.parametrize(
    "env",
    [{"GIT_DIR": "gone"}, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}],
    ids=["git-dir-gone", "dubious-ownership"],
)
def test_a_folder_git_cannot_read_says_what_git_said_after_the_same_text(
    surface: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, env: dict[str, str]
) -> None:
    empty = tmp_path / "empty.gitconfig"
    empty.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))  # no `safe.directory` of the user's
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name, value in env.items():
        monkeypatch.setenv(name, str(tmp_path / value) if name == "GIT_DIR" else value)
    with pytest.raises(ChantierError) as raised:
        Repo._external(surface.root, str(surface.project))
    own = subprocess.run(  # git's own words here, in whatever language it speaks
        ["git", "rev-parse", "--show-toplevel"],
        cwd=surface.project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    ).stderr
    assert own.strip() and str(raised.value) == (
        f"{surface.project} is not inside a git repository (the surface): "
        f"git said: {' '.join(own.split())}"
    )
