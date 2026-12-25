"""The cost and context of a Driver on another machine, on T3 Code: its client reads its own
thread and sends figures with its commands, the main machine's Board prices them on the CR's
line. Each machine has its own made-up store and Claude transcripts."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, record, write_record
from conftest import Chantier
from cost_world import call_usd, money, msg, slug, stamp, user
from remote_world import Machine, Remote
from t3_world import CHIEF, STEER, write_store

from chantier.clients import remote
from chantier.core.clock import local_hhmm
from chantier.core.errors import EXIT_BUDGET
from chantier.costs import t3code

SECRET = "made-up secret sentence"
CALL = call_usd(300)
CONTEXT = 22_010  # the fixture call's prompt: 10 in, 20k read, 2k written
NO_FIGURES = "unknown: a Driver's thread: no figures from Mac"
BEFORE_HANDBACK = "2026-01-01T10:32:00Z"
ENV = ("CHANTIER_CLAUDE_PROJECTS", "CHANTIER_T3CODE_DATA")


class Elsewhere:
    """CR-101 held by a Mac whose Driver runs on T3 Code, with one task and one subagent."""

    def __init__(self, world: Remote, tmp: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.world, self.tmp, self.monkeypatch = world, tmp, monkeypatch
        self.sent: list[dict[str, Any]] = []
        for name, value in zip(ENV, self.folders("main"), strict=True):
            monkeypatch.setenv(name, value)
        monkeypatch.delenv("T3CODE_THREAD_ID", raising=False)
        self.mac = Machine(world, "Mac")
        assert self.mac.login()[0] == 0
        assert world.chantier("foreman", "transcript", STEER, "--epoch", 1)[0] == 0
        assert world.take("--environment", "mac")[0] == 0
        assert world.chantier("agents", "set", "CR-101", "task-mac", "--epoch", 1)[0] == 0
        self.when = stamp(datetime.now(UTC))  # a transcript written again holds the same calls
        held = {**record(world.repo), "host": "t3code", "chief_transcripts": [CHIEF]}
        write_record(world.repo, held)
        write_store(
            tmp / "main" / "t3",
            [(STEER, "claudeAgent", "uuid-steer"), (CHIEF, "claudeAgent", "uuid-chief")],
            [("task-mac", STEER, "thread-mac", "Drive CR-101")],
        )
        self.transcript("main", world.repo, "uuid-steer", 2)
        self.transcript("main", world.repo, "uuid-chief", 1)
        write_store(
            tmp / "mac" / "t3",
            [("thread-mac", "claudeAgent", "uuid-mac"), ("thread-w", "claudeAgent", "uuid-w")],
            [("task-w", "thread-mac", "thread-w", SECRET)],
        )
        self.transcript("mac", self.mac.clone, "uuid-mac", 3)
        self.transcript("mac", self.mac.clone, "uuid-w", 2)
        self.transcript("mac", self.mac.clone, "uuid-mac/subagents/agent-sub", 1)
        meta = tmp / "mac" / "projects" / slug(self.mac.clone) / "uuid-mac" / "subagents"
        (meta / "agent-sub.meta.json").write_text(
            json.dumps({"agentType": "general-purpose", "description": SECRET}), encoding="utf-8"
        )
        post = remote.post

        def on_main(url: str, secret: str, op: str, body: dict[str, Any], t: float) -> remote.Reply:
            self.sent.append(body)
            with monkeypatch.context() as m:
                for name, value in zip(ENV, self.folders("main"), strict=True):
                    m.setenv(name, value)
                m.delenv("T3CODE_THREAD_ID", raising=False)
                return post(url, secret, op, body, t)

        monkeypatch.setattr(remote, "post", on_main)

    def folders(self, machine: str) -> tuple[str, str]:
        return str(self.tmp / machine / "projects"), str(self.tmp / machine / "t3")

    def transcript(self, machine: str, repo: Path, session: str, calls: int) -> None:
        path = self.tmp / machine / "projects" / slug(repo) / f"{session}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [user(f"{SECRET} {repo}")]
        lines += [msg(f"{session}-{i}", 300, timestamp=self.when) for i in range(calls)]
        path.write_text("".join(lines), encoding="utf-8")

    def store(self, *parts: tuple[str, str]) -> None:
        """The Mac's store with its Driver's thread alone, one (provider, session) per part."""
        threads = [("thread-mac", provider, session) for provider, session in parts]
        write_store(self.tmp / "mac" / "t3", threads, [])

    def run(
        self, *args: str, thread: str | None = "thread-mac", on: Machine | None = None
    ) -> tuple[int, str, str]:
        """A command of the Driver's `thread` on the machine `on` (the Mac)."""
        machine = on or self.mac
        with self.monkeypatch.context() as m:
            for name, value in zip(ENV, self.folders(machine.name.lower()), strict=True):
                m.setenv(name, value)
            if thread:
                m.setenv("T3CODE_THREAD_ID", thread)
            code, out, err = machine.run(*args)
        return code, "\n".join(out), err

    def main(self, *args: str) -> list[str]:
        code, out, err = self.world.chantier(*args, "--batch", str(record(self.world.repo)["id"]))
        assert code == 0, (out, err)
        return out

    def lines(self) -> tuple[str, str]:
        """CR-101's line in `cost --by cr`, then in `status` after a refresh."""
        cost = next(x for x in self.main("cost", "--by", "cr") if x.startswith("CR-101"))
        self.main("status", "--refresh")
        status = next(x for x in self.main("status") if x.startswith("CR-101 "))
        return cost, status


