"""Which asks of a batch the surface watch and `surface read` leave out: one another event says
again (`repeat`), and one with nothing left of what it speaks of (`over`)."""

from __future__ import annotations

from typing import Any

import pytest
from surface_fakes import T, batch_ask, batch_crs

from chantier.board import surface_events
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
