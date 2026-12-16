"""What the Timeline, the Gantt and the time cards draw of a closed batch, under Node: the shipped
model `model/batch-draw.js` (`web_batch_draw.mjs`, browser globals stubbed) turns a batch record
and its `batch.times` answer into one description. One fixture per source, and a mix. A machine
with no Node skips the runs."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")
UTC = {**os.environ, "TZ": "UTC"}

OPENED = "2026-12-01T09:00:00Z"
CLOSED = "2026-12-01T12:00:00Z"


def at(minute: int) -> str:
    return f"2026-12-01T{10 + minute // 60:02d}:{minute % 60:02d}:00Z"


def cr(name: str, result: str = "merged", **more: Any) -> dict[str, Any]:
    return {"cr": name, "title": name, "result": result, "rounds": 1, "pr": "#1", **more}


def rec(*crs: dict[str, Any], opened: str | None = OPENED, closed: str | None = CLOSED) -> Any:
    return {"batch": "batch-9", "opened": opened, "closed": closed, "crs": list(crs)}


def found(name: str, source: str, file: str | None = "ok", **more: Any) -> dict[str, Any]:
    return {"cr": name, "source": source, "file": file, "shipped": None, "ended": None, **more}


def ans(*crs: dict[str, Any], unreadable: int = 0) -> dict[str, Any]:
    return {"crs": list(crs), "unreadable": unreadable, "files_missing": 0}


STEPS = [
    {"name": "Round 1", "at": at(0), "round": 1, "result": None},
    {"name": "Shipped", "at": at(10), "round": 1, "result": None},
    {"name": "Shipped", "at": at(11), "round": 1, "result": None},
    {"name": "Merged", "at": at(30), "round": None, "result": None},
    {"name": "Blocked", "at": at(40), "round": None, "result": "late"},
]
RUN = {
    "start": at(0),
    "end": at(30),
    "result": "merged",
    "steps": [{"kind": "coder", "round": 1, "start": at(5)}],
}
RECORD = found(
    "CR-1", "record", None, ended=at(30), times={"runs": [RUN], "segments": [], "rounds": []}
)

FIXTURES: dict[str, dict[str, Any]] = {
    "record": {"rec": rec(cr("CR-1")), "answer": ans(RECORD)},
    "archive": {
        "rec": rec(cr("CR-1")),
        "answer": ans(found("CR-1", "archive", ended=at(30), steps=STEPS)),
    },
    "archive_no_end": {
        "rec": rec(cr("CR-1", "cancelled")),
        "answer": ans(found("CR-1", "archive", steps=STEPS[:2])),
    },
    "dates_end_only": {
        "rec": rec(cr("CR-1")),
        "answer": ans(found("CR-1", "record_dates", "missing", ended=at(30))),
    },
    "dates_both": {
        "rec": rec(cr("CR-1")),
        "answer": ans(found("CR-1", "record_dates", "missing", shipped=at(5), ended=at(30))),
    },
    "none_started": {
        "rec": rec(cr("CR-1"), cr("CR-2", pr=None, rounds=2)),
        "answer": ans(
            found("CR-1", "none", "missing", shipped=at(5), ended=at(30)),
            found("CR-2", "none", "missing"),
        ),
    },
    "unstarted": {
        "rec": rec(cr("CR-1", "cancelled", rounds=0, pr=None)),
        "answer": ans(found("CR-1", "none", "missing")),
    },
    "whole_batch": {
        "rec": rec(cr("CR-1", "cancelled", rounds=0, pr=None)),
        "answer": ans(found("CR-1", "none", "missing")),
    },
    "no_date": {
        "rec": rec(cr("CR-1", "cancelled", rounds=0, pr=None), opened=None, closed=None),
        "answer": ans(found("CR-1", "none", "missing")),
    },
    "mixed": {
        "rec": rec(cr("CR-1"), cr("CR-2"), cr("CR-3")),
        "answer": ans(
            RECORD,
            found("CR-2", "archive", ended=at(30), steps=STEPS),
            found("CR-3", "record_dates", "missing", shipped=at(5), ended=at(30)),
            unreadable=2,
        ),
    },
    "french": {
        "lang": "fr",
        "rec": rec(cr("CR-1")),
        "answer": ans(found("CR-1", "archive", ended=at(30), steps=STEPS)),
    },
}


@pytest.fixture(scope="module")
def drawn() -> dict[str, dict[str, Any]]:
    if NODE is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [NODE, str(HERE / "web_batch_draw.mjs"), str(WEB)],
        input=json.dumps(FIXTURES),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=UTC,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    out: dict[str, dict[str, Any]] = json.loads(done.stdout)
    return out


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_a_closed_batch_ends_on_its_close_has_no_slots_and_is_never_empty(
    drawn: dict[str, dict[str, Any]], name: str
) -> None:
    d = drawn[name]
    assert d["closed"] is True
    assert d["slots"] is None
    assert d["rows"] and d["ganttRows"]
    assert d["end"] == (CLOSED if name != "no_date" else None)
    assert d["notes"]["all"] or name == "record"


@pytest.mark.parametrize(
    ("name", "source", "draw", "start_unknown"),
    [
        ("record", "record", "bar", False),
        ("archive", "archive", "bar", False),
        ("dates_both", "record_dates", "bar", False),
        ("dates_end_only", "record_dates", "end", True),
        ("unstarted", "unstarted", "cross", False),
    ],
)
def test_each_source_is_drawn_its_own_way(
    drawn: dict[str, dict[str, Any]], name: str, source: str, draw: str, start_unknown: bool
) -> None:
    item = drawn[name]["items"]["CR-1"]
    assert (item["source"], item["draw"], item["startUnknown"]) == (source, draw, start_unknown)


def test_a_cr_with_no_time_but_a_round_is_named_and_one_not_started_has_no_lane(
    drawn: dict[str, dict[str, Any]],
) -> None:
    assert drawn["none_started"]["items"]["CR-2"]["draw"] == "none"
    assert [lane["unit"] for lane in drawn["none_started"]["lanes"]] == ["CR-1", "CR-2"]
    assert drawn["none_started"]["lanes"][1]["none"] is True
    assert drawn["unstarted"]["lanes"] == [
        {"unit": "batch-9", "runs": 1, "none": False, "whole": True, "draw": "bar"}
    ]
    assert drawn["unstarted"]["items"]["CR-1"]["draw"] == "cross"
    assert drawn["no_date"]["lanes"] == [] and drawn["no_date"]["drawable"] is False


def test_a_card_of_a_cr_never_taken_says_nothing_more_than_a_live_one(
    drawn: dict[str, dict[str, Any]],
) -> None:
    for name, cr_id in (("none_started", "CR-2"), ("unstarted", "CR-1")):
        assert "No time in this batch" not in drawn[name]["cardLines"][cr_id]


def test_the_archive_words_its_two_shipped_steps_apart_and_flags_a_step_after_the_end(
    drawn: dict[str, dict[str, Any]],
) -> None:
    marks = drawn["archive"]["items"]["CR-1"]["marks"]
    assert [m[0] for m in marks] == [
        "Round 1",
        "PR opened",
        "New push",
        "Blocked",
    ]  # Merged is the end
    assert [m[1] for m in marks] == [False, False, False, True]


def test_two_marks_a_pixel_or_two_apart_are_one_dot(drawn: dict[str, dict[str, Any]]) -> None:
    assert drawn["archive"]["items"]["CR-1"]["grouped"] == ["Round 1", "2 steps", "Blocked"]


def test_an_archive_with_no_end_says_so(drawn: dict[str, dict[str, Any]]) -> None:
    item = drawn["archive_no_end"]["items"]["CR-1"]
    assert item["endNote"] is True and item["end"] is None


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("archive", "archived STATUS.json files"),
        ("dates_both", "batch record's dates"),
        ("none_started", "The CRs' step files (STATUS.json) are not on this machine."),
        ("mixed", "The step files of 1 CR are not on this machine."),
        ("whole_batch", "only when the batch opened and closed"),
        ("no_date", "The Graph tab shows its CRs"),
        ("mixed", "For 1 CR, only the dates of the batch record."),
        ("mixed", "2 STATUS.json files could not be read."),
    ],
)
def test_the_line_above_the_view_says_where_the_times_come_from(
    drawn: dict[str, dict[str, Any]], name: str, text: str
) -> None:
    assert text in drawn[name]["notes"]["all"]


def test_a_record_with_times_says_what_it_does_not_keep_and_a_missing_file_is_not_blamed(
    drawn: dict[str, dict[str, Any]],
) -> None:
    assert "never recorded" in drawn["record"]["notes"]["timeline"]
    assert "not on this machine" not in drawn["record"]["notes"]["all"]
    assert "not on this machine" in drawn["dates_end_only"]["notes"]["all"]


def test_the_words_follow_the_language(drawn: dict[str, dict[str, Any]]) -> None:
    assert drawn["french"]["items"]["CR-1"]["marks"][1][0] == "PR ouverte"
    assert "STATUS.json" in drawn["french"]["notes"]["all"]
