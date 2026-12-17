"""The Batch DAG tab: its layout and markup run under Node (`web_dag_probe.mjs`, skipped with no
node), and the shipped files that must say the same (tabs, zoom, words, sheet, design notes)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

CRS, WAITS, PAIR = 17, 10, 2  # the mock batch: its CRs and its waits
WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def probe() -> dict[str, Any]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [node, str(Path(__file__).with_name("web_dag_probe.mjs")), str(WEB) + "/"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    out: dict[str, Any] = json.loads(done.stdout)
    return out


def test_the_strip_and_the_layers_of_the_mock_batch(probe: dict[str, Any]) -> None:
    assert probe["strip"] == [634, 637, 641, 644, 646, 647, 648]  # finished, then coming
    assert probe["layers"] == [[640, 642, 643, 650], [638, 645, 651, 654], [649], [653]]
    assert probe["mixedOrder"] == ["CR-3", "CR-4", "CR-2", "CR-1", "CR-5"]  # done, working, queued
    assert probe["recordLayers"] == probe["layers"] and probe["recordEdges"] == WAITS
    assert probe["edgeCount"] == WAITS and probe["cardSize"] == ["144x78"]
    assert probe["stripBelowLine"] < probe["layerTop"]


def test_no_crossing_no_overlap_and_no_route_through_a_card(probe: dict[str, Any]) -> None:
    assert probe["crossings"] == 0 and probe["routesCrossing"] == 0, probe["pairs"]
    assert probe["trespass"] == 0
    assert not probe["overlap"]["overlap"] and probe["overlap"]["gap"] >= probe["min"]["gap"]
    for key in ("out642", "in653", "in649"):
        xs = [x for _, x in probe["ports"][key]]
        assert len(set(xs)) == len(xs), key  # one port per wait


def test_odd_batches_draw_without_error(probe: dict[str, Any]) -> None:
    assert len(probe["cycle"]["cards"]) == PAIR
    assert probe["outside"]["edges"] == [["CR-1", "CR-2"]] and probe["lone"]["edges"] == 0
    assert probe["empty"]["cards"] == {} and probe["empty"]["edges"] == []


def test_the_light_and_the_markup(probe: dict[str, Any]) -> None:
    assert probe["light638"]["cards"] == [638, 642, 649, 653]
    assert probe["light638"]["edges"] == ["638>649", "638>653", "642>638"]
    mark = probe["markup"]
    assert mark["cards"] == CRS and mark["paths"] == mark["heads"] == mark["rings"] == WAITS
    assert mark["open"] == CRS and probe["closedMarkup"]["open"] == 0  # a closed card opens nothing


def test_the_tab_the_zoom_and_the_words() -> None:
    assert "TABS = ['kanban', 'graph', 'dag', 'timeline', 'gantt', 'cards']" in read(
        "js/core/router.js"
    )
    assert re.search(r"ZOOM_TABS = \[[^\]]*'dag'", read("js/core/router-keys.js"))
    assert "'batch.tab_dag': 'DAG'" in read("js/i18n/en-batch.js")
    assert "'batch.tab_dag': 'DAG'" in read("js/i18n/fr-batch.js")
    assert "light(" in read("js/views/batch-dag.js")
    batch = read("js/views/batch.js")
    assert "WIDE_TABS = ['graph', 'dag']" in batch and "dag: () => dagView(" in batch
    assert "card-dag.css" in read("index.html") and "batch-dag.css" in read("index.html")
    design = read("DESIGN.md")
    assert "## The Batch DAG" in design and "`card-dag`" in design
    assert "batch-dag" not in read("js/views/batches.js")  # the Batches page has no DAG
