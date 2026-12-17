"""The Timeline's band and selection, rendered for real: the shipped view builds a live batch under
Node (`web_timeline_render.mjs`, browser globals stubbed) and its click rule runs on stand-in
targets. The hours, the slot lines and the lead's lane sit in one band whose height is what is
drawn; no key repeats; the gestures of the selection give the expected runs; a redraw (also one
that shifts the lanes' numbers) keeps them and another batch drops them; the tint of a run goes from
its start line to its end line, or to now. A machine with no Node skips."""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="no Node on this machine")

START_CR1, START_STACK = "2026-12-01T10:05:00Z", "2026-12-01T10:20:00Z"
OPEN_CR1 = "2026-12-01T11:10:00Z"
SVGS = ("lanes", "band")


@pytest.fixture(scope="module")
def drawn() -> dict[str, Any]:
    assert NODE is not None
    done = subprocess.run(
        [NODE, str(HERE / "web_timeline_render.mjs"), str(WEB)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    out: dict[str, Any] = json.loads(done.stdout)
    return out


def band_height(markup: str) -> int:
    found = re.search(r'class="tl-scroll"[^>]*data-vars="([^"]+)"', markup)
    assert found
    return int(json.loads(html.unescape(found.group(1)))["--h"].removesuffix("px"))


@pytest.mark.parametrize(("lines", "height"), [("0", 82), ("1", 124), ("2", 166)])
def test_band_holds_the_hours_the_slot_lines_and_the_lead(
    drawn: dict[str, Any], lines: str, height: int
) -> None:
    markup = drawn["band"][lines]
    assert band_height(markup) == height
    opened = markup.index('class="tl-band"')
    order = [
        markup.index(part, opened)
        for part in ('class="axis"', 'class="lane lead l0"', 'class="lane l1" data-lane="0"')
    ]
    assert order == sorted(order)
    assert markup.count('class="slotline') == int(lines)
    if lines != "0":
        assert opened < markup.index('class="slotline') < markup.index('class="lane lead l0"')
    svgs = re.findall(r'<svg class="tl-svg[^"]*" width="\d+" height="(\d+)"', markup)
    assert svgs == [str(height + 3 * 62), str(height)]  # the lanes' drawing, then the band's
    keys = Counter(re.findall(r'data-key="([^"]+)"', markup))
    assert [k for k, n in keys.items() if n > 1] == []


def test_selection_gestures_give_the_expected_runs(drawn: dict[str, Any]) -> None:
    got = {name: ids for name, ids in drawn["picks"]}
    a, a2 = f"CR-1@{START_CR1}", f"CR-1@{OPEN_CR1}"
    s = f"stack@{START_STACK}"
    assert got["click A"] == [a]
    assert got["click B replaces"] == ["CR-2@2026-12-01T10:10:00Z"]
    assert got["click the only one clears"] == []
    assert got["ctrl adds the second run of the lane"] == [a, a2]  # two runs, two selections
    assert got["cmd adds another lane"] == [a, a2, s]
    assert got["ctrl removes one"] == [a2, s]
    assert got["click one of two keeps only it"] == [s]
    for name in ("a head leaves it", "a slot leaves it", "a dot with no run leaves it"):
        assert got[name] == [s]
    assert got["background clears"] == []
    assert got["ctrl click (Ctrl+Enter)"] == ["CR-2@2026-12-01T10:10:00Z"]
    two = ["CR-2@2026-12-01T10:10:00Z", f"CR-1@{START_CR1}"]
    assert got["Ctrl+Enter keydown adds"] == two
    assert got["Cmd+Enter keydown removes"] == two[:1]
    for name in (
        "plain Enter keydown leaves it to the click",
        "Space keydown leaves it to the click",
        "Ctrl+Enter on a dot with no run leaves it",
    ):
        assert got[name] == two[:1]
    # only the two Ctrl or Cmd+Enter on a run call preventDefault, so no second click
    assert drawn["prevented"] == len(two)
    assert got["escape clears"] == []


def test_redraw_keeps_the_selection_and_another_batch_drops_it(drawn: dict[str, Any]) -> None:
    redraw = drawn["redraw"]
    assert redraw["before"] == redraw["after"] == [f"CR-1@{OPEN_CR1}", f"stack@{START_STACK}"]
    assert redraw["other"] == []
    markup = redraw["html"]
    pressed = re.findall(r'class="blk[^"]*"[^>]* data-run="([^"]+)" aria-pressed="true"', markup)
    assert {p.split("|")[1] + "@" + p.split("|")[2] for p in pressed} == set(redraw["after"])
    assert markup.count('class="tl-svg lighting"') == len(SVGS)  # the lanes' drawing and the band's
    lit = re.findall(r'class="curve l\d lit" data-lane="(\d)"', markup)
    assert sorted(set(lit)) == ["1", "3"]  # the shifted lanes' numbers, found by their runs


def test_tint_goes_from_the_start_line_to_the_end_line_or_to_now(drawn: dict[str, Any]) -> None:
    markup = drawn["redraw"]["html"]
    now_x = float(re.search(r'class="now"[^>]* x1="([\d.]+)"', markup).group(1))  # type: ignore[union-attr]
    tints = {}
    for run, vars_ in re.findall(
        r'class="tl-hl l\d" data-run="([^"]+)" data-vars="([^"]+)"', markup
    ):
        v = json.loads(html.unescape(vars_))
        x = float(v["--x"].removesuffix("px"))
        tints[run.split("|")[1]] = (x, x + float(v["--w"].removesuffix("px")))
    assert set(tints) == {"CR-1", "stack"}
    for unit, start, closed in (("stack", START_STACK, True), ("CR-1", OPEN_CR1, False)):
        paths = re.findall(rf'data-run="[^"]*\|{unit}\|{start}" d="([^"]+)"', markup)
        paths = list(dict.fromkeys(paths))  # the band repeats the drawing's top
        first = float(re.match(r"M([\d.]+),", paths[0]).group(1))  # type: ignore[union-attr]
        assert tints[unit][0] == first
        if closed:
            last = float(re.search(r"L([\d.]+),[\d.]+$", paths[1]).group(1))  # type: ignore[union-attr]
            assert tints[unit][1] == last
        else:
            assert len(paths) == 1 and tints[unit][1] == now_x  # no end line: it stops at now
