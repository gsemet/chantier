"""The readers of a CR that opens no PR, on records built in memory: its place (none, in a stack
or a series), its words (`findings ready` with `NOT VERIFIED` or `no verdict`), the ask `judge`
words, and how a done CR counts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from chantier.board.crs import followed_pr
from chantier.commands.forge_stack_apart import waiting
from chantier.commands.leftover import ended_words
from chantier.commands.opening import archived_merged
from chantier.core import no_pr
from chantier.core.no_pr_record import NoPr
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import CHANGES, Repo
from chantier.forge.batch_prs import to_read
from chantier.rails import series_predecessor
from chantier.rails_release import readiness_key
from chantier.stack_words import rebase_off
from chantier.stacks import chain
from chantier.status import words
from chantier.status.judge_words import findings_ask
from chantier.status.ready_line import findings_line

FOUND = {"head": "abcdef1234", "findings": "work/findings.md", "warnings": ["PR #9 stays open"]}


def entry(cr_id: str, status: str = "working", **fields: Any) -> CrEntry:
    return CrEntry(id=cr_id, status=status, path=f"x/{cr_id[3:]}-slug", **fields)


def batch(mode: str, *crs: CrEntry) -> BatchRecord:
    return BatchRecord(id="b", mode=mode, crs=list(crs))


@pytest.mark.parametrize("status", ["ready", "done"])
def test_a_cr_with_no_pr_holds_no_place_in_a_stack_or_a_series(status: str) -> None:
    found = entry("CR-1", status, no_pr=NoPr(**FOUND), pr="https://example.com/pr/9", branch="b1")
    above = entry("CR-2", pr_base="b1")
    assert [c.id for c in chain(batch("stack", found, above))] == ["CR-2"]
    assert series_predecessor([found, above], above) is None
    assert rebase_off(batch("stack", found, above), above) == (
        "a rebase off CR-1's branch (CR-1 ends with no PR)"
    )


@pytest.mark.parametrize(
    ("verdict", "word"),
    [
        ("VERIFIED", "findings ready"),
        ("NOT VERIFIED", "findings ready, NOT VERIFIED"),
        ("no verdict", "findings ready, no verdict"),
    ],
)
def test_a_findings_ready_cr_reads_its_word_and_its_verdict_everywhere(
    tmp_path: Path, verdict: str, word: str
) -> None:
    c = entry("CR-1", "ready", no_pr=NoPr(**{**FOUND, "verdict": verdict}))
    d = batch("stack", c, entry("CR-2"))
    assert words.label(c, 3, ready="findings ready") == f"🔵 {word} Notify 1/3"
    ask = findings_ask(Repo(tmp_path, tmp_path / ".git", {}), d, c)
    assert ask.startswith("findings-ready CR-1 slug")
    assert f"verdict: {verdict} at abcdef1" in ask and "warning: PR #9 stays open" in ask
    assert "`order accept CR-1" in ask
    assert readiness_key(ask, ["CR-1"]) == ("cr", "CR-1")
    line = findings_line(d, c)
    assert line.startswith(f"handed back: 🔵 {word} CR-1 slug no PR | findings: work/findings.md")
    assert "0 commits of its own" in line and line.endswith("(`help no-pr-accept`)")


def test_a_done_cr_counts_as_done_not_merged_nor_dropped() -> None:
    c = entry("CR-1", "done", no_pr=NoPr(**FOUND))
    assert (words.step(c), words.icon(c, [], True), words.severity(c)) == ("Done", "☑️", "green")
    assert words.label(c, 3) == "☑️ done"
    plain = batch("parallel", entry("CR-2", "merged"))
    assert ended_words(plain) == "merged or cancelled"
    assert ended_words(batch("parallel", c, *plain.crs)) == "merged, done or cancelled"


@pytest.mark.parametrize(
    ("stage", "delivery", "status", "met"),
    [
        ("5-archives", True, None, True),
        ("4-batch/3-done", True, None, True),
        ("5-archives", True, "cancelled", True),
        ("5-archives", False, "cancelled", False),
        ("5-archives", False, None, True),
    ],
)
def test_a_dependency_on_a_done_cr_is_met_with_no_status_json(
    tmp_path: Path, stage: str, delivery: bool, status: str | None, met: bool
) -> None:
    """`delivery.md` is read first (`STATUS.json` may be ignored in git); with neither, merged."""
    folder = tmp_path / CHANGES / stage / "260101-0000-7-looked-into"
    folder.mkdir(parents=True)
    if delivery:
        text = no_pr.delivery_text("2026-01-01T00:00:00Z", "done in CR-1", None, [])
        (folder / "delivery.md").write_text(text, encoding="utf-8")
    if status:
        (folder / "STATUS.json").write_text(json.dumps({"state": status}), encoding="utf-8")
    assert archived_merged(Repo(tmp_path, tmp_path / ".git", {}), "looked-into") is met


@pytest.mark.parametrize(
    ("status", "no_pr", "followed"),
    [("ready", True, False), ("done", True, False), ("ready", False, True)],
)
def test_the_pr_of_a_cr_that_ends_with_no_pr_is_never_followed(
    status: str, no_pr: bool, followed: bool
) -> None:
    pr = "https://github.com/o/r/pull/9"
    c = entry("CR-1", status, pr=pr, **({"no_pr": NoPr(**FOUND)} if no_pr else {}))
    d = batch("stack", c)
    assert (followed_pr(c), to_read(d)) == ((pr, True) if followed else (None, False))
    left_out = waiting(d).get(9)
    assert left_out == (None if followed else ("CR-1", "ends with no PR"))
