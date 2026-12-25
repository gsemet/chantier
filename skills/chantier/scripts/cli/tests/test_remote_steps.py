"""`gate` and `push` on a Driver's machine: the commands run there, between a begin and a result on
the main machine; what it records, what it refuses, how gates wait for that machine's slots, how
one is stopped, the lease during a run, and a result sent again when the Board did not answer."""

from __future__ import annotations

import contextlib
import itertools
import os
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batch_helpers import changes, events, record
from conftest import Chantier, sh
from remote_world import BOARD_URL, Machine, Remote

from chantier.clients import gate_step, held, remote
from chantier.commands import gate_lock
from chantier.commands.gate_lock import LongGateLock
from chantier.commands.gate_run import run_write
from chantier.core import clock, places
from chantier.core.records import RunRecord
from chantier.core.repo import Repo
from chantier.gate_queue import QUEUE
from chantier.gate_slots import Folder, slot
from chantier.lifecycle.session import RenderedBatch
from chantier.store.folder import FolderStore

USAGE, PRECONDITION, CONFLICT, EXTERNAL = 1, 2, 3, 4
BEATS = 3  # of 5 minutes each
SLOW = 'python -c "import time; time.sleep(60)"'
UNTIL = """import pathlib, sys, time
end = time.monotonic() + 60
while not pathlib.Path(sys.argv[1]).exists():
    if time.monotonic() > end:
        sys.exit("never let go")
    time.sleep(0.05)
"""


