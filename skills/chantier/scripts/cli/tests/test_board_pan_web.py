"""The Batch views' pan, zoom and height, read in the shipped files (`clients/web/DESIGN.md`, "The
Batch views")."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
VIEWS = ("batch-timeline.js", "batch-gantt.js", "batch-kanban.js")
# the sheets that hold the three views' height, boxes and controls
SHEETS = (
    "batch-views.css",
    "batch-prpanel.css",
    "batch-gantt.css",
    "batch-timeline.css",
    "batch-timeline-blocks.css",
)


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_the_wheel_is_heard_before_the_page_with_shift_and_ctrl() -> None:
    code = read("js/ui/pan.js")
    assert "[root, 'wheel', onWheel, { passive: false }]" in code
    assert "event.ctrlKey" in code and "event.shiftKey" in code


def test_a_finger_keeps_the_browser_s_own_scroll() -> None:
    assert "pointerType === 'touch'" in read("js/ui/pan-drag.js")


@pytest.mark.parametrize("view", [*VIEWS, "batch-graph-view.js"])
def test_each_wide_view_binds_the_pan_and_marks_its_box(view: str) -> None:
    code = read(f"js/views/{view}")
    assert re.search(r"bindPan\(\s*root", code) and "panControls(" in code
    assert "data-pan-box" in code and 'tabindex="0"' in code and "aria-label=" in code


@pytest.mark.parametrize(
    ("lang", "key"),
    [
        (lang, key)
        for lang in ("en", "fr")
        for key in sorted(
            set(
                re.findall(
                    r"'(batch\.(?:pan_\w+|zoom_\w+|box_label|prs_\w+))'",
                    read("js/ui/pan.js")
                    + read("js/views/batch-prs.js")
                    + "".join(read(f"js/views/{view}") for view in VIEWS),
                )
            )
        )
    ],
)
def test_every_new_word_is_in_both_languages(lang: str, key: str) -> None:
    assert f"'{key}'" in read(f"js/i18n/{lang}-batch.js")


@pytest.mark.parametrize(
    ("lang", "words"), [("en", "Shift + wheel"), ("fr", "Maj + molette")], ids=["en", "fr"]
)
def test_the_two_hints_say_how_to_move(lang: str, words: str) -> None:
    for key in ("batch.tl_hint", "batch.gantt_hint"):
        text = read(f"js/i18n/{lang}-batch.js").split(f"'{key}':", 1)[1][:200]
        assert words in text, key


@pytest.mark.parametrize("sheet", SHEETS)
def test_no_sheet_of_the_views_uses_the_large_viewport(sheet: str) -> None:
    assert "100vh" not in read(f"css/views/{sheet}")


def test_the_main_area_takes_the_window_s_height_whatever_the_sidebar_s() -> None:
    sheet = read("css/shell.css")
    shell = sheet.split("\n.app {", 1)[1].split("}", 1)[0]
    main = sheet.split("\n.main {", 1)[1].split("}", 1)[0]
    assert "overflow-y: auto;" in shell
    assert "position: sticky;" in main and "height: 100dvh;" in main


def test_the_sheet_is_linked_and_the_design_says_so() -> None:
    assert 'href="css/views/batch-views.css"' in read("index.html")
    design = read("DESIGN.md")
    section = design.split("## The Batch views: height, navigation and zoom")[1].split("\n## ")[0]
    assert "Shift and the wheel" in section and "100dvh" in section
    assert "The Batch views" in design.split("**The shell's height.**")[1].split("\n- ")[0]
    assert "The Batch views" in design.split("## The Batch Timeline")[1].split("\n## ")[0]
    assert "The Batch views" in design.split("## The Batch page on a phone")[1].split("\n## ")[0]


COLUMN = "js/ui/cr-column.js"


@pytest.mark.parametrize("lang", ["en", "fr"])
@pytest.mark.parametrize("key", ["batch.col_glyph", "batch.col_collapse", "batch.col_expand"])
def test_the_cr_column_words_are_in_both_languages(lang: str, key: str) -> None:
    assert f"'{key}'" in read(f"js/i18n/{lang}-batch.js")
    assert f"'{key}'" in read(COLUMN)


@pytest.mark.parametrize(
    ("view", "button"),
    [("batch-timeline.js", True), ("batch-gantt.js", True), ("batch-kanban.js", False)],
)
def test_only_the_timeline_and_the_gantt_write_the_column_button(view: str, button: bool) -> None:
    assert ("column: true" in read(f"js/views/{view}")) is button
    if button:
        assert "bindCrColumn(root)" in read(f"js/views/{view}")


def test_the_choice_goes_through_the_store_under_one_key_and_follows_760px() -> None:
    code = read(COLUMN)
    assert "localStorage" not in code and "pref(KEY)" in code and "setPref(KEY" in code
    assert "const KEY = 'crColumn'" in code and "(max-width: 760px)" in code
    assert "(max-width: 760px)" in read("js/core/store.js")
    assert "try {" in code


def test_the_design_file_holds_the_cr_column_rules() -> None:
    design = " ".join(read("DESIGN.md").split())
    for rule in (
        "**The CR column** (Timeline, Gantt; the Kanban has none)",
        "collapsed at 760px or less",
        "first tap on a collapsed CR head shows the tooltip and opens nothing",
        "the lane heads, collapsed",
        'Collapsed.** The "CR column" button',
    ):
        assert rule.lower() in design.lower(), rule


# --- the narrow touch screen: the view takes the whole screen (CR-627) ---

TOUCH = "js/views/batch-touch.js"
VIEWS_CSS = "css/views/batch-views.css"
BAR_MIN = 32  # the thin bar's minimum height in px (DESIGN.md)


def _touch_query() -> str:
    match = re.search(r"export const NARROW_TOUCH = '([^']+)'", read(TOUCH))
    assert match
    return match.group(1)


def _touch_rule() -> str:
    """The body of the views' sheet's `@media` rule on the narrow touch screen."""
    sheet = read(VIEWS_CSS)
    return sheet.split("@media " + _touch_query() + " {", 1)[1]


def test_the_narrow_touch_query_is_one_text_in_the_script_and_the_sheet() -> None:
    query = _touch_query()
    assert query == "(max-width: 1100px) and (pointer: coarse)"
    assert f"@media {query} {{" in read(VIEWS_CSS)
    for code in ("js/ui/pan-pinch.js", "js/views/batch.js", TOUCH):
        assert "narrowTouch" in read(code), code
    assert "NARROW_TOUCH" not in read("js/ui/pan-pinch.js")  # one text: the constant's module


def test_the_frame_is_sized_from_the_visible_viewport_on_the_narrow_touch_screen() -> None:
    rule = _touch_rule()
    assert re.search(r"\.batch\.fill \.vframe \{[^}]*height: 100dvh;", rule)
    assert "calc(100dvh - var(--bar-height))" in rule and "@media (max-width: 1000px)" in rule
    assert "scroll-snap-type: y proximity" in rule and "scroll-snap-align: start" in rule
    assert re.search(r"\.head \{[^}]*position: static;", rule)
    assert "prefers-reduced-motion: reduce" in rule
    assert all("100vh" not in read(f"css/views/{sheet}") for sheet in SHEETS)


def test_the_box_contains_its_overscroll_and_takes_the_pinch() -> None:
    rule = _touch_rule()
    assert re.search(
        r"\.batch\.fill \[data-pan-box\] \{[^}]*overscroll-behavior: contain;"
        r"[^}]*touch-action: pan-x pan-y;",
        rule,
    )
    assert "touch-action: auto" not in rule


def test_a_pinch_goes_into_the_zoom_of_the_views_that_have_one() -> None:
    pinch = read("js/ui/pan-pinch.js")
    assert "zoom.by(" in pinch and "touches.length" in pinch and "touchmove" in pinch
    pan = read("js/ui/pan.js")
    assert "if (zoom) offs.push(bindPinch(root, boxOf, zoom))" in pan
    for view, zooms in (
        ("batch-timeline.js", True),
        ("batch-gantt.js", True),
        ("batch-kanban.js", True),
    ):
        assert bool(re.search(r"bindPan\(\s*root,\s*\w+", read(f"js/views/{view}"))) is zooms, view


@pytest.mark.parametrize("view", VIEWS)
def test_each_view_draws_the_thin_bar_and_the_sheet_sizes_it(view: str) -> None:
    assert "${leaveBar()}" in read(f"js/views/{view}")
    bar = read(TOUCH).split("export const leaveBar", 1)[1].split("\n\n", 1)[0]
    assert '<button type="button" class="leave"' in bar and 'aria-label="${t(' in bar
    assert "narrowTouch().matches" in bar
    height = re.search(r"\.batch \.leave \{[^}]*min-height: (\d+)px", _touch_rule())
    assert height and int(height.group(1)) >= BAR_MIN


def test_the_bar_is_the_page_s_way_up_and_the_view_leave_word_is_in_both_languages() -> None:
    assert "'[data-leave]'" in read("js/ui/pan.js") and "leaveTop" in read("js/ui/pan.js")
    for lang in ("en", "fr"):
        assert "'batch.view_leave'" in read(f"js/i18n/{lang}-batch.js")
    assert "'batch.view_leave'" in read(TOUCH)


def test_the_design_file_names_the_thin_bar_the_pinch_and_the_query() -> None:
    design = " ".join(read("DESIGN.md").split())
    for rule in (
        "(max-width: 1100px) and (pointer: coarse)",
        "least **32px** tall",
        "two fingers, a pinch, zoom the Timeline and the Gantt",
        "the Kanban's board takes the same one finger and the same pinch",
        "overscroll-behavior: contain",
    ):
        assert rule in design, rule


def test_the_drag_moves_one_box_on_both_axes_and_no_two_box_mode_is_left() -> None:
    drag = read("js/ui/pan-drag.js")
    assert "boxOf(" in drag and "scrollTop" in drag and "scrollLeft" in drag
    assert "pointerType === 'touch'" in drag
    for old in ("boxesOf(", "pair"):
        assert old not in drag, old
    assert "{ drag = true }" not in read("js/ui/pan.js")


def test_the_graph_tab_takes_the_fill_only_when_wide_and_not_a_narrow_touch_screen() -> None:
    batch = read("js/views/batch.js")
    assert (
        "const wideGraph = (tab) => WIDE_TABS.includes(tab) && !narrow() && !narrowTouch().matches;"
        in batch
    )
    assert "FILL_TABS.includes(state.batchTab) || wideGraph(state.batchTab)" in batch


def test_the_graph_view_has_its_new_words_in_both_languages_and_no_old_hover_hint() -> None:
    for lang in ("en", "fr"):
        batch_words, words = read(f"js/i18n/{lang}-batch.js"), read(f"js/i18n/{lang}.js")
        for key in ("graph_box", "graph_narrow", "graph_wide", "graph_narrower", "graph_wider"):
            assert f"'batch.{key}':" in batch_words, (lang, key)
        for key in ("none_finished", "none_progress", "none_coming"):
            assert f"'batch.{key}':" in words, (lang, key)
        assert "'batch.graph_hover'" not in words and "batch.graph_hover" not in batch_words
