"""CR-699: five workers wait for a command over 4 minutes in slices, so their cache stays warm.
The shipped page, cards and trigger are read; the gate log's two readers run on a prepared CR."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from batch_helpers import batch_of, changes, open_batch
from conftest import SKILL, Chantier

from chantier.commands.help import load_topics
from chantier.core.repo import Repo
from chantier.status.write import write_batch

REFS = SKILL / "references"
SLICED = ("coder", "verifier", "inspector", "debugger", "conflict-resolver")
NAMED = "a command that may last more than 4 minutes"


@pytest.mark.parametrize(
    "phrase",
    [
        "in foreground calls of 4 minutes at most",
        "never start it again",
        "2 hours at most",
        "Never `$CHANTIER gate`",
        "Coder, Verifier, Inspector, Debugger and Conflict resolver",
        "added review step",
        "On Copilot",
        "Never end your turn while it runs",
        "wait-end exit=",
        "Name it `.txt`, never `.log`",
        "one wait call per response, never two",
        "Start and wait in the same shell",
        "SECONDS+210",
        "AddSeconds(210)",
    ],
)
def test_the_page_says_the_exception(phrase: str) -> None:
    assert phrase in (REFS / "topics" / "worker-shell.md").read_text(encoding="utf-8")


def test_only_the_five_cards_and_the_trigger_name_the_long_command() -> None:
    topic = load_topics()["worker-shell"]
    lines = {}
    for role in topic.roles:
        card = (REFS / f"{role}.md").read_text(encoding="utf-8")
        (lines[role],) = [ln for ln in card.splitlines() if ln.startswith("Shell: ")]
    assert set(SLICED) < set(lines)
    assert {r for r, ln in lines.items() if NAMED in ln} == set(SLICED)
    assert len({lines[r] for r in SLICED}) == 1
    assert NAMED in topic.trigger
    inspector = (REFS / "inspector.md").read_text(encoding="utf-8")
    assert "Write nothing but the output file of a command you wait for in slices" in inspector


def test_a_workers_wait_file_is_not_taken_for_the_long_gates_log(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (cr,) = open_batch(repo, chantier, monkeypatch, "One")
    out = chantier("handoff", cr)[1]
    folder = Path(next(ln for ln in out if ln.startswith("folder: ")).split()[1])
    gates = folder / "work" / "gates"
    gates.mkdir(parents=True)
    (gates / "scenario-1234567.log").write_text("the long gate\n", encoding="utf-8")
    (gates / "verifier-r1-1.txt").write_text("a wait\nwait-end exit=0\n", encoding="utf-8")
    assert "last gate log scenario-1234567.log:" in chantier("handoff", cr)[1]
    write_batch(Repo.find(), batch_of(repo), changes(repo) / "4-batch")
    view = json.loads((folder / "STATUS.json").read_text(encoding="utf-8"))
    (shown,) = [d["path"] for d in view["documents"] if d["kind"] == "long gate log"]
    assert shown == "work/gates/scenario-1234567.log"
