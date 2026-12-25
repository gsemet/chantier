"""`gate` and `push` on a Driver's machine: the commands run there, between a begin and a result on
the main machine; what it records, what it refuses, and what is said when the Board stops
answering."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import events, record
from conftest import Chantier, sh
from remote_world import BOARD_URL, Machine, Remote

from chantier.clients import remote, steps

USAGE, PRECONDITION, CONFLICT, EXTERNAL = 1, 2, 3, 4


@pytest.fixture
def world(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Remote:
    return Remote(repo, tmp_path, chantier, monkeypatch)


@pytest.fixture
def mac(world: Remote) -> Machine:
    """CR-101 taken for a Mac, its worktree created there with one commit."""
    failing = 'python -c "raise SystemExit(3)"'
    gates = f"long_gate:\n  commands:\n    ok: python -c pass\n    no: {failing}\n"
    (world.repo / "chantier.yaml").write_text(gates, encoding="utf-8")
    machine = Machine(world, "Mac")
    assert machine.login()[0] == 0
    code, _, err = world.take("--environment", "Mac")
    assert code == 0, err
    (machine.clone / ".git" / "info" / "exclude").write_text("*.log\n", encoding="utf-8")
    machine.commit("a.txt")
    sh("git", "remote", "set-url", "--push", "origin", str(world.repo), cwd=machine.clone)
    return machine


def _lease(world: Remote) -> int:
    return int(world.entry()["lease"]["n"])


def _of(world: Remote, kind: str) -> list[dict[str, Any]]:
    return [e for e in events(world.repo) if e["kind"] == kind and e.get("cr") == "CR-101"]


def _gate(mac: Machine, lease: int, *names: str) -> tuple[int, list[str], str]:
    return mac.run("gate", "CR-101", *(names or ("ok",)), "--lease", lease)


def test_gate_and_push_run_on_the_machine_and_are_recorded(world: Remote, mac: Machine) -> None:
    lease = _lease(world)
    head = sh("git", "rev-parse", "HEAD", cwd=mac.worktree())
    code, out, err = _gate(mac, lease)
    assert code == 0, err
    assert f"pass python -c pass at {head[:7]}" in out
    log = Path(next(x for x in out if x.startswith("log ")).removeprefix("log "))
    assert log.parent.name == "gates" and f"result: pass at {head}" in log.read_text("utf-8")
    assert [(e["result"], e["head"], e["name"]) for e in _of(world, "gate")] == [
        ("pass", head, "ok")
    ]
    code, out, err = _gate(mac, lease, "no", "ok")
    assert code == EXTERNAL, err
    assert any(x.startswith("FAIL ") and "(exit 3)" in x for x in out)
    assert [e["result"] for e in _of(world, "gate")] == ["pass", "fail"]
    code, out, err = mac.run("push", "CR-101", "--lease", lease)
    assert code == 0, err
    assert f"pushed {world.entry()['branch']} at {head[:7]}" in out[0]
    assert _of(world, "push")[0]["head"] == head
    assert sh("git", "rev-parse", world.entry()["branch"], cwd=world.repo) == head


@pytest.mark.parametrize(
    ("args", "change", "refusal"),
    [
        (("gate", "CR-101", "ok"), "dirty", (PRECONDITION, "a gate binds to a commit")),
        (("push", "CR-101"), "dirty", (PRECONDITION, "uncommitted work: commit first")),
        (("push", "CR-101"), "branch", (PRECONDITION, "check out chantier/")),
        (("gate", "CR-101", "nope"), "", (USAGE, '"nope" is not a long gate')),
        (("gate", "CR-101", "--stop"), "", (PRECONDITION, "end the `gate` command you started")),
        (("gate", "CR-101", "ok"), "main", (PRECONDITION, "held on Mac: run it there")),
        (("push", "CR-101"), "lease", (CONFLICT, "claim lost")),
    ],
)
def test_a_refused_step_runs_and_records_nothing(
    world: Remote, mac: Machine, args: tuple[str, ...], change: str, refusal: tuple[int, str]
) -> None:
    code, text = refusal
    lease = _lease(world)
    if change == "dirty":
        (mac.worktree() / "b.txt").write_text("x\n", encoding="utf-8")
    elif change == "branch":
        sh("git", "checkout", "--quiet", "--detach", cwd=mac.worktree())
    run = world.chantier if change == "main" else mac.run
    number = lease + 1 if change == "lease" else lease
    extra = () if change == "main" else ("--lease", number)
    got, _, err = run(*args, *extra)
    assert (got, text in err) == (code, True), err
    assert _of(world, "gate") == [] and _of(world, "push") == []
    assert not list(world.tmp.rglob("gates/*.log"))  # nothing ran


@contextlib.contextmanager
def _silent_at_the_end(world: Remote) -> Iterator[None]:
    """A Board that answers the begin and not the result."""
    answer = remote.post

    def post(url: str, key: str, op: str, body: dict[str, Any], timeout: float) -> remote.Reply:
        if body["argv"][-2:] == ["--step", "end"]:
            raise remote.Unreachable("timed out")
        return answer(url, key, op, body, timeout)

    with world.monkeypatch.context() as m:
        m.setattr(remote, "post", post)
        yield


def test_a_board_that_stops_answering_and_a_second_gate(world: Remote, mac: Machine) -> None:
    lease = _lease(world)
    with _silent_at_the_end(world):
        code, out, err = _gate(mac, lease)
        assert code == EXTERNAL and steps.NOT_RECORDED in err, err
        assert any(x.startswith("pass python -c pass") for x in out)
        assert any(x.startswith("log ") for x in out) and _of(world, "gate") == []
        code, _, err = mac.run("push", "CR-101", "--lease", lease)
        assert code == EXTERNAL and "but nothing was recorded" in err, err
    assert _gate(mac, lease)[0] == 0 and len(_of(world, "gate")) == 1
    assert mac.run("push", "CR-101", "--lease", lease)[0] == 0 and len(_of(world, "push")) == 1
    with steps._one_gate(mac.clone, "CR-102"):
        code, _, err = _gate(mac, lease)
    assert code == PRECONDITION, err
    assert "a long gate of CR-102 runs on this machine: run this again when it ends" in err
    assert len(_of(world, "gate")) == 1


def test_a_login_without_a_name_runs_neither(world: Remote, mac: Machine) -> None:
    link = f"{BOARD_URL}?k={world.board.key}"
    assert mac.run("login", link, "--project", world.repo.name)[0] == 0
    for args in (("gate", "CR-101", "ok"), ("push", "CR-101", "--lease", 1)):
        code, _, err = mac.run(*args, "--project", world.repo.name)
        assert code == USAGE and "or log in with --environment <name>" in err, err
    assert record(world.repo)["crs"][0]["environment"] == "Mac"
