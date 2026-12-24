"""A `take stack` made due, each time it is: `stack_due`, and `stack_upkeep`'s lines: the `status`
lines (`stack_line`'s step, the stack overdue, the state), the CRs a running driver was not told
of, and the growth of the mergeable part."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from chantier.core import clock
from chantier.core.records import AskRecord, BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.stack_upkeep import grown, overdue, state_line, status_lines, unnoted
from chantier.stacks import stack_due, to_come

PR = "https://github.com/o/r/pull/"
REPO = cast(Repo, SimpleNamespace(config={"default_branch": "main"}))
T0, T1, T2 = "2026-12-01T10:00:00Z", "2026-12-01T10:10:00Z", "2026-12-01T10:20:00Z"


def cr(n: int, **kw: Any) -> CrEntry:
    fields: dict[str, Any] = {"status": "ready", "pr": f"{PR}{n}", "order": n}
    return CrEntry(id=f"CR-{n}", **{**fields, **kw})


def batch(crs: list[CrEntry], **kw: Any) -> BatchRecord:
    return BatchRecord(**{"id": "batch-01", "mode": "stack", "crs": crs, **kw})


def ev(kind: str, cr_id: str | None, t: str, **kw: Any) -> EventRecord:
    return EventRecord(t=t, actor="foreman", kind=kind, cr=cr_id, **kw)


def back(n: int, t: str) -> EventRecord:
    return ev("handback", f"CR-{n}", t, result="ready")


def named(ids: list[str]) -> str:
    return f"{', '.join(ids)} ({', '.join(PR + i[3:] for i in ids)})"


HOLDS_NO_SLOT = "; it holds no slot: start it now, even with every slot held"
LINE = (
    f"stack: take stack now: CR-1, CR-2 ({PR}1, {PR}2) ready with a PR, not stacked yet "
    "(`take stack --epoch <n>`); it holds no slot: start it now, even with every slot held"
)
STACKED = {"stacked": True}
MERGED = {"status": "merged", "stacked": True}


@pytest.mark.parametrize(
    ("crs", "extra", "due"),
    [
        ([cr(1), cr(2)], {}, ["CR-1", "CR-2"]),
        ([cr(2), cr(1)], {}, ["CR-1", "CR-2"]),
        ([cr(1), cr(2, pr=None)], {}, []),
        ([cr(1), cr(2, status="working")], {}, []),
        ([cr(1), cr(2)], {"stack_agent": "agent-s"}, []),
        ([cr(1, **STACKED), cr(2)], {}, ["CR-2"]),
        ([cr(1, **MERGED), cr(2)], {}, []),
        ([cr(1, **MERGED), cr(2), cr(3)], {}, ["CR-2", "CR-3"]),
        ([cr(1, **STACKED), cr(2, **STACKED), cr(3), cr(4)], {}, ["CR-3", "CR-4"]),
        ([cr(1, **STACKED), cr(2, **STACKED), cr(3)], {}, ["CR-3"]),
        ([cr(1, **STACKED), cr(2, **STACKED)], {}, []),
        ([cr(1, **STACKED), cr(2), cr(3)], {"stack_agent": "agent-s"}, []),
        ([cr(1, **MERGED), cr(2, **STACKED), cr(3), cr(4, pr=None)], {}, ["CR-3"]),
        ([cr(1, **STACKED), cr(2, after=["CR-3"]), cr(3, status="working")], {}, []),
        ([cr(1), cr(2), cr(3, after=["CR-4"]), cr(4, status="working")], {}, ["CR-1", "CR-2"]),
        ([cr(1), cr(2, after=["CR-3"]), cr(3, status="working")], {}, []),
        ([cr(1), cr(2, after=["CR-3"]), cr(3, order=3)], {}, ["CR-1", "CR-2", "CR-3"]),
        ([cr(1), cr(2, kind="release"), cr(3, kind="fix")], {}, []),
        ([cr(1), cr(2)], {"mode": "parallel"}, []),
        ([cr(1), cr(2)], {"status": "paused"}, []),
    ],
)
def test_a_stack_is_due(crs: list[CrEntry], extra: dict[str, Any], due: list[str]) -> None:
    d = batch(crs, **extra)
    assert [c.id for c in stack_due(d)] == due
    step = [x for x in status_lines(REPO, d, [], T0) if x.startswith("stack: take")]
    line = f"stack: take stack now: {named(due)} ready with a PR, not stacked yet "
    assert step == ([line + "(`take stack --epoch <n>`)" + HOLDS_NO_SLOT] if due else [])
    assert due != ["CR-1", "CR-2"] or step == [LINE]


def take(*found: int) -> EventRecord:
    """A `take stack` that found the CRs of `found` due."""
    return ev("take", None, T1, lease=1, crs=[f"CR-{n}" for n in found])


TAKE = take(1, 2)
DRIVER = {"stack_agent": "agent-s"}


@pytest.mark.parametrize(
    ("crs", "extra", "events", "want"),
    [
        ([cr(1, **STACKED), cr(2)], DRIVER, [back(2, T0), TAKE], []),
        ([cr(1, **STACKED), cr(2)], DRIVER, [TAKE, back(2, T2)], ["CR-2"]),
        ([cr(1, **STACKED), cr(2, **STACKED)], DRIVER, [TAKE, back(2, T2)], []),
        ([cr(1, **STACKED), cr(2)], {}, [TAKE, back(2, T2)], []),
        ([cr(1, **STACKED), cr(2)], {**DRIVER, "status": "paused"}, [TAKE, back(2, T2)], []),
    ],
)
def test_the_crs_the_running_driver_was_not_told_of(
    crs: list[CrEntry], extra: dict[str, Any], events: list[EventRecord], want: list[str]
) -> None:
    assert [c.id for c in unnoted(batch(crs, **extra), events)] == want


def at(t: str, minutes: int) -> str:
    return clock.after(minutes * 60, t)


CLEARED = ev("agent", "stack", T2, agent=None)


@pytest.mark.parametrize(
    ("crs", "extra", "events", "now", "want"),
    [
        ([cr(1), cr(2)], {}, [back(1, T0), back(2, T1)], at(T1, 29), None),
        ([cr(1), cr(2)], {}, [back(1, T0), back(2, T1)], at(T1, 30), (["CR-1", "CR-2"], T1)),
        (
            [cr(1), cr(2), cr(3)],
            {},
            [back(3, T0), back(1, T1), back(2, T2)],
            at(T1, 30),
            (["CR-1", "CR-2", "CR-3"], T1),
        ),
        ([cr(1, **STACKED), cr(2)], {}, [back(2, T0)], at(T0, 30), (["CR-2"], T0)),
        ([cr(1), cr(2)], {}, [back(1, T0), back(2, T1), CLEARED], at(T1, 31), None),
        (
            [cr(1), cr(2)],
            {},
            [back(1, T0), back(2, T1), CLEARED],
            at(T2, 30),
            (["CR-1", "CR-2"], T2),
        ),
        ([cr(1), cr(2)], DRIVER, [back(1, T0), back(2, T1)], at(T2, 60), None),
        ([cr(1), cr(2)], {"mode": "parallel"}, [back(1, T0), back(2, T1)], at(T2, 60), None),
        ([cr(1), cr(2)], {"status": "paused"}, [back(1, T0), back(2, T1)], at(T2, 60), None),
    ],
)
def test_a_stack_is_overdue_thirty_minutes_after_it_fell_due(
    crs: list[CrEntry],
    extra: dict[str, Any],
    events: list[EventRecord],
    now: str,
    want: tuple[list[str], str] | None,
) -> None:
    got = overdue(batch(crs, **extra), events, now)
    assert (None if got is None else ([c.id for c in got[0]], got[1])) == want


T3 = "2026-12-01T10:30:00Z"
LEFT = [back(1, T0), back(2, T1), TAKE, CLEARED]  # the stack driver left the two unplaced
TWO, THREE = [cr(1), cr(2)], [cr(1), cr(2), cr(3)]
WAITS = [*TWO, cr(3, after=["CR-4"]), cr(4, status="cancelled")]
ONE_GONE = [cr(1), cr(2, status="cancelled"), cr(3)]
HELD_3 = [back(3, T0), ev("hold", "CR-3", T0)]  # held when the stack driver was taken
UNHELD_3 = ev("unhold", "CR-3", T3)
HELD_2 = [ev("hold", "CR-2", T1), ev("unhold", "CR-2", T1)]


@pytest.mark.parametrize(
    ("crs", "events", "since"),
    [
        (TWO, LEFT, None),
        (TWO, [*LEFT, ev("ship", "CR-1", T3)], T3),
        (TWO, [*LEFT, back(2, T3)], T3),
        (THREE, [*LEFT, back(3, T3), ev("ship", "CR-3", at(T3, 9))], T3),
        (THREE, [*HELD_3, *LEFT, UNHELD_3], T3),
        (WAITS, [back(3, T0), *LEFT, ev("cancel", "CR-4", T3)], T3),
        (THREE, [back(3, T0), *LEFT, ev("ship", "CR-3", T3)], T3),
        (ONE_GONE, [*HELD_3, *LEFT, UNHELD_3], T3),
        (THREE, [*HELD_3, *LEFT[:3], ev("unhold", "CR-3", T1), CLEARED], T2),
        (TWO, [*LEFT[:3], *HELD_2, CLEARED], None),
        (TWO, [back(1, T0), back(2, T1), ev("take", None, T1), CLEARED], T2),
    ],
    ids=[
        "nothing new",
        "a new ship",
        "a new ready hand-back",
        "a CR newly ready",
        "held at the take, unheld",
        "a dependency cancelled since",
        "a ship of one not due at the take",
        "one left cancelled, another unheld",
        "unheld while the driver ran",
        "due at the take, held and unheld before the clearing",
        "a take that recorded nothing",
    ],
)
def test_a_stack_a_stack_driver_left_unplaced_is_overdue_only_after_something_new(
    crs: list[CrEntry], events: list[EventRecord], since: str | None
) -> None:
    d = batch(crs)
    due = [c.id for c in stack_due(d)]
    early = overdue(d, events, at(since or T3, 29))
    got = overdue(d, events, at(since or T3, 30))
    assert early is None
    assert (None if got is None else ([c.id for c in got[0]], got[1])) == (
        (due, since) if since else None
    )
    said = [x for x in status_lines(REPO, d, events, at(T3, 30)) if x.startswith("stack not")]
    line = (
        f"stack not formed: {named(due)} left unplaced by the stack driver taken at "
        f"{clock.local_hhmm(T1)}; read its hand-back"
    )
    assert said == ([] if since else [line])


@pytest.mark.parametrize(
    ("crs", "more", "since"),
    [
        (TWO, [], T2),
        ([cr(1), cr(2, **STACKED), cr(3)], [], T2),
        (TWO, [ev("hold", "CR-1", T2), ev("unhold", "CR-1", T3)], T3),
    ],
    ids=["both placed", "one placed back, one left", "unheld after the clearing"],
)
def test_a_cr_the_stack_driver_placed_then_held_and_unheld_is_overdue_again(
    crs: list[CrEntry], more: list[EventRecord], since: str
) -> None:
    order = ev("stack-order", None, T2, crs=["CR-1", "CR-2"])
    events = [back(1, T0), back(2, T1), back(3, T1), take(1, 2, 3), order, CLEARED, *more]
    d = batch(crs)
    got = overdue(d, events, at(since, 30))
    due = [c.id for c in stack_due(d)]
    assert got is not None and ([c.id for c in got[0]], got[1]) == (due, since)
    assert not [x for x in status_lines(REPO, d, events, at(T3, 30)) if x.startswith("stack not")]


def test_a_take_before_the_stack_fell_due_leaves_the_overdue_rule_as_it_was() -> None:
    events = [back(1, T0), take(), back(2, T1), CLEARED]
    got = overdue(batch([cr(1), cr(2)]), events, at(T2, 30))
    assert got is not None and got[1] == T2


def test_status_prints_the_overdue_line_after_the_step_in_local_time() -> None:
    d = batch([cr(1), cr(2)])
    events = [back(1, T0), back(2, T1)]
    assert status_lines(REPO, d, events, at(T1, 29)) == [LINE]
    late = f"stack overdue: {named(['CR-1', 'CR-2'])} ready since {clock.local_hhmm(T1)}"
    assert status_lines(REPO, d, events, at(T1, 30)) == [LINE, late]


OUT = {"stacked": True, "pr_draft": False}
SAID = "(the record's; `forge-stack show` reads the forge)"


@pytest.mark.parametrize(
    ("crs", "want"),
    [
        ([cr(1), cr(2)], []),
        ([cr(1, **MERGED), cr(2)], []),
        ([cr(1, **STACKED), cr(2, **STACKED)], [f"stack: 2 PRs stand, none mergeable yet {SAID}"]),
        (
            [cr(1, **OUT), cr(2, **OUT), cr(3, **STACKED), cr(4, pr=None)],
            [
                f"stack: 2 of 3 PRs mergeable: merge CR-2 {PR}2 (the top of the mergeable part); "
                f"to come: CR-3, CR-4 {SAID}"
            ],
        ),
        (
            [cr(1, **OUT), cr(2, **OUT)],
            [
                f"stack: 2 of 2 PRs mergeable: merge CR-2 {PR}2 (the top of the mergeable part); "
                f"to come: none {SAID}"
            ],
        ),
    ],
)
def test_the_stacks_state_line_from_the_record(crs: list[CrEntry], want: list[str]) -> None:
    assert state_line(REPO, batch(crs)) == want


def ask(*ids: int) -> AskRecord:
    pairs = " ".join(f"CR-{n}={PR}{n}" for n in ids)
    return AskRecord(id="A-1", text=f"stack-ready-to-merge merge CR-x {pairs}", sent=T0)


@pytest.mark.parametrize(
    ("crs", "asks", "want"),
    [
        ([cr(1, **OUT), cr(2, **OUT)], [], True),
        ([cr(1, **OUT), cr(2, **OUT)], [ask(1)], True),
        ([cr(1, **OUT), cr(2, **OUT)], [ask(1, 2)], False),
        ([cr(1, **OUT), cr(2, **STACKED)], [ask(1, 2)], False),
        ([cr(2, **OUT, order=1), cr(1, **OUT, order=2)], [ask(1, 2)], False),
        ([cr(1, **MERGED), cr(2, **OUT)], [ask(1, 2)], False),
        ([cr(1, **STACKED), cr(2, **STACKED)], [], False),
        ([cr(1, pr_draft=False), cr(2, status="working", pr=None)], [], False),
        ([cr(1, **OUT), cr(2, **OUT)], [ask(1), AskRecord(id="A-2", text="question CR-2 x")], True),
    ],
)
def test_the_mergeable_part_grew_since_the_stacks_last_ask(
    crs: list[CrEntry], asks: list[AskRecord], want: bool
) -> None:
    assert grown(REPO, batch(crs), asks) is want


@pytest.mark.parametrize(
    ("fields", "come"),
    [
        ({"pr": None}, True),
        ({"status": "working", "stacked": False}, True),
        ({"status": "working", "stacked": True}, False),
        ({"status": "ready", "stacked": False}, False),
        ({"status": "working", "stacked": True, "pr_base": "elsewhere"}, True),
    ],
)
def test_a_cr_not_placed_yet_is_to_come(fields: dict[str, Any], come: bool) -> None:
    d = BatchRecord(id="batch-01", mode="stack", crs=[cr(1, branch="b-1", **fields)])
    assert to_come(d, d.crs[0], REPO) is come
