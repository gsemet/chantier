"""A stacked CR told early that its head is off the chain: the `off chain:` line of `gate`,
`push`, `round`, `note` and `phase`, the `chain base:` of `phase <cr> rebase`, and the ready-made
rebase note of `stack <crs>`. Printed lines only: no new refusal, `ship` refuses as before."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import events, name_gate, record
from conftest import Chantier, sh
from stack_world import Batch
from test_gate_carry import git_at
from test_stack_chain import (
    NOT_BASED,
    World,
    a_shipped_b_from_main,
    build,
    push,
    refused,
    series_world,
)

from chantier.commands import chain_check, facts, forge_base
from chantier.commands import gate as gate_command
from chantier.commands.chain_check import OffChain
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.forge import journal
from chantier.status.advice import Facts, driver_step

OFF = "off chain:"
GATE = "ok"


def lacks(w: World, i: int, below: int) -> str:
    """The first case's line for CR i, whose head lacks CR `below`'s recorded head."""
    head = sh("git", "rev-parse", "HEAD", cwd=w.wt(i))
    rec = w.cr(below)["head"]
    return (
        f"off chain: head {head[:7]} lacks {w.crs[below]['id']}'s head {rec[:7]}: rebase onto "
        f"{w.crs[below]['branch']} at your rebase step, before the long gate and the push "
        "(ship refuses it) (help retake-stack)"
    )


def log_of(out: list[str]) -> str:
    return Path(next(x for x in out if x.startswith("log "))[4:]).read_text(encoding="utf-8")


def bare_origin(w: World, tmp: Path) -> None:
    """A bare remote as `origin`, B's remote-tracking ref gone (its branch is new there)."""
    bare = tmp / "remote.git"
    sh("git", "init", "-q", "--bare", "-b", "main", str(bare))
    sh("git", "remote", "set-url", "origin", str(bare), cwd=w.repo)
    sh("git", "update-ref", "-d", f"refs/remotes/origin/{w.crs[1]['branch']}", cwd=w.repo)


def run(w: World, command: str, tmp: Path) -> tuple[int, list[str], str]:
    """One of the commands that print the line, run for B (CR-102)."""
    b = w.crs[1]["id"]
    if command == "gate":
        name_gate(w.repo, GATE, "python -c pass")
        return w.chantier("gate", b, GATE)
    if command == "push":
        bare_origin(w, tmp)
        return w.chantier("push", b)
    if command == "round":
        return w.chantier("round", b)
    if command == "note":
        return w.chantier("note", b, "a", "note")
    return w.chantier("phase", b, "coder")


COMMANDS = ["gate", "push", "round", "note", "phase"]


