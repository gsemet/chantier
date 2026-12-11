"""CR-619: the two Homes' layout and the all-projects open PR line, read in the web client's files
as they ship (DESIGN.md: "All projects' Home blocks", "A project's Home blocks")."""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest
from test_board_design import CSS, WEB, rules

SEVEN, FIVE = "span 7", "span 5"
NOTES = {  # sheet -> the key and the words that say a line of Open PRs opens the PR
    "en": ("overview.note", "or a line of Open PRs, opens the PR to review."),
    "fr": ("overview.note", "ou une ligne des PR ouvertes, ouvre la PR à revoir."),
    "en-mr": ("mr.overview.note", "or a line of Open MRs, opens the MR to review."),
    "fr-mr": ("mr.overview.note", "ou une ligne des MR ouvertes, ouvre la MR à revoir."),
}


def _web(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def _in_order(text: str, *parts: str) -> bool:
    places = [text.find(p) for p in parts]
    return -1 not in places and places == sorted(places)


def _decls(sheet: str, selector: str) -> list[tuple[str, str]]:
    """Every declaration of the rules of a sheet whose selector list names `selector`."""
    found = rules(_web("css", "views", sheet))
    return [d for s, ds in found if selector in (p.strip() for p in s.split(",")) for d in ds]


def _open_pr_line_is_a_link() -> bool:
    text = _web("js", "views", "overview.js")
    row = re.search(r"function prRow\(p, c\) \{.*?\n\}", text, re.S)
    link = re.search(r"<a class=\"x\"[^>]*>", row[0]) if row else None
    if link is None:
        return False
    attrs = ('href="${url}"', 'target="_blank"', 'rel="noopener"')
    return all(a in link[0] for a in attrs) and "data-project" not in link[0]


def _overview_blocks_in_order() -> bool:
    text = _web("js", "views", "overview.js")
    render = text[text.index("export function render") :]
    return _in_order(render, "${surfaceBlock(", "<table>", "${activityBlock(", "${prsBlock(")


def _home_blocks_in_order() -> bool:
    names = ("project", "prs", "batch", "history", "activity", "backlog")
    return _in_order(_web("js", "views", "home.js"), *(f"${{{n}Block(state)}}" for n in names))


def _home_columns() -> bool:
    return (
        '<section class="block side">' in _web("js", "views", "home-history.js")
        and ("grid-column", SEVEN) in _decls("home.css", ".home .wide")
        and ("grid-column", FIVE) in _decls("home.css", ".home .side")
        and bool(_decls("home-project.css", ".home .pjt"))
        and "grid-column" not in dict(_decls("home-project.css", ".home .pjt"))
    )


def _overview_notes() -> bool:
    found = {
        lang: re.search(rf"'{re.escape(key)}':\s*'([^\n]*)',", _web("js", "i18n", f"{lang}.js"))
        for lang, (key, _) in NOTES.items()
    }
    return all(m and m[1].endswith(NOTES[lang][1]) for lang, m in found.items())


def _no_rule_hides_a_side_block() -> bool:
    """No `display: none` rule, at any width, has a subject that a Home's `section.block.side` fits:
    the sidebar's phone rules once hid every narrow column of both Homes."""
    return not any(
        re.fullmatch(r"(section)?(\.block|\.side)+", re.split(r"[\s>+~]+", one.strip())[-1])
        for sheet in CSS.rglob("*.css")
        for selector, decls in rules(sheet.read_text(encoding="utf-8"))
        if any(p == "display" and v.startswith("none") for p, v in decls)
        for one in selector.split(",")
    )


@pytest.mark.parametrize(
    "check",
    [
        _open_pr_line_is_a_link,
        _overview_blocks_in_order,
        _home_blocks_in_order,
        _home_columns,
        _overview_notes,
        _no_rule_hides_a_side_block,
    ],
)
def test_the_homes_layout(check: Callable[[], bool]) -> None:
    assert check()
