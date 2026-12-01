"""A CR a running release holds back is proposed for merge again once that release finishes, in
each of the ways it finishes; in a stack, once the held PRs left draft."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Chantier

from chantier.core.records import AskRecord, BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.status.due import due

HELD, ASKED, OVER, TURNED = (f"2026-01-0{n}T00:00:00Z" for n in (1, 2, 3, 4))
PR = "https://github.com/o/r/pull/1"
ENDS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "released": (
        {"status": "merged", "merged_at": OVER},
        {"kind": "order", "order_kind": "merged"},
    ),
    "gone": ({"status": "cancelled", "left_to": "3-ready"}, {"kind": "cancel"}),
    "abandoned": ({"status": "abandoned"}, {"kind": "order", "order_kind": "abandon"}),
}


def event(kind: str, cr: str, t: str, **more: Any) -> EventRecord:
    return EventRecord(t=t, actor="foreman", kind=kind, cr=cr, **more)


def world(mode: str, release: dict[str, Any], held: dict[str, Any], ask: str) -> BatchRecord:
    """CR-1 a release that does not wait for CR-2, which was handed back ready while it ran."""
    crs = [
        CrEntry(id="CR-1", order=1, kind="release", attempts=1, **release),
        CrEntry(id="CR-2", order=2, status="ready", pr=PR, **held),
    ]
    asks = [AskRecord(id="A-1", text=ask, sent=ASKED)]
    return BatchRecord(
        id="batch-01",
        status="running",
        slots=2,
        foreman_epoch=3,
        mode=mode,
        stack_agent="agent-s",
        crs=crs,
        asks=asks,
    )


def lines(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[str]:
    return [x.text for x in due(repo, d, events) if x.kind in {"judge", "restack"}]


@pytest.mark.parametrize("way", ENDS)
def test_a_held_cr_is_due_again_once_the_release_finishes(
    repo: Any, chantier: Chantier, way: str
) -> None:
    here = Repo.find(repo)
    back = event("handback", "CR-2", HELD, result="ready")
    running = world("parallel", {"status": "working"}, {}, "pr-in-draft CR-2")
    assert not lines(here, running, [back])
    fields, kw = ENDS[way]
    done = world("parallel", fields, {}, "pr-in-draft CR-2")
    events = [back, event(cr="CR-1", t=OVER, **kw)]
    assert [x for x in lines(here, done, events) if x.startswith("CR-2 handed back")]
    done.asks.append(AskRecord(id="A-2", text="ready-to-merge CR-2", sent=TURNED))
    assert not lines(here, done, events)


@pytest.mark.parametrize("way", ENDS)
def test_in_a_stack_the_held_prs_turn_ready_then_the_stack_is_asked_again(
    repo: Any, chantier: Chantier, way: str
) -> None:
    here = Repo.find(repo)
    fields, kw = ENDS[way]
    back = event("handback", "CR-2", HELD, result="ready")
    events = [back, event(cr="CR-1", t=OVER, **kw)]
    drafts = world("stack", fields, {"pr_draft": True, "stacked": True}, "stack-ready-to-merge")
    said = "\n".join(lines(here, drafts, events))
    assert "release done: CR-1: send the stack driver agent-s the note `release done: CR-1`" in said
    assert "CR-2 out of draft bottom up" in said and "handed back" not in said
    turned = world("stack", fields, {"pr_draft": False, "stacked": True}, "stack-ready-to-merge")
    events.append(event("pr-draft", "CR-2", TURNED, draft=False))
    said = "\n".join(lines(here, turned, events))
    assert "release done" not in said
    assert "CR-2 handed back stack-ready-to-merge, no ask yet" in said
