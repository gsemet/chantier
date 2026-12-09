"""The rules a session is pointed at: the `batch:` line of `status` points at the floor and says to
run the brief again after a compaction; a Foreman is given the command that reads the project's."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batch_helpers import host, open_batch
from conftest import SKILL, Chantier

from chantier.core.records import BatchRecord
from chantier.plugin_files import skill_dir
from chantier.status.ready_line import batch_line


def test_the_batch_line_ends_with_the_pointer_to_the_floor() -> None:
    repo: Any = SimpleNamespace(config={"default_branch": "main"})
    line = batch_line(repo, BatchRecord(id="batch-1", mode="parallel"), [], set())
    floor = skill_dir() / "references" / "floor.md"
    pointer = f"; floor: {floor.as_posix()} (after a compaction, run your brief again)"
    assert line.endswith(pointer)
    assert floor.is_file()


def test_a_foreman_is_given_the_command_that_reads_the_project_rules(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "claude")
    open_batch(repo, chantier, monkeypatch, "One")
    code, out, err = chantier("brief", "foreman", "--epoch", "1")
    assert code == 0, err
    brief = Path(out[-1].removeprefix("Read ").removesuffix(" whole, first."))
    facts = brief.read_text(encoding="utf-8").split("\n=== facts\n", 1)[1].splitlines()
    assert "project rules (above this card): $CHANTIER rules" in facts
    card = (SKILL / "references" / "foreman.md").read_text(encoding="utf-8")
    start = card.split("\nStart:\n", 1)[1].split("\n\n", 1)[0]
    assert start.index("`$CHANTIER rules`") < start.index("`$CHANTIER status`")
