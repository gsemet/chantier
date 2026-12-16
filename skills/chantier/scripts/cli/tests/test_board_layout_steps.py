"""The board's page steps (`clients/web/DESIGN.md`, "Layout organisation"): the two widths the
sheets and the scripts use equal the ones DESIGN.md names, and the menu threshold is written."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
DESIGN = (WEB / "DESIGN.md").read_text(encoding="utf-8")
MENU_FLOOR = 760  # the page step: the menu moves above it
PAGE_STEPS = {"STACK": 760, "WIDE": 960}


def _container_widths() -> set[int]:
    found: set[int] = set()
    for sheet in (WEB / "css").rglob("*.css"):
        text = sheet.read_text(encoding="utf-8")
        for query in re.findall(r"@container page \(([^)]*)\)", text):
            found.update(int(n) for n in re.findall(r"(\d+)px", query))
    return found


@pytest.mark.parametrize("name", sorted(PAGE_STEPS))
def test_a_page_step_is_one_number_in_the_script_and_in_design(name: str) -> None:
    script = (WEB / "js" / "core" / "page-width.js").read_text(encoding="utf-8")
    match = re.search(rf"export const {name} = (\d+);", script)
    assert match and int(match.group(1)) == PAGE_STEPS[name]
    assert f"`{name} = {PAGE_STEPS[name]}`" in DESIGN


def test_the_sheets_ask_the_page_container_at_the_two_steps_only() -> None:
    assert _container_widths() == set(PAGE_STEPS.values())
    shell = (WEB / "css" / "shell.css").read_text(encoding="utf-8")
    assert "container: page / inline-size;" in shell


def _menu_threshold() -> int:
    match = re.search(r"it moves at \*\*(\d+)px of window\*\*", DESIGN)
    assert match
    return int(match.group(1))


def _media_of(sheet: str, marker: str) -> int:
    """The width of the `@media (max-width: Npx)` query whose block holds `marker`."""
    text = (WEB / "css" / sheet).read_text(encoding="utf-8")
    at = text.index(marker)
    queries = list(re.finditer(r"@media \(max-width: (\d+)px\)", text[:at]))
    assert queries, (sheet, marker)
    return int(queries[-1].group(1))


# a rule that follows the menu: sheet, a selector or declaration the rule holds
MENU_RULES = [
    ("shell.css", "aside.side {"),
    ("shell.css", ".phonebar {"),
    ("shell.css", "height: var(--bar-height)"),
    ("shell.css", ".crumbs {"),
    ("shell.css", ".app.folded {\n    grid-template-columns: 1fr"),
    ("sidebar.css", "aside.side {"),
    ("crumbs.css", "  .crumbs {\n    display: none"),
    ("plansync.css", ".asph .apop {"),
    ("dialog.css", "bottom: calc(var(--bar-height)"),
    (
        "views/batch-views.css",
        ".batch.fill .vframe {\n      height: calc(100dvh - var(--bar-height))",
    ),
]
# page content, which stays at 760px (the menu only moves)
PAGE_RULES = [
    ("shell.css", ".titlerow h1 {\n    font-size: var(--title-phone)"),
    ("shell.css", ".view {\n    padding: var(--space-3)"),
    ("views/batch.css", ".bmode {\n    position: relative"),
    ("components.css", "  .backdrop {\n    display: none"),
]


def test_the_menu_threshold_is_written_and_above_the_page_step() -> None:
    assert _menu_threshold() > MENU_FLOOR
    assert "moves at **760px" not in DESIGN


@pytest.mark.parametrize(("sheet", "marker"), MENU_RULES)
def test_every_rule_that_follows_the_menu_carries_the_threshold_design_states(
    sheet: str, marker: str
) -> None:
    assert _media_of(sheet, marker) == _menu_threshold()


@pytest.mark.parametrize(("sheet", "marker"), PAGE_RULES)
def test_page_content_stays_at_760px_of_window(sheet: str, marker: str) -> None:
    assert _media_of(sheet, marker) == MENU_FLOOR
