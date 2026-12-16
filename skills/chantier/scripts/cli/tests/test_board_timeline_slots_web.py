"""The Timeline's slot lines, rendered for real: the shipped module builds the lines and the legend
under Node (`web_timeline_slots_render.mjs`, browser globals stubbed, 6 pixels a character) from
prepared `timeline.slots` data. The Surface data is prepared: no server gives it yet. Node is on
every runner the project's CI uses; a machine with none skips the renders."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")
UTC = {**os.environ, "TZ": "UTC"}  # the clock times are the viewer's: pin them

START = "2026-12-01T10:00:00Z"
NOW = "2026-12-01T12:00:00Z"  # 120 minutes: 12 pixels a minute
LINE = 42  # a slot line's height, in pixels


def at(minute: int) -> str:
    return f"2026-12-01T{10 + minute // 60:02d}:{minute % 60:02d}:00Z"


def project(*stretches: tuple[int, int | None, int, int | None, bool]) -> list[dict[str, Any]]:
    return [
        {
            "from": at(a),
            "to": None if b is None else at(b),
            "used": used,
            "total": total,
            "held_back": held,
        }
        for a, b, used, total, held in stretches
    ]


def surface(*stretches: tuple[int, int | None, int, int, int, bool]) -> list[dict[str, Any]]:
    return [
        {
            "from": at(a),
            "to": None if b is None else at(b),
            "used": used,
            "total": total,
            "others": others,
            "capped": capped,
        }
        for a, b, used, total, others, capped in stretches
    ]


PROJECT = project((0, 30, 0, 4, False), (30, 60, 3, 4, False), (60, None, 4, 4, False))
FIXTURES: dict[str, dict[str, Any]] = {
    "one-line": {"slots": {"project": PROJECT, "surface": None}},
    "none": {"slots": None},
    "no-project": {"slots": {"surface": None}},
    "two-lines": {
        "slots": {
            "project": project((0, 30, 2, 4, False), (30, 60, 2, 4, True), (60, None, 4, 4, False)),
            "surface": surface(
                (0, 30, 6, 8, 4, False), (30, 60, 8, 8, 4, True), (60, None, 8, 8, 4, False)
            ),
        }
    },
    "figures": {
        "slots": {
            "project": project(
                (0, 30, 3, 2, False), (30, 60, 0, 4, False), (60, None, 2, None, False)
            ),
            "surface": None,
        }
    },
    "zero": {
        "slots": {
            "project": project((0, 30, 0, 0, False), (30, None, 1, 0, False)),
            "surface": None,
        }
    },
    "narrow": {
        "slots": {
            "project": project((0, 2, 2, 4, True), (2, 4, 2, 4, False), (4, None, 3, 4, False)),
            "surface": None,
        }
    },
    "before": {
        "slots": {
            "project": project((-30, 30, 1, 4, False), (30, None, 2, 4, False)),
            "surface": None,
        }
    },
    "french": {
        "lang": "fr",
        "slots": {
            "project": project((0, 30, 2, 4, True)),
            "surface": surface((0, 30, 8, 8, 4, True)),
        },
    },
}
for _name, _f in FIXTURES.items():
    _f.setdefault("start", START)
    _f.setdefault("now", NOW)


@pytest.fixture(scope="module")
def pages() -> dict[str, dict[str, Any]]:
    if NODE is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [NODE, str(HERE / "web_timeline_slots_render.mjs"), str(WEB)],
        input=json.dumps(FIXTURES),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=UTC,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    found: dict[str, dict[str, Any]] = json.loads(done.stdout)
    return found


def boxes(page: dict[str, Any]) -> list[tuple[str, str]]:
    """Each box's classes and text, in the page's order."""
    return re.findall(r'<div class="slot (\w+)"[^>]*><span>([^<]*)</span>', page["rows"])


def test_a_batch_with_no_surface_data_draws_one_line_and_three_legend_entries(
    pages: dict[str, dict[str, Any]],
) -> None:
    page = pages["one-line"]
    assert page["height"] == LINE
    assert page["rows"].count('class="slotline ') == 1 and "Project slots" in page["rows"]
    assert "Surface slots" not in page["rows"]
    assert boxes(page) == [("idle", "0/4"), ("some", "3/4"), ("full", "4/4")]
    assert " cap" not in page["rows"] and "held back" not in page["rows"]
    legend = re.findall(r"</i>([^<]+)</li>", page["legend"])
    assert legend == ["none running", "some free", "full"]


@pytest.mark.parametrize("name", ["none", "no-project"])
def test_no_project_list_draws_nothing(pages: dict[str, dict[str, Any]], name: str) -> None:
    assert pages[name] == {"height": 0, "rows": "", "legend": ""}


def test_prepared_surface_data_draws_two_lines_the_orange_box_and_held_back(
    pages: dict[str, dict[str, Any]],
) -> None:
    page = pages["two-lines"]
    assert page["height"] == 2 * LINE and page["rows"].count('class="slotline ') == len(
        ("project", "surface")
    )
    assert "Surface slots" in page["rows"]
    found = boxes(page)
    assert found[:3] == [("some", "2/4"), ("some", "2/4 · held back"), ("full", "4/4")]
    assert found[3:] == [
        ("some", "6/8"),
        ("cap", "8/8 · full: 4 in other projects"),
        ("full", "8/8"),  # the project is full too: the plain full box, not the orange one
    ]
    assert re.findall(r"</i>([^<]+)</li>", page["legend"]) == [
        "none running",
        "some free",
        "full",
        "surface limit reached",
    ]


def test_the_figures_over_the_total_idle_zero_and_unknown(pages: dict[str, dict[str, Any]]) -> None:
    assert boxes(pages["figures"]) == [("full", "3/2"), ("idle", "0/4"), ("some", "2/?")]
    assert boxes(pages["zero"]) == [("idle", "0/0"), ("full", "1/0")]
    assert "the total was not recorded" in pages["figures"]["rows"]


def test_a_box_too_narrow_for_its_text_has_none_and_keeps_its_tooltip(
    pages: dict[str, dict[str, Any]],
) -> None:
    found = boxes(pages["narrow"])
    assert found[:2] == [("some", ""), ("some", "")]  # 24 px: neither "2/4" nor the words fit
    assert found[2] == ("some", "3/4")
    assert re.search(
        r'title="Project slots · 2/4 · held back · 10:00 → 10:02', pages["narrow"]["rows"]
    )
    assert 'aria-label="Project slots · 2/4 · 10:02 → 10:04' in pages["narrow"]["rows"]


def test_the_words_give_way_to_the_figures_before_the_box_is_left_empty(
    pages: dict[str, dict[str, Any]],
) -> None:
    # 5 minutes is 60 px: "2/4 · held back" (15 characters, 90 px) does not fit, "2/4" does
    narrow = {
        "slots": {"project": project((0, 5, 2, 4, True), (5, None, 2, 4, False)), "surface": None}
    }
    done = subprocess.run(
        [NODE or "node", str(HERE / "web_timeline_slots_render.mjs"), str(WEB)],
        input=json.dumps({"x": {"start": START, "now": NOW, **narrow}}),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=UTC,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert boxes(json.loads(done.stdout)["x"])[0] == ("some", "2/4")


def test_a_stretch_never_reaches_before_the_first_start(pages: dict[str, dict[str, Any]]) -> None:
    rows = pages["before"]["rows"]
    assert "10:00 → 10:30" in rows and "09:30" not in rows


def test_the_tooltip_names_the_line_the_figures_the_times_and_the_duration(
    pages: dict[str, dict[str, Any]],
) -> None:
    rows = pages["two-lines"]["rows"]
    assert 'title="Project slots · 4/4 · 11:00 → now · 1 h 00"' in rows
    assert (
        'title="Surface slots · 8/8 · full: 4 in other projects · 10:30 → 11:00 · 30 min"' in rows
    )


def test_the_same_labels_in_french(pages: dict[str, dict[str, Any]]) -> None:
    page = pages["french"]
    assert "Slots du projet" in page["rows"] and "Slots de la surface" in page["rows"]
    assert ("some", "2/4 · retenu") in boxes(page)
    assert ("cap", "8/8 · plein : 4 dans d&#39;autres projets") in boxes(page)
    assert re.findall(r"</i>([^<]+)</li>", page["legend"]) == [
        "aucun en cours",
        "il en reste",
        "plein",
        "limite de la surface atteinte",
    ]
