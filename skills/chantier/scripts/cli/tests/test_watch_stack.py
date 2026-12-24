"""The Chief of Staff's watcher tells a stack left overdue (`forge/watch_stack.py`): once per CR and
run, with its next block, in the plain and the `--stream` forms; never the Foreman's watcher, and
it records nothing. No test sleeps: the watcher runs on an injected monotonic time and
`clock.fix` pins the wall clock."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import SKILL
from watch_fakes import served

from chantier import __version__
from chantier.core import clock
from chantier.core.records import EventRecord
from chantier.core.repo import Repo
from chantier.declare.watch import HELP
from chantier.forge import autostart
from chantier.forge.schemas import PUBLISHED
from chantier.forge.watch import EVENTS, Watch
from chantier.forge.watch_lines import OVERDUE_DIRECT, OVERDUE_FOREMAN, STACK_OVERDUE
from chantier.forge.watch_reads import Rules

FM, COS = "fm-1", "cos-1"
PR = "https://github.com/o/r/pull/"
T1, T2, T3 = "2026-12-01T10:00:00Z", "2026-12-01T10:05:00Z", "2026-12-01T10:50:00Z"
THIRD_AT = 100  # the monotonic second a third CR turns ready, its hand-back at T3
RUN_S = 200


def cr(n: int) -> dict[str, Any]:
    return {"id": f"CR-{n}", "status": "ready", "order": n, "pr": f"{PR}{n}", "pr_draft": False}


def write(repo: Path, crs: int, **fields: Any) -> None:
    """The stack batch's record (`batch.json`) and its ready hand-backs (`events.jsonl`)."""
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "id": "batch-01",
        "status": "running",
        "mode": "stack",
        "foreman_transcript": FM,
        "crs": [cr(n) for n in range(1, crs + 1)],
    } | fields
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    events = folder / "events.jsonl"
    if events.is_dir():
        return
    lines = [
        EventRecord(t=t, actor="driver", kind="handback", cr=f"CR-{n}", result="ready")
        for n, t in zip(range(1, crs + 1), (T1, T2, T3), strict=False)
    ]
    events.write_text("".join(e.model_dump_json() + "\n" for e in lines), encoding="utf-8")


def line(ids: list[int], tail: str) -> str:
    named = f"{', '.join(f'CR-{n}' for n in ids)} ({', '.join(f'{PR}{n}' for n in ids)})"
    words = f"stack overdue: {named} ready since {clock.local_hhmm(T2)}"
    return STACK_OVERDUE.format(words=words, tail=tail)


TWO_F, TWO_D = line([1, 2], OVERDUE_FOREMAN), line([1, 2], OVERDUE_DIRECT)
THREE_F = line([1, 2, 3], OVERDUE_FOREMAN)

# (case, minutes after T2 on the wall clock, the record's changes, the session's key, a third CR
# at THIRD_AT, the stream form, wake_every, the events file unreadable, the told (second, line))
ROWS: list[Any] = [
    ("29 minutes", 29, {}, COS, False, True, 0.0, False, []),
    ("30 minutes, stream", 30, {}, COS, False, True, 0.0, False, [(20, TWO_F)]),
    ("30 minutes, plain", 30, {}, COS, False, False, 0.0, False, [(20, TWO_F)]),
    ("30 minutes, wake_every", 30, {}, COS, False, True, 30.0, False, [(30, TWO_F)]),
    ("a third CR", 30, {}, COS, True, True, 0.0, False, [(20, TWO_F), (THIRD_AT + 20, THREE_F)]),
    ("direct mode", 30, {"steering": "direct"}, COS, False, True, 0.0, False, [(20, TWO_D)]),
    ("the Foreman's watcher", 30, {}, FM, False, True, 0.0, False, []),
    ("a stack driver", 30, {"stack_agent": "a-1"}, COS, False, True, 0.0, False, []),
    ("a paused batch", 30, {"status": "paused"}, COS, False, True, 0.0, False, []),
    ("a parallel batch", 30, {"mode": "parallel"}, COS, False, True, 0.0, False, []),
    ("unreadable events", 30, {}, COS, False, True, 0.0, True, []),
]


@pytest.mark.parametrize("row", [pytest.param(r[1:], id=r[0]) for r in ROWS])
def test_the_chief_of_staffs_watcher_tells_a_stack_overdue_once_per_cr_and_records_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch, row: tuple[Any, ...]
) -> None:
    minutes, fields, session, third, stream, wake_every, broken, want = row
    monkeypatch.setattr(autostart, "session_key", lambda: session)
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(clock.after(minutes * 60, T2))
    folder = repo / ".agents" / "changes" / "4-batch"
    if broken:
        (folder / "events.jsonl").mkdir(parents=True)
    write(repo, 2, **fields)
    found = Repo.find()
    w = Watch(found, 0, __version__, Rules(wake_every=wake_every, stream=stream), served(found))
    told: list[tuple[int, str]] = []
    before: dict[str, bytes] = {}
    for t in range(RUN_S):
        if third and t == THIRD_AT:
            write(repo, 3, **fields)
        if t == 0 or (third and t == THIRD_AT):
            before = {p.name: p.read_bytes() for p in folder.parent.rglob("*") if p.is_file()}
        reason = w.poll(float(t))
        if reason == EVENTS:
            block = w.tell(float(t)) if stream else w.lines(EVENTS)
            told += [(t, x) for x in block[:-1] if x.startswith("watch: stack overdue")]
            assert block[-1].startswith("watch: ")  # the overdue line comes before the last line
            if not stream:
                break
        else:
            assert reason is None  # the watcher never ends on it
    w.close()
    assert told == want
    after = {p.name: p.read_bytes() for p in folder.parent.rglob("*") if p.is_file()}
    assert after == before  # no event, no journal line, no record written
    assert not any("overdue" in t or "stack" in t for t in PUBLISHED)


def test_no_watcher_tells_a_stack_a_stack_driver_left_unplaced(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(autostart, "session_key", lambda: COS)
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(clock.after(60 * 60, T2))
    write(repo, 2)
    events = repo / ".agents" / "changes" / "4-batch" / "events.jsonl"
    took = [
        EventRecord(t=T2, actor="foreman", kind="take", lease=1, crs=["CR-1", "CR-2"]),
        EventRecord(t=T2, actor="foreman", kind="agent", cr="stack", agent=None),
    ]
    with events.open("a", encoding="utf-8") as f:
        f.write("".join(e.model_dump_json() + "\n" for e in took))
    found = Repo.find()
    for _ in range(2):  # a restarted watcher reads the rule from the events too
        w = Watch(found, 0, __version__, Rules(wake_every=0.0, stream=True), served(found))
        for t in range(RUN_S // 4):
            if w.poll(float(t)) == EVENTS:
                assert not [x for x in w.tell(float(t)) if "stack overdue" in x]
        w.close()


def test_the_cards_and_the_help_say_the_stack_overdue_line() -> None:
    card = (SKILL / "references" / "topics" / "watcher-events.md").read_text(encoding="utf-8")
    assert "stack overdue" in card and "take stack" in card
    assert "a stack overdue, once per CR and run" in HELP
