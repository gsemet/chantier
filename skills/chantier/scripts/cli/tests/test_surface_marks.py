"""Which asks of a batch the surface watch and `surface read` leave out: one another event says
again (`repeat`), and one with nothing left of what it speaks of (`over`). And the link
both give a CR: its PR, else its issue, else the Board's page or the folder."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Chantier, Surface
from surface_fakes import Run, Surface2, T, batch_ask, batch_crs

from chantier.board import surface_events
from chantier.core import waits
from chantier.core.records import BatchRecord, EventRecord

MERGED, DRAFT, READY = {"status": "merged"}, "pr-in-draft CR-1 u", {"status": "ready"}
STACK = "stack-ready-to-merge s merge CR-2 v CR-1=u CR-2=v"
BLOCKED, ASKED = {"status": "blocked"}, "question CR-1 which way?"
PUSH, BATCH = "CR-1: push b refused", "blocked batch-01 in a worktree"
INBOX = "question for the user: which?"
HANDOVER = {"order": "O-1", "t": T, "from_status": "working"}
# the ask, read, CR-1, then an event of CR-1 or what waits (kind, CR), whether it is repeat or over
MARKS: list[tuple[str, str, bool, dict[str, Any], str | tuple[str, str | None], str]] = [
    ("merged, unread", "ready-to-merge CR-1", False, MERGED, "", "over"),
    ("cancelled, read", ASKED, True, {"status": "cancelled"}, "", "over"),
    ("ended, another ask read", PUSH, True, MERGED, "", "over"),
    ("ended, another ask unread", PUSH, False, MERGED, "", "new"),
    ("merge gone", "ready-to-merge CR-1", True, READY, "", "over"),
    ("merge not seen yet", "ready-to-merge CR-1", False, READY, "", "new"),
    ("stack, one CR left", STACK, False, MERGED, "", "new"),
    ("draft, taken back", DRAFT, True, {"status": "working"}, "", "over"),
    ("draft", DRAFT, True, READY, "", "new"),
    ("block, then taken", "blocked CR-1 x", True, {"status": "working"}, "take", "over"),
    ("block handed over", "blocked CR-1 x", True, {"handover": HANDOVER}, "", "over"),
    ("question pending", ASKED, True, {"status": "working"}, "", "new"),
    ("question, still blocked", ASKED, True, BLOCKED, "handback", "new"),
    ("question answered", ASKED, True, {"status": "working"}, "handback", "over"),
    ("approval open", ASKED, True, {}, ("approval", "CR-1"), "repeat"),
    ("budget gone", "budget spent", True, {}, "", "over"),
    ("of the batch", BATCH, True, {}, "", "new"),
    ("an inbox item's", INBOX, False, {}, ("question", None), "new"),
]


@pytest.mark.parametrize(
    ("text", "read", "fields", "after", "mark"),
    [m[1:] for m in MARKS],
    ids=[m[0] for m in MARKS],
)
def test_an_ask_is_marked_repeat_or_over_by_what_is_left_of_it(
    text: str, read: bool, fields: dict[str, Any], after: Any, mark: str
) -> None:
    crs = batch_crs(**fields)
    if text == STACK:
        crs[1]["status"] = "ready"
    asks = [batch_ask(1, text, read=T if read else None)]
    d = BatchRecord.model_validate({"id": "batch-01", "crs": crs, "asks": asks})
    then, waits = (after, []) if isinstance(after, str) else ("", [after])
    later = {"t": "2026-11-20T11:00:00Z", "actor": "a", "kind": then, "cr": "CR-1"}
    events = [EventRecord.model_validate(later)] if then else []
    needs = [{"kind": kind, "cr": cr} for kind, cr in waits]
    (e,) = surface_events.marked(surface_events.of_project(d, [], events), needs)
    assert (e["repeat"], e["over"]) == (mark == "repeat", mark == "over")


def test_an_ask_of_an_ended_batch_is_over_once_read() -> None:
    asks = [batch_ask(1, BATCH, read=T), batch_ask(2, BATCH)]
    record = {"id": "batch-01", "status": "paused", "crs": batch_crs("merged"), "asks": asks}
    events = surface_events.of_project(BatchRecord.model_validate(record), [], [])
    assert [e["over"] for e in surface_events.marked(events, [])[1:]] == [True, False]


ISSUE, PR = "https://github.com/acme/alpha/issues/7", "https://github.com/acme/alpha/pull/10"
JIRA = "https://acme.atlassian.net/browse/P-1"
LOCAL = "C:/Users/someone/issue.md"
FOLDER = "4-batch/2-actives/001-import"
NO_PR: dict[str, Any] = {"pr": None}
PUSHED = {"asks": [batch_ask(1, PUSH)]}
WAIT = waits.make("w1", "answer", "", None, "Which way?") | {"since": T}
RELEASE = NO_PR | {"kind": "release", "cost_usd": 6.0, "grant": {"budget_usd": 5.0}}
# CR-1, the batch's other fields, what its `issue:` line holds, the link (None: the Board or folder)
LINKS: list[tuple[str, dict[str, Any], dict[str, Any], str, str | None]] = [
    ("block", NO_PR | BLOCKED, {}, ISSUE, ISSUE),
    ("block, a Jira issue in the specification", NO_PR | BLOCKED, {}, JIRA, JIRA),
    ("question", NO_PR | {"waits": [WAIT]}, {}, ISSUE, ISSUE),
    ("ask on a queued CR", NO_PR | {"status": "queued"}, PUSHED, ISSUE, ISSUE),
    ("release amount", RELEASE, {}, ISSUE, ISSUE),
    ("PR wins", BLOCKED, {}, ISSUE, PR),
    ("PR in draft wins", READY | {"pr_draft": True}, PUSHED, ISSUE, PR),
    ("no web address", NO_PR | BLOCKED, {}, LOCAL, None),
    ("no issue", NO_PR | BLOCKED, {}, "", None),
]


@pytest.fixture
def two(surface: Surface, monkeypatch: pytest.MonkeyPatch) -> Surface2:
    return Surface2(surface, monkeypatch)


@pytest.mark.parametrize("case", [x[1:] for x in LINKS], ids=[x[0] for x in LINKS])
def test_a_cr_is_linked_to_its_pr_else_its_issue_by_the_watch_and_the_read(
    two: Surface2, chantier: Chantier, case: tuple[dict[str, Any], dict[str, Any], str, str | None]
) -> None:
    fields, batch, issue, link = case
    folder = two.root / "projects" / "alpha" / "changes" / FOLDER
    folder.mkdir(parents=True)
    name = "03-change-spec.md" if issue == JIRA else "01-intent.md"
    (folder / name).write_text(f"# Import\n\nissue: {issue}\n", encoding="utf-8")
    two.batch(crs=batch_crs(path=FOLDER, **fields), **batch)
    run = Run(two.watch())
    (told,) = run.told()
    run.w.close()
    assert (link or "&b=batch-01") in told
    read = "\n".join(chantier("surface", "read")[1])
    listed = [x for x in read.splitlines() if "CR-1" in x]
    assert listed and all((link or f"/changes/{FOLDER}") in x for x in listed)
    assert LOCAL not in str(two.data())  # a public key reads this data


def test_an_inbox_items_question_is_linked_to_its_issue(two: Surface2, chantier: Chantier) -> None:
    item = two.root / "projects" / "alpha" / "changes" / "1-inbox" / "idea"
    item.mkdir(parents=True)
    (item / "01-intent.md").write_text(f"# Idea\n\nissue: {ISSUE}\n", encoding="utf-8")
    (item / waits.FILE).write_text(waits.file_text([WAIT]), encoding="utf-8")
    run = Run(two.watch())
    (told,) = run.told()
    run.w.close()
    assert ISSUE in told and ISSUE in "\n".join(chantier("surface", "read")[1])
