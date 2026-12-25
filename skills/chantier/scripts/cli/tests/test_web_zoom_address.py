"""The Batch views' full page, zoom in the address and arrow origins, run for real:
`core/router.js`, the views' ranges, the Gantt's pill placement and the full page's buttons under
Node (`web_zoom_address.mjs`, browser globals stubbed, the Fullscreen API too). No Node, skips."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="no Node on this machine")


@pytest.fixture(scope="module")
def out() -> dict[str, Any]:
    assert NODE is not None
    done = subprocess.run(
        [NODE, str(HERE / "web_zoom_address.mjs"), str(WEB)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    parsed: dict[str, Any] = json.loads(done.stdout)
    return parsed


def test_the_address_zoom_is_read_for_each_view_that_zooms_and_a_bad_one_is_ignored(
    out: dict[str, Any],
) -> None:
    assert out["read"] == {
        "v=batch&t=timeline&z=0.5": "0.5",
        "v=batch&t=gantt&z=2": "2",
        "v=batch&t=kanban&z=70": "70",
        "v=batch&t=graph&z=540": "540",
        "p=*&v=batches&z=260": "260",
        "v=batch&t=cards&z=2": None,
        "v=prs&z=2": None,
        "v=batch&t=gantt&z=abc": None,
        "v=batch&t=gantt&z=": None,
    }
    assert out["write"] == {
        "gantt": "?p=chantier&v=batch&t=gantt&z=2",
        "none": "?p=chantier&v=batch&t=gantt",
        "cards": "?p=chantier&v=batch&t=cards",
        "batches": "?p=*&v=batches&z=260",
    }


def test_a_value_out_of_range_is_brought_inside_it(out: dict[str, Any]) -> None:
    assert out["ranges"] == {
        "timeline": [4, 0.01],
        "gantt": [1, 4],
        "kanban": [0.5, 1.5, 0.7],
        "graph": [540, 540, 124],
        "text": [1.5, None, None, None],
    }


def test_the_zoom_is_taken_once_written_in_place_and_dropped_by_a_move(out: dict[str, Any]) -> None:
    assert out["asked"] == "2.5" and out["taken"] == [2.5, None]
    assert out["calls"] == [  # the load keeps it, a zoom replaces (once), a move pushes without it
        ["replace", "?p=chantier&v=batch&t=gantt&z=2.5"],
        ["replace", "?p=chantier&v=batch&t=gantt&z=3"],
        ["push", "?p=chantier&v=batch&t=timeline"],
    ]
    assert out["fragment"] == "?p=chantier&v=home#limits"  # `#limits` and `#timing` outlive a load
    assert out["zoomFragment"] == "?p=chantier&v=batch&t=gantt&z=2#limits"


def test_an_arrow_s_pill_stays_in_view_on_the_origin_s_side(out: dict[str, Any]) -> None:
    pills = out["pills"]
    assert pills["visible"] == {"x": 206, "y": 200}  # beside the dot
    assert (pills["above"]["y"], pills["below"]["y"]) == (110, 390)  # the box's edge, inside
    assert pills["gone"] is None and pills["underColumn"] is None  # no arrow in view
    assert (pills["rightEdge"]["x"],) == (434,)  # no room on the right: on the dot's left


def test_pills_that_meet_are_stacked_apart_inside_the_view_and_clear_of_a_label(
    out: dict[str, Any],
) -> None:
    sp = out["spread"]
    assert sp["crash"] == [False, False] and sp["inside"] is True
    assert list(sp["top"].values()) == sorted(sp["top"].values())  # origin order, one under another
    assert sp["apart"] == {"0": 150, "1": 150}  # pills that do not meet stay
    assert sp["label"]["0"] >= 150 + 7 + 10  # moved below the label


def test_the_browser_s_full_screen_button_shows_only_in_the_full_page_where_offered(
    out: dict[str, Any],
) -> None:
    assert out["buttons"] == {
        "normal": ["data-fullpage"],
        "full": ["data-fullpage", "data-browserfs"],
        "noApi": ["data-fullpage"],
    }