@pytest.fixture
def stack3(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> World:
    return build(repo, chantier, monkeypatch, Batch("chain3", ("Cr a", "Cr b", "Cr c")))


@pytest.mark.parametrize("command", COMMANDS)
def test_a_head_lacking_the_cr_below_is_told_by_each_command(
    stack3: World, command: str, tmp_path: Path
) -> None:
    w = stack3
    a_shipped_b_from_main(w)
    want = lacks(w, 1, 0)
    code, out, err = run(w, command, tmp_path)
    assert code == 0, err
    assert want in out, out
    if command == "gate":  # at once and at the end; in the log; the run counts as asked
        assert [x for x in out if x == want] == [want, want] and out[0] == want
        assert want in log_of(out)
        gates = [e for e in events(w.repo) if e["kind"] == "gate"]
        assert [e["result"] for e in gates] == ["pass"]
    refused(w, 1, f"{w.crs[1]['id']}: {NOT_BASED} {w.crs[0]['id']}'s head")


def moved(w: World) -> str:
    """A shipped, then rewritten and pushed, not shipped; B rebased onto the new tip."""
    a_tip = a_shipped_b_from_main(w)
    git_at(w.wt(0), "commit", "-q", "--amend", "-m", "A, reworded")
    a_two = sh("git", "rev-parse", "HEAD", cwd=w.wt(0))
    sh("git", "update-ref", f"refs/remotes/origin/{w.crs[0]['branch']}", a_two, cwd=w.repo)
    git_at(w.wt(1), "rebase", "-q", a_two)
    return (
        f"off chain: {w.crs[0]['id']}'s branch moved since its last ship ({a_tip[:7]} -> "
        f"{a_two[:7]}): it ships first; ship refuses until then (help retake-stack)"
    )


def unreadable(w: World) -> str:
    a_shipped_b_from_main(w)
    w.edit(0, head="f" * 40)
    return f"off chain: git cannot read {w.crs[0]['id']}'s head fffffff: fetch (help retake-stack)"


@pytest.mark.parametrize("case", [moved, unreadable])
def test_the_moved_branch_and_an_absent_head_have_their_own_words(stack3: World, case: Any) -> None:
    w = stack3
    want = case(w)
    code, out, err = w.chantier("note", w.crs[1]["id"], "x")
    assert code == 0, err
    assert [x for x in out if x.startswith(OFF)] == [want]


def on_chain(w: World) -> None:
    a_tip = a_shipped_b_from_main(w)
    git_at(w.wt(1), "rebase", "-q", a_tip)


@pytest.mark.parametrize("command", COMMANDS)
def test_a_head_on_the_chain_hears_nothing(stack3: World, command: str, tmp_path: Path) -> None:
    w = stack3
    on_chain(w)
    code, out, err = run(w, command, tmp_path)
    assert code == 0, err
    assert not [x for x in out if x.startswith(OFF)], out


@pytest.mark.parametrize("mode", ["series", "parallel"])
def test_a_series_or_parallel_batch_hears_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    if mode == "series":
        w = series_world(repo, chantier, monkeypatch, merged=False)
    else:
        w = build(
            repo, chantier, monkeypatch, Batch("chain-par", ("Cr a", "Cr b"), ("--mode", mode))
        )
        push(w, 0, "a")
        assert w.ship(0)[0] == 0
    push(w, 1, "b")
    for args in (("note", w.crs[1]["id"], "x"), ("phase", w.crs[1]["id"], "rebase")):
        code, out, err = w.chantier(*args)
        assert code == 0, err
        assert not [x for x in out if x.startswith(OFF)], out


def test_a_cr_placed_after_its_first_ship_hears_it_at_its_next_note(stack3: World) -> None:
    w = stack3
    push(w, 1, "b")  # B pushed and shipped on main: not placed, not checked
    assert w.ship(1)[0] == 0
    push(w, 0, "a")
    assert w.ship(0)[0] == 0
    code, out, err = w.chantier("stack", w.crs[0]["id"], w.crs[1]["id"])
    assert code == 0, err
    code, out, err = w.chantier("note", w.crs[1]["id"], "x")
    assert code == 0, err
    assert lacks(w, 1, 0) in out


def test_the_stack_moving_during_a_gate_is_told_at_its_end(
    stack3: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = stack3
    push(w, 0, "a")
    assert w.ship(0)[0] == 0
    push(w, 1, "b")  # not placed yet: on the chain as the record stands
    ran = gate_command._run_commands

    def placed_meanwhile(*args: Any) -> Any:
        assert w.chantier("stack", w.crs[0]["id"], w.crs[1]["id"])[0] == 0
        return ran(*args)

    monkeypatch.setattr(gate_command, "_run_commands", placed_meanwhile)
    name_gate(w.repo, GATE, "python -c pass")
    code, out, err = w.chantier("gate", w.crs[1]["id"], GATE)
    assert code == 0, err
    want = lacks(w, 1, 0)
    assert out.count(want) == 1 and out.index(want) > 0  # among the end lines only
    assert want not in log_of(out)


def no_forge(monkeypatch: pytest.MonkeyPatch) -> None:
    def never(*args: object) -> Any:
        raise AssertionError("no forge read")

    monkeypatch.setattr(forge_base, "pr_state", never)
    monkeypatch.setattr(facts, "stacked_read", never)


@pytest.mark.parametrize("case", ["placed", "live start", "reordered", "not placed"])
def test_the_rebase_phase_tells_the_chain_base(
    stack3: World, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    w = stack3
    a_shipped_b_from_main(w)  # B placed above A
    ids = [x["id"] for x in w.crs]
    want = f"chain base: {w.crs[0]['branch']}"
    if case == "live start":
        for i in (0, 1):
            w.edit(i, stacked=False)
        w.edit(1, start_on=w.crs[0]["branch"])
    if case == "reordered":
        assert w.chantier("stack", ids[0], ids[2], ids[1])[0] == 0
        want = f"chain base: {w.crs[2]['branch']}"
    if case == "not placed":
        for i in (0, 1):
            w.edit(i, stacked=False)
        want = "not placed yet: the base may change"
    no_forge(monkeypatch)
    code, out, err = w.chantier("phase", ids[1], "rebase")
    assert code == 0, err
    assert out[:2] == ["ok", want], out
    assert not any("; PR" in x for x in out)


def gone_worktree(w: World, monkeypatch: pytest.MonkeyPatch) -> None:
    w.edit(1, worktree=str(w.repo.parent / "gone"))


def bad_journal(w: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def fails(*args: object) -> Any:
        raise OSError("journal unreadable")

    monkeypatch.setattr(journal, "read", fails)


def git_fails(w: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chain_check, "is_ancestor", lambda *a, **k: None)


@pytest.mark.parametrize("failing", [gone_worktree, bad_journal, git_fails])
def test_any_other_failing_read_gives_no_line_and_the_command_runs(
    stack3: World, monkeypatch: pytest.MonkeyPatch, failing: Any
) -> None:
    w = stack3
    a_shipped_b_from_main(w)
    failing(w, monkeypatch)
    for args in (("note", w.crs[1]["id"], "x"), ("phase", w.crs[1]["id"], "rebase")):
        code, out, err = w.chantier(*args)
        assert code == 0, err
        assert not [x for x in out if x.startswith(OFF)], out


MESSAGE = "send to the steering session: [foreman→driver {}] note rebase: stacked on {}"


@pytest.mark.parametrize("case", ["lacks", "holds", "ready", "moved"])
def test_stack_prints_the_rebase_note_for_a_working_cr_off_the_head_below(
    stack3: World, case: str
) -> None:
    w = stack3
    a_tip = push(w, 0, "a")
    assert w.ship(0)[0] == 0
    push(w, 1, "b")
    if case == "holds":
        git_at(w.wt(1), "rebase", "-q", a_tip)
    if case == "ready":
        w.edit(1, status="ready")
    if case == "moved":
        git_at(w.wt(0), "commit", "-q", "--amend", "-m", "A, reworded")
        a_two = sh("git", "rev-parse", "HEAD", cwd=w.wt(0))
        sh("git", "update-ref", f"refs/remotes/origin/{w.crs[0]['branch']}", a_two, cwd=w.repo)
        git_at(w.wt(1), "rebase", "-q", a_two)
    a, b = w.crs[0]["id"], w.crs[1]["id"]
    code, out, err = w.chantier("stack", a, b)
    assert code == 0, err
    assert out[0] == f"stack order: {a} → {b}"
    assert out[1:-1] == ([MESSAGE.format(b, a)] if case == "lacks" else [])
    assert out[-1].startswith("next: first pass on any `send to the steering session:` line above")
    assert [x.get("stacked") for x in record(w.repo)["crs"][:2]] == [True, True]


H, OLD = "a" * 40, "b" * 40
OFF_AT = OffChain("lacks", CrEntry(id="CR-0", branch="chantier/cr-0"), "c" * 40, H)
ROUND = EventRecord(t="2020-01-01T00:00:00Z", actor="driver", kind="round", cr="CR-1", wt_head=OLD)
IN_ROUND = ROUND.model_copy(update={"wt_head": H})


@pytest.mark.parametrize(
    ("facts", "at", "want"),
    [
        ({"off": OFF_AT}, IN_ROUND, "the round's Coder, then its reviews; commit in"),
        ({"off": OFF_AT, "dirty": True}, ROUND, "commit the worktree's changes"),
        ({"off": OFF_AT}, ROUND, "rebase onto chantier/cr-0 (the head lacks CR-0's head ccccccc)"),
        ({"off": OFF_AT._replace(case="moved")}, ROUND, "wait for CR-0's ship"),
        (
            {"off": OFF_AT._replace(case="unreadable")},
            ROUND,
            "fetch (git cannot read CR-0's head ccccccc)",
        ),
        ({}, ROUND, "the long gate at aaaaaaa: `gate CR-1 tests --lease <n>`"),
    ],
    ids=["in round", "dirty", "lacks", "moved", "unreadable", "rebased"],
)
def test_next_advises_the_rebase_before_the_gate(
    facts: dict[str, Any], at: EventRecord, want: str
) -> None:
    c = CrEntry(id="CR-1", status="working", round=1, branch="chantier/cr-1", worktree="wt")
    d = BatchRecord(id="batch-01", status="running", crs=[c])
    f = Facts(H, False, "", "origin", ("tests",))._replace(**facts)
    assert driver_step(d, c, [at], f).startswith(want)
