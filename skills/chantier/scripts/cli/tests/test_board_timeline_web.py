"""The Batch Timeline's shipped files: its tab, its words, its sheet and its colours."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

LINEAR_KNEE = 0.03928
MIN_CONTRAST = 4.5
SHORT_HEX = 4  # "#fff"
WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_the_tab_sits_between_the_graph_and_the_gantt() -> None:
    assert "TABS = ['kanban', 'graph', 'dag', 'timeline', 'gantt', 'cards']" in read(
        "js/core/router.js"
    )
    assert "'graph' : 'kanban'" in read("js/core/store.js")  # the phone still opens on the Graph
    assert "timeline: () => import('./batch-timeline.js')" in read("js/views/batch.js")
    assert "batch.times_none" not in read("js/views/batch.js")  # a closed batch draws its times
    assert "timesState(state)" in read("js/views/batch.js")


def test_the_sheet_is_linked() -> None:
    page = read("index.html")
    assert 'href="css/views/batch-timeline.css"' in page
    assert 'href="css/views/batch-timeline-blocks.css"' in page
    assert 'href="css/views/batch-timeline-slots.css"' in page


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_every_word_it_uses_is_in_both_languages(lang: str) -> None:
    words = read(f"js/i18n/{lang}-batch.js")
    code = (
        read("js/views/batch-timeline.js")
        + read("js/views/batch-timeline-lanes.js")
        + read("js/views/batch-timeline-slots.js")
    )
    used = set(re.findall(r"'(batch\.tl_[\w-]+)'", code))
    steps = re.findall(r"batch\.tl_(?:step|short)_([\w-]+)", words)
    assert used and steps
    missing = sorted(k for k in used if f"'{k}'" not in words)
    assert not missing, missing
    assert "'batch.tab_timeline'" in words
    for key in ("project", "surface"):  # the line's name is built from its kind
        assert f"'batch.tl_slots_{key}'" in words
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


def token(name: str) -> str:
    found = re.search(rf"--{name}:\s*(#[0-9a-fA-F]{{3,6}})", read("css/tokens.css"))
    assert found, name
    color = found[1]
    return "#" + "".join(c * 2 for c in color[1:]) if len(color) == SHORT_HEX else color


def look(name: str) -> tuple[str, str]:
    """The ink and the fill a slot box's look takes, read from the sheet and the tokens."""
    rule = re.search(
        rf"\.slot\.{name} \{{(.*?)\}}", read("css/views/batch-timeline-slots.css"), re.S
    )
    assert rule, name
    ink = re.search(r"\n\s*color:\s*var\(--([\w-]+)\)", rule[1])
    fill = re.search(r"background:\s*var\(--([\w-]+)\)", rule[1])
    assert ink and fill, name
    return token(ink[1]), token(fill[1])


@pytest.mark.parametrize("name", ["idle", "some", "full", "cap"])
def test_a_slot_box_text_reads_on_its_fill(name: str) -> None:
    ink, fill = look(name)
    hi, lo = sorted([luminance(ink), luminance(fill)], reverse=True)
    assert (hi + 0.05) / (lo + 0.05) >= MIN_CONTRAST


def test_the_slot_sheet_uses_tokens_only_and_the_orange_is_the_waiting_states() -> None:
    sheet = read("css/views/batch-timeline-slots.css")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", sheet)
    cap = re.search(r"\.slot\.cap \{(.*?)\}", sheet, re.S)
    assert cap and "var(--warn-ink)" in cap[1] and "var(--state-waits)" in cap[1]
    assert "style=" not in read("js/views/batch-timeline-slots.js")
