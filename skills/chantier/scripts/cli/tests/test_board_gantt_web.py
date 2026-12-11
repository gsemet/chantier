"""The Batch Gantt (`clients/web/DESIGN.md`, "The Batch Gantt"), read from the shipped files:
two-line rows that are no card, bars in the colour of the CR's lane on the Timeline, a tooltip of
the board in place of the SVG titles, and its words in both languages."""

from __future__ import annotations

import re

import pytest
from test_board_design import DESIGN, WEB, rules


def _read(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


GANTT = _read("js", "views", "batch-gantt.js")
SHEET = _read("css", "views", "batch-gantt.css")


def _between(first: str, last: str) -> str:
    return GANTT[GANTT.index(first) : GANTT.index(last)]


def test_a_row_is_two_lines_and_no_card() -> None:
    assert "card(" not in GANTT and "priority: c.stage" not in GANTT
    row = _between("function row(", "export function render(")
    for part in ('class="tag cr"', "badge(c)", "pr(c)", 'title="${name}"', 'data-id="${c.cr}"'):
        assert part in row, part
    assert "opener(crKey(c), 'gantt-')" in row
    link = _between("function pr(", "function row(")
    assert "safeUrl(c.pr)" in link
    for markup in ('href="${url}"', '<span class="gt-pr">'):  # linked, or the number alone
        assert markup in link, markup
    assert "prNumber(c.pr)" in link
    assert 'role="tooltip"' in GANTT and "a.gt-pr" in GANTT


def test_in_a_narrow_row_the_state_gives_way_never_the_cr_s_id_or_the_pr_number() -> None:
    row = {sel: dict(decls) for sel, decls in rules(SHEET)}
    chip = row[".batch .gt-head .tag"]
    assert chip == {"flex": "none"}, chip  # no shrink, no clipping
    assert row[".batch .gt-pr"]["flex"] == "none"
    badge, word = row[".batch .gt-head .sb"], row[".batch .gt-head .sbw"]
    assert badge["min-width"] == "0" and "flex" not in badge
    assert word == {"overflow": "hidden", "text-overflow": "ellipsis", "white-space": "nowrap"}
    markup = _read("js", "views", "batch-graph.js").split("export const badge", 1)[1][:200]
    assert 'title="${t(`state.' in markup and 'class="sbw"' in markup  # the full word stays


def test_a_bar_takes_its_lane_s_colour_and_has_no_svg_title() -> None:
    parts = _between("function segment(", "function arrow(")
    assert "<title>" not in parts and "STATE_ORDER" not in GANTT
    assert 'class="seg ${colour}' in parts
    assert "laneClass(i)" in _between("function colourOf(", "const defs")
    assert "laneClass(i)" in _read("js", "views", "batch-timeline-lanes.js")
    assert "`l${(index % COLORS) + 1}`" in _read("js", "model", "timeline.js")
    for n in range(1, 7):
        assert f".batch .gt-svg .l{n} " in SHEET


def test_only_the_end_mark_and_the_cross_say_a_state() -> None:
    stated = [sel for sel, decls in rules(SHEET) if any("--state-" in v for _, v in decls)]
    assert stated
    for selector in ",".join(stated).split(","):
        assert re.search(r"\.(mark\.\w+|cross)$", selector.strip()), selector


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_every_word_of_the_gantt_is_in_both_languages(lang: str) -> None:
    keys = set(re.findall(r"'(batch\.gantt_\w+)'", GANTT))
    assert {"batch.gantt_hint", "batch.gantt_lasted", "batch.gantt_ended"} <= keys
    assert "batch.hover" not in GANTT
    words = _read("js", "i18n", f"{lang}-batch.js")
    for key in keys:
        assert f"'{key}':" in words, key


@pytest.mark.parametrize(
    "rule",
    [
        "two-line row",
        "no batch folder chip",
        "Never a state colour on a",
        "keep their state colours",
        "on hover, and on a tap",
        "no keyboard",
    ],
)
def test_the_design_file_holds_the_gantt_s_rules(rule: str) -> None:
    design = DESIGN.read_text(encoding="utf-8")
    section = design.split("## The Batch Gantt", 1)[1].split("\n## ", 1)[0]
    assert rule in " ".join(section.split())
