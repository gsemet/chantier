"""A closed batch keeps its CRs' times (`close`'s record) and gives them on request
(`batch.times`): the same values the live board shows, nothing private, the sources told apart."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_board_history import World, entry

from chantier.board.api import ops
from chantier.board.times import timeline
from chantier.core import batch_records, newer_data
from chantier.core.cr_times import cr_times
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.history import close_record, cr_entry
from chantier.store.folder import FolderStore

OK, GONE = 200, 404


@pytest.fixture
def world(repo: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    return World(repo, monkeypatch)


SECRET = "SECRET-NOTE-TEXT"
KEYS = {"segments", "rounds", "verifier_at", "verdict", "verdict_at", "runs"}


def ev(t: str, kind: str, cr: str = "CR-1", **fields: Any) -> EventRecord:
    return EventRecord(t=f"2026-12-01T{t}Z", actor="x", kind=kind, cr=cr, **fields)


CASES: dict[str, tuple[list[EventRecord], CrEntry]] = {
    "merged-after-rounds": (
        [
            ev("09:00:00", "take"),
            ev("09:01:00", "round", round=1),
            ev("09:05:00", "phase", phase="inspector"),
            ev("09:10:00", "phase", phase="gate", note=SECRET),
            ev("09:15:00", "round", round=2),
            ev("09:20:00", "handback", result="ready"),
            ev("09:25:00", "phase", phase="verifier"),
            ev("09:28:00", "verdict", result="VERIFIED"),
            ev("09:30:00", "handback", result="merged"),
        ],
        CrEntry(id="CR-1", status="merged", merged_at="2026-12-01T09:31:00Z"),
    ),
    "blocked-then-resumed": (
        [
            ev("09:00:00", "take"),
            ev("09:01:00", "round", round=1),
            ev("09:10:00", "handback", result="blocked"),
            ev("09:30:00", "take"),
            ev("09:31:00", "round", round=2),
        ],
        CrEntry(id="CR-1", status="working"),
    ),
    "restarted-without-handback": (
        [ev("09:00:00", "take"), ev("09:05:00", "phase", phase="coder"), ev("09:10:00", "take")],
        CrEntry(id="CR-1", status="working"),
    ),
    "dropped-before-start": ([ev("09:00:00", "cancel")], CrEntry(id="CR-1", status="cancelled")),
    "done-no-pr": (
        [ev("09:00:00", "take"), ev("09:10:00", "handback", result="ready"),
         ev("09:20:00", "order", order_kind="accept")],
        CrEntry(id="CR-1", status="done"),
    ),
    "study-with-pr": (
        [ev("09:00:00", "take"), ev("09:02:00", "round", round=1)],
        CrEntry(id="CR-1", status="working", kind="study", study_pr=True),
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", CASES)
def test_the_record_keeps_what_the_live_board_shows(name: str) -> None:
    events, c = CASES[name]
    kept = cr_entry(c, {}, events)["times"]
    live = cr_times(events, c)
    lane = next((x for x in timeline(events, [c])["lanes"] if x["unit"] == c.id), None)
    assert {k: kept[k] for k in KEYS - {"runs"}} == {k: live[k] for k in KEYS - {"runs"}}
    assert set(kept) == KEYS
    runs = [
        {
            **{k: r[k] for k in ("start", "end", "result")},
            "steps": [{k: s[k] for k in ("kind", "round", "start")} for s in r["steps"]],
        }
        for r in (lane["runs"] if lane else [])
    ]
    assert kept["runs"] == runs
    assert SECRET not in json.dumps(kept)


def test_a_cr_never_taken_has_empty_lists_and_a_batch_with_no_event_has_no_times() -> None:
    c = CrEntry(id="CR-2", status="cancelled")
    empty = cr_entry(c, {}, [ev("09:00:00", "take")])["times"]
    assert empty["segments"] == empty["rounds"] == empty["runs"] == []
    assert "times" not in cr_entry(c, {}, [])
    assert "times" not in cr_entry(c, {})


def test_the_record_stays_at_schema_one() -> None:
    d = BatchRecord(id="batch-1", crs=[CrEntry(id="CR-1", status="merged")])
    found = close_record(d, "2026-12-01T10:00:00Z", None, {}, {}, CASES["dropped-before-start"][0])
    assert found["schema"] == batch_records.SCHEMA == 1
    assert "times" in found["crs"][0]


@pytest.mark.parametrize("old_times", [False, True], ids=["old-without-times", "old-with-times"])
def test_a_close_leaves_older_records_untouched_and_its_own_reads_with_no_newer_data(
    tmp_path: Path, old_times: bool
) -> None:
    folder = tmp_path / "5-archives" / "batches"
    folder.mkdir(parents=True)
    crs: list[dict[str, Any]] = [{"id": "CR-1", "status": "merged"}]
    if old_times:
        crs[0]["times"] = {"segments": [], "rounds": [], "runs": []}
    old = {"schema": 1, "batch": "batch-1", "state": "closed", "crs": crs}
    older = folder / "batch-01.json"
    older.write_text(json.dumps(old, indent=2), encoding="utf-8")
    before = older.read_bytes()
    repo = SimpleNamespace(
        store=FolderStore(tmp_path),
        changes=tmp_path,
        rel=lambda p: Path(p).resolve().relative_to(tmp_path.resolve()).as_posix(),
    )
    d = BatchRecord(id="batch-2", crs=[CrEntry(id="CR-2", status="merged")])
    record = close_record(d, "2026-12-01T10:00:00Z", None, {}, {}, CASES["merged-after-rounds"][0])
    record["number"] = 2
    batch_records.write_close(repo, record, "# batch-2\n")  # type: ignore[arg-type]
    assert older.read_bytes() == before
    reads = [
        batch_records.read_record(repo.store, folder / n)
        for n in ("batch-01.json", "batch-02.json")
    ]
    assert all(r is not None for r in reads)
    assert reads[1] is not None and "times" in reads[1]["crs"][0]
    assert newer_data.found() is None


def step(name: str, at: str, verdict: str = "", note: str = "") -> dict[str, str]:
    return {"name": name, "at": f"2026-11-20T{at}Z", "verdict": verdict, "note": note}


def status(*steps: dict[str, str]) -> str:
    return json.dumps({"agent": SECRET, "path": SECRET, "steps": list(steps)})


TIMES: dict[str, Any] = {
    "segments": [],
    "rounds": [],
    "verifier_at": None,
    "verdict": None,
    "verdict_at": None,
    "runs": [],
    "note": SECRET,
}


def ask(world: World, batch: str = "batch-9", access: str = "write") -> Any:
    return ops.call(
        world.board.ctx, "batch.times", {"project": world.board.id, "batch": batch}, access
    )


def test_each_cr_gets_the_first_source_it_has(world: World) -> None:
    world.status(
        "5-archives/a",
        status(
            step("Shipped", "09:00:00"),
            step("Merged", "09:40:00"),
            step("Note", "09:10:00", note=SECRET),
        ),
    )
    world.status("5-archives/notes", status(step("Note", "09:00:00", note=SECRET)))
    world.status("5-archives/bad", "{not json")
    world.status(
        "5-archives/ends",
        status(step("Merged", "09:40:00"), step("Long gate", "09:30:00", verdict="pass")),
    )
    crs = [
        entry("CR-1", times=TIMES, shipped="2026-11-20T08:00:00Z", ended="2026-11-20T08:30:00Z"),
        entry("CR-2", archive="5-archives/a", ended="2026-11-20T09:50:00Z"),
        entry("CR-3", archive="5-archives/notes", shipped="2026-11-20T09:00:00Z"),
        entry("CR-4", archive="5-archives/bad"),
        entry("CR-5", archive="5-archives/absent", ended="2026-11-20T10:00:00Z"),
        entry("CR-6", archive="5-archives/none"),
        entry("CR-7", archive="5-archives/ends"),
    ]  # fmt: skip
    world.closed("batch-9", crs)
    got = ask(world)
    assert got.status == OK
    by = {c["cr"]: c for c in got.data["crs"]}
    assert {k: (v["source"], v["file"]) for k, v in by.items()} == {
        "CR-1": ("record", None), "CR-2": ("archive", "ok"), "CR-3": ("record_dates", "ok"),
        "CR-4": ("none", "unreadable"), "CR-5": ("record_dates", "missing"),
        "CR-6": ("none", "missing"), "CR-7": ("archive", "ok"),
    }  # fmt: skip
    assert (got.data["files_missing"], got.data["unreadable"]) == (2, 1)
    assert by["CR-2"]["ended"] == "2026-11-20T09:50:00Z"  # the record's end, not the Merged step
    assert by["CR-7"]["ended"] == "2026-11-20T09:40:00Z"  # no record end: the Merged step
    assert [s["result"] for s in by["CR-7"]["steps"]] == ["pass", None]
    assert set(by["CR-1"]["times"]) == KEYS
    assert SECRET not in json.dumps(got.data)


@pytest.mark.parametrize(
    ("verdict", "word"),
    [("NOT VERIFIED: x", "NOT VERIFIED"), ("VERIFIED", "VERIFIED"), ("pass", "pass"),
     ("passed all of the checks", None), ("a whole sentence", None), ("", None)],
)  # fmt: skip
def test_a_step_gives_a_result_word_or_none(world: World, verdict: str, word: str | None) -> None:
    world.status("5-archives/a", status(step("Verdict", "09:00:00", verdict=verdict)))
    world.closed("batch-9", [entry("CR-1", archive="5-archives/a")])
    assert ask(world).data["crs"][0]["steps"][0]["result"] == word


def test_the_op_is_a_read_a_running_or_unknown_batch_is_not_found_and_state_has_no_times(
    world: World,
) -> None:
    world.closed("batch-9", [entry("CR-1", times=TIMES)])
    world.closed("batch-8", [], state="running")
    assert "batch.times" in ops.READ_OPS and "batch.times" in ops.NEWER_OPS
    assert ask(world, access="read").status == OK
    assert ask(world, "batch-8").status == GONE
    assert ask(world, "batch-77").status == GONE
    assert ask(world, "../x").status == GONE
    state = ops.call(world.board.ctx, "project.state", {"project": world.board.id}).data
    assert state is not None
    assert all("times" not in c for r in state["history"] for c in r["crs"])
    raw = Path(world.root) / "5-archives" / "batches" / "batch-9.json"
    assert "times" in json.loads(raw.read_text(encoding="utf-8"))["crs"][0]
