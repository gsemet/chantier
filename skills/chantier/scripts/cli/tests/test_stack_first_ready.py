"""The one ready CR before the first stack (`continuous-stack`): `next`, `status` and `judge` ask
it at once, as a one-PR stack ask behind others' drafts, as its own `ready-to-merge` when it is the
only PR of the chain; nothing once asked, and nothing when another rule owns the step."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from chantier.commands.judge import _no_ask
from chantier.core.records import AskRecord, BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.stack_read import names
from chantier.stack_upkeep import grown
from chantier.status.due import due, stack_judges

PR = "https://github.com/o/r/pull/"
REPO = cast(Repo, SimpleNamespace(config={"default_branch": "main", "remote": "origin"}))
T0, T1, T2 = "2026-12-01T10:00:00Z", "2026-12-01T10:10:00Z", "2026-12-01T10:20:00Z"
READY = {"status": "ready", "pr_draft": False, "pr_base": "main"}
DRAFT = {"status": "working", "pr_draft": True}
ON_OTHER = {**READY, "pr_base": "chantier/other"}
STACKED = {"stacked": True, "pr_draft": False}


def batch(crs: list[dict[str, Any]], **fields: Any) -> BatchRecord:
    entries = [
        CrEntry(id=f"CR-{n}", order=n, **{"pr": f"{PR}{n}", **c}) for n, c in enumerate(crs, 1)
    ]
    base = {"id": "batch-01", "mode": "stack", "status": "running", "foreman_epoch": 3}
    return BatchRecord(**{**base, "slots": 0, **fields}, crs=entries)


def back(n: int, t: str) -> EventRecord:
    return EventRecord(t=t, actor="foreman", kind="handback", cr=f"CR-{n}", result="ready")


def ask(text: str, t: str = T1) -> AskRecord:
    return AskRecord(id="A-1", text=text, sent=t)


def one(n: int) -> str:
    return (
        f"CR-{n} ready to merge, no stack yet, no ask yet "
        f'(`asks "stack-ready-to-merge CR-{n} {PR}{n}"`)'
    )


def alone(n: int) -> str:
    return f'CR-{n} handed back ready-to-merge, no ask yet (`asks "ready-to-merge CR-{n} …"`)'


BOTH = 'CR-1, CR-2 handed back stack-ready-to-merge, no ask yet (`asks "stack-ready-to-merge …"`)'
# (id, the CRs, the fields, the asks, the events, the due items of the stack's ready part)
CASES: list[Any] = [
    ("behind a draft", [DRAFT, READY], {}, [], [back(2, T0)], [one(2)]),
    ("below a draft", [READY, DRAFT], {}, [], [back(1, T0)], [one(1)]),
    ("between two", [DRAFT, READY, DRAFT], {}, [], [back(2, T0)], [one(2)]),
    ("short form", [DRAFT, READY], {}, [ask("stack-ready-to-merge CR-2 x")], [back(2, T0)], []),
    (
        "pair",
        [DRAFT, READY],
        {},
        [ask("stack-ready-to-merge CR-2=x merge CR-2 x")],
        [back(2, T0)],
        [],
    ),
    ("own ask", [DRAFT, READY], {}, [ask("ready-to-merge CR-2 x")], [back(2, T0)], []),
    (
        "asked before",
        [DRAFT, READY],
        {},
        [ask("ready-to-merge CR-2 x", T0)],
        [back(2, T1)],
        [one(2)],
    ),
    (
        "another CR's ask",
        [DRAFT, READY],
        {},
        [ask("ready-to-merge CR-1 x")],
        [back(2, T0)],
        [one(2)],
    ),
    (
        "only PR, others working",
        [{"status": "working", "pr": None}, READY],
        {},
        [],
        [back(2, T0)],
        [alone(2)],
    ),
    (
        "only PR, asked",
        [{"status": "working", "pr": None}, READY],
        {},
        [ask("ready-to-merge CR-2 x")],
        [back(2, T0)],
        [],
    ),
    ("only PR, chain complete", [READY], {}, [], [back(1, T0)], [alone(1)]),
    ("only PR, complete, asked", [READY], {}, [ask("ready-to-merge CR-1 x")], [back(1, T0)], []),
    ("on another branch", [DRAFT, ON_OTHER], {}, [], [back(2, T0)], []),
    ("in draft", [DRAFT, {**READY, "pr_draft": True}], {}, [], [back(2, T0)], []),
    ("stack driver", [DRAFT, READY], {"stack_agent": "agent-s"}, [], [back(2, T0)], []),
    ("two ready", [READY, READY], {}, [], [back(1, T0), back(2, T0)], [BOTH]),
    (
        "a stack stands",
        [STACKED, {**STACKED, "status": "working"}],
        {},
        [ask("stack-ready-to-merge CR-1 x")],
        [],
        [],
    ),
]


@pytest.mark.parametrize(
    ("crs", "fields", "asks", "events", "want"),
    [x[1:] for x in CASES],
    ids=[x[0] for x in CASES],
)
def test_the_first_ready_cr_is_asked_at_once(
    crs: list[dict[str, Any]],
    fields: dict[str, Any],
    asks: list[AskRecord],
    events: list[EventRecord],
    want: list[str],
) -> None:
    d = batch(crs, asks=asks, **fields)
    r = REPO
    found = [x.text for x in stack_judges(r, d, events)]
    assert found == want
    listed = [x.text for x in due(r, d, events) if x.kind == "judge"]
    assert listed == want  # one item, in `next` as in `status`: never two


def test_a_cr_handed_back_again_is_listed_again() -> None:
    d = batch([DRAFT, READY], asks=[ask("stack-ready-to-merge CR-2 x", T1)])
    r = REPO
    assert stack_judges(r, d, [back(2, T0)]) == []
    assert [x.text for x in stack_judges(r, d, [back(2, T0), back(2, T2)])] == [one(2)]


def test_a_complete_stack_of_several_crs_keeps_its_own_item() -> None:
    d = batch([READY, {**READY, "pr_base": "chantier/b"}])
    got = [x.text for x in stack_judges(REPO, d, [back(1, T0), back(2, T0)])]
    assert len(got) == 1 and got[0].startswith("CR-1, CR-2 handed back stack-ready-to-merge")


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("stack-ready-to-merge CR-2 https://x", {"CR-2"}),
        ("stack-ready-to-merge CR-9 https://x", set()),
        ("ready-to-merge CR-2 x", {"CR-2"}),
        ("stack-ready-to-merge https://s CR-1=https://a merge CR-1 https://a", {"CR-1"}),
        ("pr-in-draft CR-2 x", set()),
    ],
)
def test_what_an_ask_names(text: str, want: set[str]) -> None:
    assert names(text, ["CR-1", "CR-2"]) == want


def test_a_standing_stack_reads_the_short_form() -> None:
    crs = [{**STACKED, "status": "ready"}]
    d = batch(crs, asks=[ask("stack-ready-to-merge CR-1 x")])
    assert not grown(REPO, d, d.asks)
    d = batch(crs)
    assert grown(REPO, d, d.asks)


def test_judge_words_the_one_pr_ask_for_that_cr_alone() -> None:
    d = batch([DRAFT, READY])
    c = d.crs[1]
    got = _no_ask(REPO, d, c, [back(2, T0)], True)
    assert got[0] == "in the stack"
    assert got[1][0].startswith("no ask: CR-2 is in batch-01's stack")
    assert f'`asks "stack-ready-to-merge CR-2 {PR}2"`' in got[1][0]
    assert got[1][1] == f"for the stack's ask: CR-2={PR}2"
    assert got[1][2].startswith("local gate CR-2")
    assert not got[1][3:]
