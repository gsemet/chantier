"""`next --epoch` keeps a stack batch's stack up to date: a `take stack` beside a standing stack, a
note to the running stack driver for a CR it was not told of, nothing when every ready CR is
stacked or held, and the stack's `judge` item once its mergeable part grew."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import events, open_batch, record, write_record
from conftest import Chantier

from chantier.core.records import AskRecord, BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.status.due import due

PR = "https://github.com/o/r/pull/"
T0, T1, T2 = "2026-12-01T10:00:00Z", "2026-12-01T10:10:00Z", "2026-12-01T10:20:00Z"


def batch(crs: list[dict[str, Any]], **fields: Any) -> BatchRecord:
    entries = [
        CrEntry(id=f"CR-{n}", order=n, **{"status": "ready", "pr": f"{PR}{n}", **c})
        for n, c in enumerate(crs, start=1)
    ]
    base = {"id": "batch-01", "mode": "stack", "status": "running", "foreman_epoch": 3}
    return BatchRecord(**{**base, "slots": 0, **fields}, crs=entries)


def ev(kind: str, cr: str | None, t: str, **kw: Any) -> EventRecord:
    return EventRecord(t=t, actor="foreman", kind=kind, cr=cr, **kw)


def back(n: int, t: str) -> EventRecord:
    return ev("handback", f"CR-{n}", t, result="ready")


STACKED = {"stacked": True}
OUT = {"stacked": True, "pr_draft": False}
DRIVER = {"stack_agent": "agent-s"}
TAKE = ev("take", None, T1, lease=1)
BESIDE = f"take stack now: CR-3 ({PR}3) ready with a PR, not stacked yet (`take stack --epoch 3`)"
BESIDE += "; it holds no slot: start it now, even with every slot held"
NOTE = (
    f"note to the stack driver agent-s: CR-3 ({PR}3) ready with a PR, not stacked yet; send it "
    "the note `ready: CR-3` (`help stack-joins`)"
)
COMPLETE = "handed back stack-ready-to-merge"  # the complete stack's item, tested apart
GROWN = 'stack mergeable up to CR-2 (2 PRs), no ask yet for it (`asks "stack-ready-to-merge …"`)'


def stack_ask(*ids: int) -> AskRecord:
    pairs = " ".join(f"CR-{n}={PR}{n}" for n in ids)
    return AskRecord(id="A-1", text=f"stack-ready-to-merge merge CR-2 {pairs}", sent=T0)


# (id, the batch's CRs, its fields, the events, the stack's due lines)
CASES: list[Any] = [
    ("beside a standing stack", [STACKED, STACKED, {}], {}, [back(3, T0)], [BESIDE]),
    (
        "every slot held",
        [STACKED, STACKED, {}, {"status": "working", "pr": None}],
        {"slots": 1},
        [back(3, T0)],
        [BESIDE],
    ),
    ("note to the driver", [STACKED, STACKED, {}], DRIVER, [TAKE, back(3, T2)], [NOTE]),
    ("held by the driver", [STACKED, STACKED, {}], DRIVER, [back(3, T0), TAKE], []),
    ("all stacked", [STACKED, STACKED, STACKED], {}, [], []),
    ("grown", [OUT, OUT, {"status": "working", **STACKED}], {}, [], [GROWN]),
    (
        "asked",
        [OUT, OUT, {"status": "working", **STACKED}],
        {"asks": [stack_ask(1, 2)]},
        [],
        [],
    ),
    (
        "grown since",
        [OUT, OUT, {"status": "working", **STACKED}],
        {"asks": [stack_ask(1)]},
        [],
        [GROWN],
    ),
    ("grown with a driver", [OUT, OUT, {"status": "working", **STACKED}], DRIVER, [], []),
]


@pytest.mark.parametrize(
    ("crs", "fields", "events", "want"), [x[1:] for x in CASES], ids=[x[0] for x in CASES]
)
def test_next_names_the_stacks_step_only_when_there_is_one(
    repo: Path,
    crs: list[dict[str, Any]],
    fields: dict[str, Any],
    events: list[EventRecord],
    want: list[str],
) -> None:
    found = due(Repo.find(), batch(crs, **fields), events)
    got = [x.text for x in found if x.unit == "stack" and COMPLETE not in x.text]
    assert got == want


def test_a_complete_stack_gets_one_judge_item_not_two(repo: Path) -> None:
    d = batch([OUT, OUT])
    got = [x.text for x in due(Repo.find(), d, [back(1, T0), back(2, T0)]) if x.unit == "stack"]
    assert len(got) == 1 and got[0].startswith("CR-1, CR-2 handed back stack-ready-to-merge")


@pytest.mark.parametrize("slots", ["1", "0"])
def test_take_stack_is_accepted_with_every_slot_held_and_with_none(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, slots: str
) -> None:
    one, _ = open_batch(
        repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack", "--slots", 1)
    )
    assert chantier("take", one, "--epoch", 1)[0] == 0  # the one slot is held
    if slots == "0":
        assert chantier("order", "slots", "--note", "0")[0] == 0
    code, out, err = chantier("take", "stack", "--epoch", 1)
    assert code == 0, err
    assert any(x.strip().startswith("lease: stack 1 (") for x in out)


def test_take_stack_records_the_crs_it_finds_due(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = open_batch(repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack"))
    data = record(repo)
    for n, c in enumerate(data["crs"], start=1):
        c.update(status="ready", pr=f"{PR}{n}")
    write_record(repo, data)
    code, _, err = chantier("take", "stack", "--epoch", 1)
    assert code == 0, err
    assert events(repo)[-1]["crs"] == ids  # what `stack not formed` may name (CR-671)
