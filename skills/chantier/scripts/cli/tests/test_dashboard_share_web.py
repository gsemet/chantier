"""The Dashboard's orchestration tile, rendered for real: the Spending tab is built by the client's
own modules under Node (`web_dashboard_share_render.mjs`, browser globals stubbed) from the
server's answer over prepared records, in both languages. A machine with no Node skips it."""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from dashboard_world import cr, rec, shares

from chantier.board.dashboard_page import answer

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")
READING = re.compile(r'aria-label="([^"]*)" data-key="chart-([\w-]+?)-\d+"')

FULL = [  # batch 2 holds no share
    rec(1, [cr(1)], cost=10.0, shares=shares(30, floor=True)),
    rec(2, [cr(2)], cost=20.0),
    rec(3, [cr(3)], cost=40.0, shares=shares(33)),
    rec(4, [cr(4)], cost=30.0, shares=shares(28)),
]
FEW = [rec(1, [cr(1)], cost=10.0, shares=shares(30)), rec(2, [cr(2)], cost=20.0)]
WORDS = {
    "en": {
        "title": "Orchestration share of the spend",
        "floor": "at least {n} %",
        "sub": "Foreman + CR Drivers · {n} of {total} batches",
        "batch": "Batch {n}, 2026-11-18: ",
        "none": "no figure",
        "few": "The chart starts with two batches that hold this figure",
    },
    "fr": {
        "title": "Part de l'orchestration dans la dépense",
        "floor": "au moins {n} %",
        "sub": "Foreman + Drivers des CR · {n} batches sur {total}",
        "batch": "Batch {n}, 2026-11-18: ",
        "none": "pas de chiffre",
        "few": "Le graphique commence avec deux batches qui ont ce chiffre",
    },
}


@pytest.fixture(scope="module")
def pages() -> dict[str, str]:
    if NODE is None:
        pytest.skip("node is not installed")
    fixtures = {
        f"{name}-{lang}": {"lang": lang, "answer": answer(records, "all")}
        for name, records in (("full", FULL), ("few", FEW))
        for lang in WORDS
    }
    done = subprocess.run(
        [NODE, str(HERE / "web_dashboard_share_render.mjs"), str(WEB)],
        input=json.dumps(fixtures),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return {name: html.unescape(page) for name, page in json.loads(done.stdout).items()}


def _tile(page: str) -> str:
    """The third tile, up to the ranking."""
    return page.split('<div class="kpi ')[3].split('<section class="dtop">', maxsplit=1)[0]


@pytest.mark.parametrize("lang", WORDS)
def test_the_tile_draws_the_share_of_each_batch_with_at_least_on_a_floor_only(
    pages: dict[str, str], lang: str
) -> None:
    words, tile = WORDS[lang], _tile(pages[f"full-{lang}"])
    floor = words["floor"]
    assert f">{words['title']}</span><b>{floor.format(n=31)}</b>" in tile
    assert words["sub"].format(n=3, total=4) in tile
    readings = [text for text, chart in READING.findall(tile) if chart == "orchestration"]
    wanted = [floor.format(n=30), None, "33 %", "28 %"]
    assert readings == [
        words["batch"].format(n=n) + (words["none"] if value is None else f"orchestration {value}")
        for n, value in enumerate(wanted, 1)
    ]
    plot = tile.split('<svg class="chart-svg"')[1].split("</svg>")[0]
    assert plot.count('class="chart-mark"') == 3  # noqa: PLR2004
    assert re.findall(r'class="chart-line" d="M(\d+) ', plot) == ["250"]  # cut at batch 2
    assert '<div class="chart-y" aria-hidden="true"><span>33 %</span><span>0 %</span>' in tile


@pytest.mark.parametrize("lang", WORDS)
def test_one_batch_with_a_share_gives_the_few_batches_line_and_no_chart(
    pages: dict[str, str], lang: str
) -> None:
    words, tile = WORDS[lang], _tile(pages[f"few-{lang}"])
    assert "<b>30 %</b>" in tile and words["few"] in tile
    assert words["sub"].format(n=1, total=2) in tile and "chart-svg" not in tile


def test_the_other_charts_read_as_before(pages: dict[str, str]) -> None:
    found = READING.findall(pages["full-en"])
    day = "2026-11-18"
    assert [text for text, chart in found if chart == "per-cr"] == [
        f"Batch {n}, {day}: Cost per merged CR ${usd}.00"
        for n, usd in enumerate((10, 20, 40, 30), 1)
    ]
    assert [text for text, chart in found if chart == "spend"] == [
        f"Batch {n}, {day}: not split ${usd}.00" for n, usd in enumerate((10, 20, 40, 30), 1)
    ]
