"""What the main machine sees of a Driver elsewhere: when it was heard, that it waits or is
silent, and a clock that differs from the Board's."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import Chantier
from remote_world import Machine, Remote

from chantier.clients import elsewhere
from chantier.core import clock

PRECONDITION = 2
T0 = "2026-12-25T12:00:00Z"


@pytest.fixture
def world(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Remote:
    return Remote(repo, tmp_path, chantier, monkeypatch)


@pytest.fixture
def at(monkeypatch: pytest.MonkeyPatch) -> Callable[[int], None]:
    """Set the Board's clock to `minutes` after T0."""
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(T0)
    return lambda minutes: clock.fix(clock.after(minutes * 60, T0))


@pytest.fixture
def held(world: Remote, at: Callable[[int], None]) -> Machine:
    """CR-101 taken for a Mac, at T0."""
    machine = Machine(world, "Mac")
    assert machine.login()[0] == 0
    code, _, err = world.take("--environment", "Mac")
    assert code == 0, err
    return machine


def _row(world: Remote) -> str:
    code, out, err = world.chantier("status")
    assert code == 0, err
    return next(x for x in out if x.startswith("CR-101 "))


def _silent_items(world: Remote) -> list[str]:
    code, out, err = world.chantier("next", "--epoch", 1)
    assert code == 0, err
    return [x for x in out if "Driver on Mac: not heard" in x]


@pytest.mark.parametrize(
    ("said", "waits_for"),
    [
        ((), None),
        (("wait", "CR-101", "add", "answer", "--ref", "q7", "--note", "which?"), "answer q7"),
        (
            ("msg", "steering", "blocked", "the forge is down", "--cr", "CR-101"),
            "the forge is down",
        ),
    ],
)
def test_a_working_a_waiting_and_a_silent_driver(
    world: Remote,
    held: Machine,
    at: Callable[[int], None],
    said: tuple[str, ...],
    waits_for: str | None,
) -> None:
    held.worktree()
    lease = world.chantier.leases["CR-101"]  # type: ignore[attr-defined]
    assert held.run("round", "CR-101")[0] == 0
    at(3)
    assert " on Mac, heard 3 min ago" in _row(world) and _silent_items(world) == []
    _, out, _ = world.chantier("lease", "CR-101")
    assert "live until 12:10:00 UTC, 7 min left (renewed" in out[0], out
    if said:
        code, out, err = held.run(*said, "--lease", lease)
        unwatched = PRECONDITION if said[0] == "msg" else 0  # no watcher here: kept for `inbox`
        assert code == unwatched, (out, err)
    at(28)
    row, items = _row(world), _silent_items(world)
    if waits_for is None:
        assert " on Mac, heard 28 min ago" in row and "waiting" not in row, row
        assert items[0].endswith(
            "CR-101's Driver on Mac: not heard for 28 min, lease not confirmed since 12:10 UTC: "
            "message it; refused or no answer at the next wake: help remote-driver"
        ), items
        return
    assert f" on Mac, waiting: {waits_for}" in row and ", since 12:03 UTC; " in row, row
    assert row.count("lease not confirmed: it said it waits, it is not lost") == 1 and items == []
    if said[0] == "msg":  # read by the steering session: no longer a wait
        assert world.chantier("inbox", "--read", "all", "--epoch", 1)[0] == 0
        assert "waiting" not in _row(world) and len(_silent_items(world)) == 1


@pytest.mark.parametrize(("seconds", "said"), [(420, "ahead of"), (-420, "behind"), (30, None)])
def test_the_leases_times_are_the_boards(  # noqa: PLR0913, PLR0917 - fixtures and two cases
    world: Remote,
    held: Machine,
    at: Callable[[int], None],
    monkeypatch: pytest.MonkeyPatch,
    seconds: int,
    said: str | None,
) -> None:
    held.worktree()
    monkeypatch.setattr(elsewhere, "now", lambda: clock.after(seconds))
    code, _, err = held.run("round", "CR-101")
    assert code == 0, err
    assert world.entry()["lease"]["expires"] == clock.after(600, T0)  # as with equal clocks
    line = f"clock: Mac is 7 min {said} the Board; lease times are the Board's"
    _, out, _ = world.chantier("status")
    assert (line in out, line in err) == (bool(said), bool(said)), (out, err)
    assert bool(said) == any("clock: " in x for x in [*out, *err.splitlines()])
    at(11)
    _, out, _ = world.chantier("lease", "CR-101")
    assert "not confirmed since 12:10 UTC" in out[0], out