@pytest.fixture
def away(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Elsewhere:
    world = Remote(repo, tmp_path, chantier, monkeypatch)
    return Elsewhere(world, tmp_path, monkeypatch)


def _kept(away: Elsewhere) -> str:
    return json.dumps(record(away.world.repo)["driver_figures"])


def test_a_drivers_figures_are_priced_on_its_cr(away: Elsewhere) -> None:
    for line in away.lines():
        assert NO_FIGURES in line and "$0.00" not in line, line
    assert "share not measured" in "\n".join(away.main("cost"))
    code, out, err = away.run("round", "CR-101", thread=None)
    assert code == 0 and "context: not measured" in out, (out, err)
    assert NO_FIGURES in away.lines()[0]

    assert away.run("note", "CR-101", "coder started")[0] == 0
    code, out, err = away.run("round", "CR-101")
    assert code == 0, (out, err)
    assert f"context: {CONTEXT} tokens (agent task-mac)" in out, out
    cost, status = away.lines()
    assert re.search(r"at least \$[\d.]+ \(Mac, figures of \d\d:\d\d; 6 calls", cost), cost
    assert money(cost) == pytest.approx(6 * CALL, abs=5e-3)
    assert re.search(r"at least \$[\d.]+ \(Mac, figures of \d\d:\d\d\)", status), status
    # received in full, they are measured: 2 Foreman and 3 Driver calls of 8, 1 call of the Chief
    by_role = "\n".join(away.main("cost"))
    assert "share not measured" not in by_role and "calls not priced" not in by_role, by_role
    assert "Orchestration (Foreman + CR Drivers): 62% of the batch's spend" in by_role, by_role
    assert "Chief of Staff (outside the budget): 12% of the batch's spend" in by_role, by_role
    split = next(x for x in away.main("cost", "--summary") if x.startswith("Foreman $"))
    assert "%)" in split and "not measured" not in split, split
    sent = next(b["caller"]["spend"] for b in reversed(away.sent) if b["caller"].get("spend"))
    assert set(sent) == {"thread", "models", "agents"}
    assert {k for a in sent["agents"] for k in a} == {
        "agent",
        "parent",
        "type",
        "compactions",
        "calls",
        "unread",
    }
    for text in (json.dumps(sent), _kept(away)):
        assert SECRET not in text and "my-copy" not in text, text

    away.transcript("mac", away.mac.clone, "uuid-w", 4)  # the thread sent again, with more calls
    path = away.mac.worktree()
    assert path.is_dir()
    code, out, err = away.run("handback", "CR-101", "ready", "done", "--no-pr")
    assert code == 0, (out, err)
    assert len(record(away.world.repo)["driver_figures"]) == 1
    cost, status = away.lines()
    assert money(cost) == pytest.approx(8 * CALL, abs=5e-3), cost
    assert "at least" in cost and "at least" in status, (cost, status)


def _gone(away: Elsewhere) -> None:
    (away.tmp / "mac" / "t3" / t3code.STORE_FILE).unlink()


def _junk(away: Elsewhere) -> None:
    (away.tmp / "mac" / "t3" / t3code.STORE_FILE).write_bytes(b"not a database" * 100)


def _locked(away: Elsewhere) -> sqlite3.Connection:
    away.monkeypatch.setattr(t3code, "LOCK_WAIT", 0.05)
    held = sqlite3.connect(away.tmp / "mac" / "t3" / t3code.STORE_FILE, isolation_level=None)
    held.execute("BEGIN EXCLUSIVE")
    return held


def _other_provider(away: Elsewhere) -> None:
    away.store(("codex", "uuid-mac"))


@pytest.mark.parametrize(
    ("change", "cause"),
    [
        (_gone, "T3 Code's store is not found"),
        (_junk, "T3 Code's store cannot be read"),
        (_locked, "T3 Code's store is locked"),
        (_other_provider, "provider codex: no transcript chantier reads"),
    ],
)
def test_a_thread_not_read_never_fails_the_command(
    away: Elsewhere, change: Any, cause: str
) -> None:
    held = change(away)
    try:
        code, out, err = away.run("round", "CR-101")
    finally:
        if held is not None:
            held.close()
    assert code == 0 and "context: not measured" in out, (out, err)
    assert away.world.entry()["round"] == 1
    cost = away.lines()[0]
    assert f"unknown: a Driver's thread: {cause}" in cost and "$0.00" not in cost, cost


def test_a_transcript_gone_keeps_the_calls_already_sent(away: Elsewhere) -> None:
    away.store(("claudeAgent", "uuid-mac"), ("claudeAgent", "uuid-old"))
    away.transcript("mac", away.mac.clone, "uuid-old", 2)
    assert away.run("round", "CR-101")[0] == 0
    assert money(away.lines()[0]) == pytest.approx(6 * CALL, abs=5e-3)
    (away.tmp / "mac" / "projects" / slug(away.mac.clone) / "uuid-old.jsonl").unlink()
    # nothing happened since the first round: refused, and its figures are kept all the same
    assert away.run("round", "CR-101")[0] != 0
    cost = away.lines()[0]
    assert money(cost) == pytest.approx(6 * CALL, abs=5e-3), cost
    assert "its Claude transcript is gone" in cost, cost
    assert "share not measured" in "\n".join(away.main("cost"))  # a part is not read


def test_two_machines_of_a_moved_cr_both_count(away: Elsewhere) -> None:
    w = away.world
    held = record(w.repo)
    held["crs"][0]["context_limits"] = {"autocompact": None, "maximum": 1000, "layer": "defaults"}
    write_record(w.repo, held)
    code, out, err = away.run("round", "CR-101")
    assert code == 0 and "maximum 1000; maximum reached" in out, (out, err)
    pc = Machine(w, "PC")
    assert pc.login()[0] == 0
    assert w.chantier("agents", "set", "CR-101", "-", "--epoch", 1)[0] == 0
    assert w.take("--environment", "pc", "--note", "resume: another machine")[0] == 0
    cost = away.lines()[0]
    assert NO_FIGURES.replace("Mac", "PC") in cost, cost
    assert money(cost) == pytest.approx(6 * CALL, abs=5e-3), cost

    write_store(away.tmp / "pc" / "t3", [("thread-pc", "claudeAgent", "uuid-pc")], [])
    away.transcript("pc", pc.clone, "uuid-pc", 4)
    code, out, err = away.run("round", "CR-101", thread="thread-pc", on=pc)
    assert code == 0, (out, err)
    cost = away.lines()[0]
    assert "Mac, figures of" in cost and "PC, figures of" in cost, cost
    assert money(cost) == pytest.approx(10 * CALL, abs=5e-3), cost


def test_a_round_over_budget_is_refused_and_keeps_its_figures(away: Elsewhere) -> None:
    write_record(away.world.repo, {**record(away.world.repo), "budget_usd": 3 * CALL})
    code, out, err = away.run("round", "CR-101")
    assert code == EXIT_BUDGET, (code, out, err)
    assert record(away.world.repo)["driver_figures"], out


def test_only_an_accepted_command_moves_a_threads_figures(away: Elsewhere) -> None:
    held = record(away.world.repo)
    held["crs"].append({**held["crs"][0], "id": "CR-102", "order": 2})
    write_record(away.world.repo, held)
    for args, cr in (
        (("CR-102", "--lease", "99"), "CR-102"),  # the thread's first: kept where it says
        (("CR-101",), "CR-101"),
        (("CR-102", "--lease", "99"), "CR-101"),
    ):
        code, out, err = away.run("round", *args)
        assert (code == 0) is (args == ("CR-101",)), (args, out, err)
        assert [x["cr"] for x in record(away.world.repo)["driver_figures"]] == [cr], args


@pytest.mark.parametrize("sent", [True, False])
def test_close_and_pause_pass_with_a_driver_elsewhere(away: Elsewhere, sent: bool) -> None:
    w = away.world
    label = NO_FIGURES
    if sent:
        assert away.run("round", "CR-101")[0] == 0
        held = record(w.repo)
        held["driver_figures"][0]["received"] = BEFORE_HANDBACK
        write_record(w.repo, held)
        label = f"Mac, figures of {local_hhmm(BEFORE_HANDBACK)}"
    away.mac.worktree()
    code, out, err = away.run("handback", "CR-101", "ready", "done", "--no-pr", thread=None)
    assert code == 0, (out, err)
    cost = away.lines()[0]
    assert label in cost, cost
    # the user accepts the last CR: the batch pauses on those figures, then closes
    code, said, failed = w.chantier("order", "accept", "CR-101", "--note", "keep it")
    assert code == 0 and record(w.repo)["status"] == "paused", (said, failed)
    code, said, failed = w.chantier("close", "--yes")
    assert code == 0, (said, failed)
    archive = changes(w.repo) / "5-archives" / "batches" / "batch-01.json"
    text = archive.read_text(encoding="utf-8")
    assert "my-copy" not in text and SECRET not in text, text
    receipt = json.dumps(json.loads(text)["cost_receipt"])
    assert label in receipt, receipt
