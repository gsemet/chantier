"""The Batch views' pan, zoom and height, read in the shipped files (`clients/web/DESIGN.md`, "The
Batch views")."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
VIEWS = ("batch-timeline.js", "batch-gantt.js", "batch-kanban.js")
# the sheets that hold the three views' height, boxes and controls
SHEETS = ("batch-views.css", "batch-gantt.css", "batch-timeline.css", "batch-timeline-blocks.css")


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def test_the_wheel_is_heard_before_the_page_with_shift_and_ctrl() -> None:
    code = read("js/ui/pan.js")
    assert "[root, 'wheel', onWheel, { passive: false }]" in code
    assert "event.ctrlKey" in code and "event.shiftKey" in code


def test_a_finger_keeps_the_browser_s_own_scroll() -> None:
    assert "pointerType === 'touch'" in read("js/ui/pan-drag.js")


@pytest.mark.parametrize("view", VIEWS)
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
