"""The Chief of Staff's watcher tells a slot left idle (`forge/watch_stack.py`):
a slot free and a CR takeable for 20 minutes, once per episode and run, in any batch mode, with its
next block; never the Foreman's watcher, and it records nothing. No test sleeps: the watcher runs
on an injected monotonic time and `clock.fix` pins the wall clock."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import SKILL
from watch_fakes import served

from chantier import __version__
from chantier.core import clock, surface_words
from chantier.core.records import EventRecord
from chantier.core.repo import Repo
from chantier.declare.watch import HELP
from chantier.forge import autostart, watch_stack
from chantier.forge.watch import Watch
from chantier.forge.watch_lines import IDLE_DIRECT, IDLE_FOREMAN, SLOT_IDLE
from chantier.forge.watch_reads import Rules

FM, COS = "fm-1", "cos-1"
T0 = "2026-12-01T10:00:00Z"
RUN_S = 400
CRS = {
    "CR-1": {"status": "working", "order": 1},
    "CR-2": {"status": "queued", "order": 2},
}


def ev(t: str, kind: str, cr: str | None = None, **more: Any) -> EventRecord:
    return EventRecord(t=t, actor="driver", kind=kind, cr=cr, **more)


def story(slots: int = 2) -> list[EventRecord]:
    """A batch open with two slots, two CRs added, the first taken: a slot free, CR-2 takeable."""
    return [
        ev(T0, "open", slots=slots),
        ev(T0, "add", "CR-1"),
        ev(T0, "add", "CR-2"),
        ev(T0, "take", "CR-1", lease=1),
    ]


def write(repo: Path, events: list[EventRecord], crs: dict[str, Any], **fields: Any) -> None:
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "id": "batch-01",
        "status": "running",
        "mode": "parallel",
        "slots": 2,
        "foreman_transcript": FM,
        "crs": [{"id": k, **v} for k, v in crs.items()],
    } | fields
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    (folder / "events.jsonl").write_text(
        "".join(e.model_dump_json() + "\n" for e in events), encoding="utf-8"
    )


def line(words: str, tail: str) -> str:
    return SLOT_IDLE.format(words=words, tail=tail)


def idle(cr: str, since: str) -> str:
    return f"slot idle since {clock.local_hhmm(since)}: {cr} takeable"


def after(minutes: int) -> str:
    return clock.after(minutes * 60, T0)


# (case, session, the record's changes, the slots of the story, the plan: (second, minutes after
# T0 on the wall clock, the record's new changes or None), the lines told)
ROWS: list[Any] = [
    ("19 minutes", COS, {}, 2, [(0, 19, None)], []),
    ("20 minutes", COS, {}, 2, [(0, 20, None)], [line(idle("CR-2", T0), IDLE_FOREMAN)]),
    (
        "direct mode",
        COS,
        {"steering": "direct"},
        2,
        [(0, 20, None)],
        [line(idle("CR-2", T0), IDLE_DIRECT)],
    ),
    (
        "once per episode",
        COS,
        {},
        2,
        [(0, 20, None), (60, 45, None)],
        [line(idle("CR-2", T0), IDLE_FOREMAN)],
    ),
    ("the Foreman's watcher", FM, {}, 2, [(0, 30, None)], []),
    ("a paused batch", COS, {"status": "paused"}, 2, [(0, 30, None)], []),
    ("every slot held", COS, {}, 1, [(0, 30, None)], []),
    ("0 slots", COS, {}, 0, [(0, 30, None)], []),
    (
        "a budget stop seen gone",
        COS,
        {"budget_usd": 1, "spent_usd": 2},
        2,
        [(0, 30, None), (50, 40, {"spent_usd": 0}), (150, 59, None), (250, 61, None)],
        [line(idle("CR-2", after(40)), IDLE_FOREMAN)],
    ),
]


def _apply(repo: Path, events: list[EventRecord], slots: int, fields: dict[str, Any]) -> None:
    crs = {k: dict(v) for k, v in CRS.items()}
    if slots == 1:
        crs["CR-2"]["status"] = "working"
    write(repo, events, crs, slots=slots, **fields)


@pytest.mark.parametrize("row", [pytest.param(r[1:], id=r[0]) for r in ROWS])
def test_the_chief_of_staffs_watcher_tells_a_slot_idle_once_per_episode_and_records_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch, row: tuple[Any, ...]
) -> None:
    session, fields, slots, plan, want = row
    monkeypatch.setattr(autostart, "session_key", lambda: session)
    monkeypatch.setattr(clock, "_fixed", [])
    events = story(slots)
    fields = {**fields}
    _apply(repo, events, slots, fields)
    clock.fix(after(plan[0][1]))
    folder = repo / ".agents" / "changes" / "4-batch"
    found = Repo.find()
    before = {p.name: p.read_bytes() for p in folder.parent.rglob("*") if p.is_file()}
    w = Watch(
        found,
        0,
        __version__,
        Rules(wake_every=0.0, stream=True),
        served(found),
    )
    told: list[str] = []
    for t in range(RUN_S):  # noqa: PLR1702 - a replay loop over the plan
        for at, minutes, change in plan:
            if t == at:
                clock.fix(after(minutes))
                if change:
                    fields |= change
                    _apply(repo, events, slots, fields)
        w.poll(float(t))
        told += [x for x in w.tell(float(t)) if x.startswith("watch: slot idle")]
    w.close()
    assert told == want
    after_ = {p.name: p.read_bytes() for p in folder.parent.rglob("*") if p.is_file()}
    assert after_ == before | {"batch.json": after_["batch.json"]}  # only the test's own edits


def test_a_surface_hold_back_seen_gone_times_twenty_minutes_again(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = ["held back by the surface"]
    monkeypatch.setattr(
        surface_words, "take_held_back", lambda *_a, **_k: held[0] if held else None
    )
    monkeypatch.setattr(autostart, "session_key", lambda: COS)
    monkeypatch.setattr(clock, "_fixed", [])
    _apply(repo, story(), 2, {})
    found = Repo.find()
    w = Watch(found, 0, __version__, Rules(wake_every=0.0, stream=True), served(found))
    told: list[str] = []
    for t in range(RUN_S):
        if t == 0:
            clock.fix(after(30))
        if t == 100:  # noqa: PLR2004
            held.clear()  # the watcher sees it gone at 40 minutes
            clock.fix(after(40))
        if t == 200:  # noqa: PLR2004
            clock.fix(after(59))
        if t == 300:  # noqa: PLR2004
            clock.fix(after(61))
        w.poll(float(t))
        told += [x for x in w.tell(float(t)) if x.startswith("watch: slot idle")]
    w.close()
    assert told == [line(idle("CR-2", after(40)), IDLE_FOREMAN)]


def test_a_pause_drops_when_a_slot_was_first_seen_free_for_a_waiting_cr(repo: Path) -> None:
    _apply(repo, story(), 2, {"status": "paused"})
    look = watch_stack.Look()
    look.freed_at = {"CR-2": T0}
    look.read(Repo.find(), 0.0, True)
    assert not look.freed_at


def test_the_cards_and_the_help_say_the_slot_idle_line() -> None:
    card = (SKILL / "references" / "topics" / "watcher-events.md").read_text(encoding="utf-8")
    assert "slot idle" in card
    assert "a slot idle, once per episode and run" in HELP
