"""The board's page steps (`clients/web/DESIGN.md`, "Layout organisation"): the two widths the
sheets and the scripts use equal the ones DESIGN.md names, and the menu threshold is written."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
DESIGN = (WEB / "DESIGN.md").read_text(encoding="utf-8")
MENU_TODAY = 760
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


def test_the_menu_threshold_is_written_and_above_760() -> None:
    match = re.search(r"\*\*(\d+)px\*\* of window\)", DESIGN) or re.search(
        r"better is \*\*(\d+)px\*\*", DESIGN
    )
    assert match and int(match.group(1)) > MENU_TODAY
    assert "moves at **760px" in DESIGN
