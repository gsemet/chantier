"""The Batch Timeline's shipped files: its tab, its words, its sheet and its colours."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

LINEAR_KNEE = 0.03928
MIN_CONTRAST = 4.5
WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_the_tab_sits_between_the_graph_and_the_gantt() -> None:
    assert "TABS = ['kanban', 'graph', 'timeline', 'gantt', 'cards']" in read("js/core/router.js")
    assert "'graph' : 'kanban'" in read("js/core/store.js")  # the phone still opens on the Graph
    assert "timeline: () => import('./batch-timeline.js')" in read("js/views/batch.js")
    assert "timeline: 'batch.times_none'" in read("js/views/batch.js")


def test_the_sheet_is_linked() -> None:
    page = read("index.html")
    assert 'href="css/views/batch-timeline.css"' in page
    assert 'href="css/views/batch-timeline-blocks.css"' in page


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_every_word_it_uses_is_in_both_languages(lang: str) -> None:
    words = read(f"js/i18n/{lang}-batch.js")
    code = read("js/views/batch-timeline.js") + read("js/views/batch-timeline-lanes.js")
    used = set(re.findall(r"'(batch\.tl_[\w-]+)'", code))
    steps = re.findall(r"batch\.tl_(?:step|short)_([\w-]+)", words)
    assert used and steps
    missing = sorted(k for k in used if f"'{k}'" not in words)
    assert not missing, missing
    assert "'batch.tab_timeline'" in words
    for kind in ("driver", "study", "coder", "inspector", "verifier", "gate", "pr", "ci", "review"):
        assert f"'batch.tl_step_{kind}'" in words and f"'batch.tl_short_{kind}'" in words


def luminance(color: str) -> float:
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= LINEAR_KNEE else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


@pytest.mark.parametrize("n", range(1, 7))
def test_a_lane_ink_reads_on_its_tint(n: int) -> None:
    tokens = read("css/tokens.css")
    ink = re.search(rf"--lane-{n}:\s*(#[0-9a-fA-F]{{6}})", tokens)
    tint = re.search(rf"--lane-{n}-tint:\s*(#[0-9a-fA-F]{{6}})", tokens)
    assert ink and tint
    hi, lo = sorted([luminance(ink[1]), luminance(tint[1])], reverse=True)
    assert (hi + 0.05) / (lo + 0.05) >= MIN_CONTRAST


def test_the_running_point_pulses_and_holds_still_when_motion_is_reduced() -> None:
    sheet = read("css/views/batch-timeline-blocks.css")
    assert "animation: tl-pulse" in sheet and "@keyframes tl-pulse" in sheet
    reduced = re.search(r"@media \(prefers-reduced-motion: reduce\)\s*\{(.*?)\n\}", sheet, re.S)
    assert reduced and "animation: none" in reduced[1] and ".nowdot" in reduced[1]
    assert 'class="nowdot" data-vars=' in read("js/views/batch-timeline-lanes.js")


def test_the_running_block_has_square_corners_where_it_meets_the_now_line() -> None:
    sheet = read("css/views/batch-timeline-blocks.css")
    rule = re.search(r"\.blk\.run \{(.*?)\n\}", sheet, re.S)
    assert rule and re.search(
        r"border-radius:\s*var\(--radius-off-4\) 0 0 var\(--radius-off-4\);", rule[1]
    )
