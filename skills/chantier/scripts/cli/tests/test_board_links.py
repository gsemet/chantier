"""The board's links: every `a` takes `--link`, a button or label that is a link too, and a CR or PR
number the board writes is kept on one line (`clients/web/DESIGN.md`, "Links")."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_board_design import CSS, WEB, rules


def _read(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def test_links_take_the_link_colour_and_numbers_stay_whole() -> None:
    """Every `a` is `--link`, buttons and labels that are links too; a CR number stays whole."""

    def prop(sheet: Path, selector: str, name: str) -> str | None:
        for sel, decls in rules(sheet.read_text(encoding="utf-8")):
            if sel == selector:
                return dict(decls).get(name)
        return None

    assert prop(CSS / "base.css", "a", "color") == "var(--link)"
    assert prop(CSS / "base.css", "a.lbl", "--lbl-ink") == "var(--link)"
    assert prop(CSS / "base.css", "a.btn", "--btn-ink") == "var(--link)"
    assert prop(CSS / "components.css", ".btn", "color") == "var(--btn-ink, var(--ink))"
    assert "var(--lbl-ink, var(--ink2))" in _read("css", "components", "chip.css")
    assert prop(CSS / "views" / "overview.css", ".overview .prlink", "color") == "var(--link)"
    assert prop(CSS / "base.css", ".nw", "white-space") == "nowrap"
    spend = _read("js", "views", "dashboard-spend.js")
    assert "whole(c.cr)" in spend
    assert "export function whole" in _read("js", "core", "dom.js")
    assert "`whole()`" in (WEB / "DESIGN.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "path",
    [
        "js/views/dashboard-spend.js",
        "js/views/costs-tables.js",
        "js/views/costs-history.js",
        "js/views/costs-receipt.js",
        "js/model/events.js",
        "js/views/activity.js",
        "js/views/overview.js",
        "js/views/home-backlog.js",
        "js/views/home-prs.js",
        "js/views/prs-row.js",
        "js/views/batch-figures.js",
        "js/views/batch-pr-card.js",
        "js/views/batch-graph.js",
    ],
)
def test_each_view_that_writes_a_number_passes_it_through_whole(path: str) -> None:
    """The files that write a CR or PR number use `whole()` (spec section 3)."""
    assert "whole(" in _read(*path.split("/"))