@pytest.fixture
def world(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Remote:
    monkeypatch.setattr(clock, "_fixed", [])  # before any lease: another test may leave it fixed
    return Remote(repo, tmp_path, chantier, monkeypatch)


@pytest.fixture
def mac(world: Remote) -> Machine:
    """CR-101 taken for a Mac, its worktree created there with one commit."""
    _gates(world)
    machine = Machine(world, "Mac")
    assert machine.login()[0] == 0
    code, _, err = world.take("--environment", "Mac")
    assert code == 0, err
    (machine.clone / ".git" / "info" / "exclude").write_text("*.log\n", encoding="utf-8")
    machine.commit("a.txt")
    sh("git", "remote", "set-url", "--push", "origin", str(world.repo), cwd=machine.clone)
    return machine


def _gates(world: Remote, parallel: int = 1) -> None:
    failing = 'python -c "raise SystemExit(3)"'
    named = {"ok": "python -c pass", "no": failing}
    script, let_go = world.tmp / "until.py", world.tmp / "let-go"
    script.write_text(UNTIL, encoding="utf-8")
    named |= {"slow": SLOW, "held": f'python "{script.as_posix()}" "{let_go.as_posix()}"'}
    lines = "".join(f"    {name}: '{command}'\n" for name, command in named.items())
    text = f"long_gate:\n  parallel: {parallel}\n  commands:\n{lines}"
    (world.repo / "chantier.yaml").write_text(text, encoding="utf-8")


def _from_main(world: Remote, *args: object) -> tuple[int, list[str], str]:
    """A command of the main machine, run while one of the other machine runs."""
    with world.monkeypatch.context() as m:
        m.chdir(world.repo)
        m.setenv("CHANTIER_CONFIG_HOME", str(world.tmp / "main-config"))
        return world.chantier(*args)


def _row(world: Remote) -> str:
    code, out, err = _from_main(world, "status")
    assert code == 0, err
    return next(x for x in out if x.startswith("CR-101 "))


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
        (("gate", "CR-101", "--first"), "", (USAGE, "orders the main machine's queue")),
        (("gate", "CR-101", "--resend"), "main", (USAGE, "kept on a Driver's machine")),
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


def _elsewhere(mac: Machine) -> tuple[Path, Folder]:
    folder = held.state_folder(mac.clone) / "elsewhere"
    return folder, Folder(folder, FolderStore(folder))


def _sleeps(world: Remote, hook: Callable[[float], None]) -> None:
    """A waiting gate's sleep, replaced."""
    fake = SimpleNamespace(sleep=hook, monotonic=time.monotonic, time_ns=time.time_ns)
    world.monkeypatch.setattr(gate_lock, "time", fake)


@pytest.mark.parametrize("parallel", [1, 2])
def test_a_gate_elsewhere_waits_its_turn_on_its_own_machine(
    world: Remote, mac: Machine, parallel: int
) -> None:
    _gates(world, parallel)
    folder, gates = _elsewhere(mac)
    log = world.tmp / "holder.log"
    holders = [LongGateLock(gates, f"CR-{102 + n}", log, parallel) for n in range(parallel)]
    for holder in holders:
        holder.__enter__()
    earlier = folder / QUEUE / f"{1:020d}-{os.getpid()}"  # arrived before: goes first
    earlier.write_text(f"CR-109 pid {os.getpid()}", encoding="utf-8")
    main = changes(world.repo)  # the main machine's slots, all taken: nothing to wait for there
    ours = [LongGateLock(Folder(main, FolderStore(main)), "CR-110", log, parallel)]
    ours[0].__enter__()
    seen: list[str] = []

    def turn(_: float) -> None:
        seen.append(_row(world))
        if holders:
            while holders:
                holders.pop().__exit__(None, None, None)
        else:
            earlier.unlink()

    _sleeps(world, turn)
    try:
        code, out, err = _gate(mac, _lease(world))
    finally:
        ours[0].__exit__(None, None, None)
    assert code == 0, err
    holders_then_ticket = 2  # one sleep behind the slots, one behind the earlier ticket
    assert len(seen) == holders_then_ticket, seen
    assert all("gate queued on Mac" in x for x in seen), seen
    ran = Path(next(x for x in out if x.startswith("log ")).removeprefix("log "))
    assert "queued ahead: CR-109" in ran.read_text("utf-8")
    assert "gate queued" not in _row(world) and "gate running" not in _row(world)


def test_the_driver_stops_its_gate_and_the_main_machine_cannot(world: Remote, mac: Machine) -> None:
    lease = _lease(world)
    real = gate_step._Beat.wait
    said: list[tuple[int, str]] = []

    def stopped_while_it_runs(beat: gate_step._Beat, p: subprocess.Popen[bytes]) -> int:
        assert "gate running on Mac" in _row(world)
        for flag in ("--stop", "--first"):
            code, _, err = _from_main(world, "gate", "CR-101", flag)
            said.append((code, err))
        code, out, err = mac.run("gate", "CR-101", "--stop")
        assert code == 0 and out[0].startswith("stopped the long gate of CR-101"), err
        return real(beat, p)

    world.monkeypatch.setattr(gate_step._Beat, "wait", stopped_while_it_runs)
    code, out, err = _gate(mac, lease, "slow")
    assert code == EXTERNAL and any(x.startswith("STOPPED ") for x in out), err
    assert [code for code, _ in said] == [PRECONDITION] * 2
    assert all("its gate is on Mac" in err for _, err in said), said
    assert [e["result"] for e in _of(world, "gate")] == ["stopped"]
    _no_gate_said(world)


def _no_gate_said(world: Remote) -> None:
    """With the lease still live, neither `status` nor `lease` says a gate is there."""
    (line,) = _from_main(world, "lease", "CR-101")[1][:1]
    assert "live until" in line and "gate " not in line, line
    assert "gate running" not in _row(world)


@pytest.mark.parametrize("resent", [False, True])
def test_the_driver_stops_a_suite_whose_command_is_gone(
    world: Remote, mac: Machine, resent: bool
) -> None:
    with RenderedBatch(Repo.find(), "batch-01", actor="driver") as b:  # as its command last said
        places.mark_gate(b.cr("CR-101"), "running")
        b.log("lease", "CR-101", lease=_lease(world))
    assert "gate running on Mac" in _row(world)
    folder, gates = _elsewhere(mac)
    folder.mkdir(parents=True)
    s = slot(gates, 1)
    s.lock.write_text(" CR-101 pid 999999999", encoding="utf-8")
    head = sh("git", "rev-parse", "HEAD", cwd=mac.worktree())
    log = str(world.tmp / "gone.log")
    run_write(s, RunRecord(cr="CR-101", run="r1", head=head, log=log, command="x", name="ok"))
    with _posts(world, "end", _silent) if resent else contextlib.nullcontext():
        code, _, err = mac.run("gate", "CR-101", "--stop")
    assert code == (EXTERNAL if resent else 0), err
    if resent:
        code, out, err = mac.run("gate", "CR-101", "--resend")  # recorded: exit 4, no pass
        assert code == EXTERNAL and "recorded run r1:" in out, err
    assert [(e["result"], e["run"], e["head"]) for e in _of(world, "gate")] == [
        ("stopped", "r1", head)
    ]
    assert not s.run.exists() and not list(folder.glob("results/*/*.json"))
    _no_gate_said(world)


@contextlib.contextmanager
def _posts(
    world: Remote, step: str, hook: Callable[[], None], lost: bool = False
) -> Iterator[None]:
    """`hook` runs at each send of the step `step`; `lost`: the Board gets it and the answer does
    not arrive."""
    answer = remote.post

    def post(url: str, key: str, op: str, body: dict[str, Any], timeout: float) -> remote.Reply:
        if body["argv"][-2:] != ["--step", step]:
            return answer(url, key, op, body, timeout)
        if lost:
            answer(url, key, op, body, timeout)
        hook()
        return answer(url, key, op, body, timeout)

    with world.monkeypatch.context() as m:
        m.setattr(remote, "post", post)
        yield


def _silent() -> None:
    raise remote.Unreachable("timed out")


@pytest.mark.parametrize("dies", [False, True])
def test_the_lease_lives_as_long_as_the_gates_command(
    world: Remote, mac: Machine, dies: bool
) -> None:
    lease = _lease(world)
    start = clock.now()  # after the take, so the first beat renews
    clock.fix(start)
    world.monkeypatch.setattr(gate_step, "beat_every", lambda: 0.1)
    at = [0]

    def five_more_minutes() -> None:
        if at[0]:  # renewed by the send before
            assert world.entry()["lease"]["expires"] == clock.after(600, clock.now())
        if dies and at[0] == BEATS:
            raise KeyboardInterrupt
        at[0] += 1
        clock.fix(clock.after(at[0] * 300, start))
        if at[0] == BEATS:  # the "held" command ends by this, not by a time: a send may be slow
            (world.tmp / "let-go").touch()

    with _posts(world, "running", five_more_minutes):
        if dies:
            with pytest.raises(KeyboardInterrupt):
                _gate(mac, lease, "slow")
        else:
            code, _, err = _gate(mac, lease, "held")
            assert code == 0, err
    assert at[0] >= BEATS, at  # longer than a lease's life
    assert "not confirmed" not in _from_main(world, "lease", "CR-101")[1][0]
    clock.fix(clock.after(660))
    assert "not confirmed" in _from_main(world, "lease", "CR-101")[1][0]
    assert "gate running on Mac" not in _row(world)


def test_a_result_the_board_did_not_get_is_sent_again(world: Remote, mac: Machine) -> None:
    lease = _lease(world)
    head = sh("git", "rev-parse", "HEAD", cwd=mac.worktree())
    with _posts(world, "end", _silent):
        code, out, err = _gate(mac, lease)
        assert code == EXTERNAL and f"gate CR-101 --resend --lease {lease}" in err, err
        assert any(x.startswith("pass python -c pass") for x in out)
        assert any(x.startswith("log ") for x in out) and _of(world, "gate") == []
        code, _, err = mac.run("push", "CR-101", "--lease", lease)
        assert code == EXTERNAL and "but nothing was recorded" in err, err
    mac.commit("later.txt")  # the run keeps its head
    with _posts(world, "end", _silent, lost=True):  # recorded, and the answer lost
        assert mac.run("gate", "CR-101", "--resend", "--lease", lease)[0] == EXTERNAL
    assert [e["head"] for e in _of(world, "gate")] == [head]
    code, out, err = mac.run("gate", "CR-101", "--resend", "--lease", lease)
    assert code == 0 and any(x.startswith("recorded run ") for x in out), err
    assert len(_of(world, "gate")) == 1
    code, out, _ = mac.run("gate", "CR-101", "--resend", "--lease", lease)
    assert (code, out) == (0, ["no result to send for CR-101"])


@pytest.mark.parametrize("kept", [False, True])
def test_two_runs_within_one_second_are_two_and_in_order(
    world: Remote, mac: Machine, kept: bool
) -> None:
    lease = _lease(world)
    second, ms = int(time.time()), itertools.count(9)  # 9 ms, then 10 ms: one more digit

    def stamp(form: str, _: object = None) -> str:
        return time.strftime(form, time.localtime(second))

    fake = {"strftime": stamp, "time_ns": lambda: second * 10**9 + next(ms) * 10**6}
    world.monkeypatch.setattr(gate_step, "time", SimpleNamespace(**(vars(time) | fake)))
    with _posts(world, "end", _silent) if kept else contextlib.nullcontext():
        for name in ("no", "ok"):
            _gate(mac, lease, name)
    if kept:
        assert _of(world, "gate") == []
        mac.run("gate", "CR-101", "--resend", "--lease", lease)
    ran = _of(world, "gate")
    assert [e["result"] for e in ran] == ["fail", "pass"]  # the last one is the gate's word
    assert len({e["run"] for e in ran}) == len(ran)
    assert all(e["run"].startswith(stamp("%Y%m%d-%H%M%S")) for e in ran), ran


def test_a_result_of_a_lease_taken_over_stays_there(world: Remote, mac: Machine) -> None:
    lease = _lease(world)
    with _posts(world, "end", _silent):
        assert _gate(mac, lease)[0] == EXTERNAL
    moved = world.take("--environment", "Mac", "--reclaim", "--note", "again")
    assert moved[0] == 0, moved[2]
    code, out, err = mac.run("gate", "CR-101", "--resend", "--lease", _lease(world))
    assert code == CONFLICT and "claim lost" in err, err
    assert out[-1].endswith("not recorded: kept on this machine") and _of(world, "gate") == []
    folder, _ = _elsewhere(mac)
    assert len(list(folder.glob("results/CR-101/*.json"))) == 1


def test_a_login_without_a_name_runs_neither(world: Remote, mac: Machine) -> None:
    link = f"{BOARD_URL}?k={world.board.key}"
    assert mac.run("login", link, "--project", world.repo.name)[0] == 0
    for args in (("gate", "CR-101", "ok"), ("push", "CR-101", "--lease", 1)):
        code, _, err = mac.run(*args, "--project", world.repo.name)
        assert code == USAGE and "or log in with --environment <name>" in err, err
    assert record(world.repo)["crs"][0]["environment"] == "Mac"
