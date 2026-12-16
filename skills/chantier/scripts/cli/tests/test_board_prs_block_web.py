"""CR-641: the PRs-to-review block is one capped item, and the Kanban zoom and small cards, read in
the shipped files (`clients/web/DESIGN.md`, "The Batch views")."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"


def read(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def rule(css: str, selector: str) -> str:
    """The body of the first top-level rule that starts with `selector`."""
    found = re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", css)
    assert found, selector
    return found.group(1)


def test_one_item_holds_the_header_the_reviews_and_the_drafts() -> None:
    js = read("js/views/batch-prs.js")
    assert js.count('class="prcol"') == 1 and 'data-key="prcol"' in js
    css = read("css/views/batch-prs.css")
    body = rule(css, ".batch .prcol")
    assert "border:" in body and "border-radius" in body and "overflow-y: auto" in body
    panel = read("css/views/batch-prpanel.css")
    # the panel is the frame; the item inside it has none of its own
    assert re.search(r"\.prbody \.prcol \{[^}]*border: 0;", panel)
    assert re.search(r"\.prtoggle \{[^}]*border: 0;", panel)


@pytest.mark.parametrize(
    ("sheet", "selector"),
    [
        ("css/views/batch-prs.css", ".batch .prcol"),
        ("css/views/batch-prpanel.css", ".batch .prpanel.open"),
        ("css/views/home.css", ".home .prlist"),
    ],
)
def test_the_cap_is_forty_percent_of_the_window_outside_any_width_condition(
    sheet: str, selector: str
) -> None:
    assert "max-height: 40dvh" in rule(read(sheet), selector)


@pytest.mark.parametrize("view", ["js/views/home-prs.js", "js/views/overview.js"])
def test_home_and_the_overview_scroll_their_open_prs_list(view: str) -> None:
    assert 'class="list prlist"' in read(view)


def test_the_kanban_zoom_and_the_small_cards_are_kept_through_the_store() -> None:
    for name, key in (("zoom", "kanbanZoom"), ("compact", "kanbanCompact")):
        js = read(f"js/views/batch-kanban-{name}.js")
        assert f"'{key}'" in js and "pref(" in js and "setPref(" in js
        assert "localStorage" not in js
    zoom = read("js/views/batch-kanban-zoom.js")
    assert "MIN_ZOOM = 0.5" in zoom and "MAX_ZOOM = 1.5" in zoom
    assert "var(--kz" in read("css/components/column.css")


@pytest.mark.parametrize("lang", ["en", "fr"])
@pytest.mark.parametrize("key", ["batch.tiny_glyph", "batch.tiny_on", "batch.tiny_off"])
def test_the_small_cards_words_are_in_both_languages(lang: str, key: str) -> None:
    assert f"'{key}'" in read(f"js/i18n/{lang}-batch.js")


def test_the_toggle_says_what_a_press_does_and_the_card_variant_is_not_the_graph_s() -> None:
    button = read("js/views/batch-kanban-compact.js")
    assert "aria-pressed" in button and "aria-label" in button and "title=" in button
    cards = read("js/views/kanban-cards.js")
    assert "variants: ['tiny'" in cards and "'compact'" not in cards
    assert ".card-tiny" in read("css/components/card-tiny.css")
