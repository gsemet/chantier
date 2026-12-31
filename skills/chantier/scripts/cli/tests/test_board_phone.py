"""CR-545: the Chantier Web on a phone, read in the files as they ship (DESIGN.md: "Rules", Home's
attention tiles, Triage's last column, History)."""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest
from test_board_design import WEB, rules

HOME_TILES = ("reviewTile", "waitingTile", "grillTile", "nextTile")
LAYERS_ABOVE_THE_BAR = {"dialog.css"}  # the toast (the selection bar sticks in the page)


def _web(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def _decls(sheet: str, selector: str) -> dict[str, str]:
    """The declarations of a selector's first rule in a sheet (the one outside a media query)."""
    found = (d for s, d in rules(_web("css", *sheet.split("/"))) if s == selector)
    return dict(next(found, []))


def _phone_redraw_keeps_every_scroll() -> bool:
    """paint.js keeps the scrollers that hold the root and every scrolled element, named or not."""
    text = _web("js", "core", "paint.js")
    return all(w in text for w in ("parentElement", "$$('*', root)", "scrollLeft", "dataset.key"))


def _phone_shell_follows_the_visible_viewport() -> bool:
    sheet = _web("css", "shell.css")
    return "100vh" not in sheet and _decls("shell.css", ".app").get("height") == "100dvh"


def _phone_bar_takes_its_room() -> bool:
    sheet = rules(_web("css", "shell.css"))
    bar = [d for s, d in sheet if s == ".bnav" and ("display", "flex") in d]
    main = [d for s, d in sheet if s == ".main"]
    return (
        bool(bar)
        and ("position", "fixed") not in bar[0]
        and not any(p == "padding-bottom" for d in main for p, _ in d)
    )


def _phone_bar_height_has_one_source() -> bool:
    """The bar is sized by `--bar-height`, and each layer above it is offset by that token."""
    bar = [
        d for s, d in rules(_web("css", "shell.css")) if s == ".bnav" and ("display", "flex") in d
    ]
    offsets = [
        (p.name, v)
        for p in sorted((WEB / "css").rglob("*.css"))
        if p.name != "tokens.css"
        for _, d in rules(p.read_text(encoding="utf-8"))
        for _, v in d
        if "--bar-height" in v
    ]
    return (
        bool(bar)
        and ("height", "var(--bar-height)") in bar[0]
        and {name for name, _ in offsets} >= LAYERS_ABOVE_THE_BAR
        and all(
            v in ("var(--bar-height)", "calc(100dvh - var(--bar-height))")  # a view's frame
            or v.startswith("calc(var(--bar-height) +")
            for _, v in offsets
        )
    )


def _phone_kpi_compaction_is_home_only() -> bool:
    """Home's four tiles are tight on a phone; the figure card component is not changed there."""
    phone = [s for s, _ in rules(_web("css", "components.css")) if s.startswith(".kpi")]
    home = [s for s, _ in rules(_web("css", "views", "home.css")) if ".kpi" in s]
    return (
        len(phone) == len(set(phone))
        and bool(home)
        and all(s.startswith(".home .tiles .kpi") for s in home)
    )


def _phone_home_has_four_tiles() -> bool:
    text = _web("js", "views", "home.js")
    found = re.search(r"TILES = \[([^\]]*)\]", text)
    tiles = tuple(n.strip() for n in found[1].split(",") if n.strip()) if found else ()
    words = [p.read_text(encoding="utf-8") for p in sorted((WEB / "js" / "i18n").glob("*.js"))]
    return (
        "writtenTile" not in text
        and "countOf" not in text
        and tiles == HOME_TILES
        and not any("'home.written" in w for w in words)
    )


def _phone_triage_is_bounded_and_its_heads_stick() -> bool:
    head = _decls("components/column.css", ".column-head")
    triage = _decls("views/triage.css", ".triage")
    return (
        head.get("position") == "sticky"
        and triage.get("height") != "100%"
        and ".view:has(> .triage)" in _web("css", "shell.css")
    )


def _phone_paged_graph_keeps_its_top() -> bool:
    """On a paged Graph or DAG what is under the column head scrolls, or, in a low window, the
    button line and the head stick under the page's bar, at its real height; no rule hides the
    zoom buttons."""
    sheet = "views/batch-stay.css"
    # the flex chain from the view to `.gunder`: without one link, the page scrolls the block away
    tall = ".main:not([data-low])"
    chain = [
        _decls(sheet, f"{tall} > .view:has(> .batch.stay)"),
        _decls(
            sheet, f'{tall} .batch.stay, {tall} .batch.stay :is(.gcol, [role="tabpanel"], .gview)'
        ),
        _decls(sheet, f"{tall} .batch.stay > .bwrap"),
        _decls(sheet, f"{tall} .batch.stay .gunder"),
    ]
    under = chain[-1]
    stuck = _decls(sheet, ".app:not([data-fullpage]) .main[data-low] .batch.stay .gstuck")
    hidden = [
        selector
        for p in (WEB / "css").rglob("*.css")
        for selector, decls in rules(p.read_text(encoding="utf-8"))
        if "data-zoom" in selector and ("display", "none") in decls
    ]
    return (
        all(d.get("flex") == "1 1 0" for d in chain)
        and all(d.get("flex-direction") == "column" for d in chain[:2])
        and under.get("overflow") == "hidden auto"
        and under.get("min-height") == "0"
        and stuck.get("position") == "sticky"
        and stuck.get("top", "").startswith("var(--head-height")
        and "'--head-height'" in _web("js", "ui", "header.js")
        and "bindHeight($('.main'), $('#head'));" in _web("js", "main.js")
        and not hidden
    )


def _phone_history_switch_groups_and_memory() -> bool:
    page = _web("js", "views", "history.js")
    view = WEB / "js" / "views" / "history-view.js"
    text = view.read_text(encoding="utf-8") if view.exists() else ""
    groups = re.search(r"GROUPS = \[([^\]]*)\]", text)
    order = re.findall(r"'(\w+)'", groups[1]) if groups else []
    words = [_web("js", "i18n", f"{lang}-history.js") for lang in ("en", "fr")]
    keys = ("'history.view':", "'history.view_chronological':", "'history.view_state':")
    return (
        all(w in page for w in ("viewSwitch(state)", "stateBlocks(", "bindView(root)"))
        and order == ["merged", "done", "opened", "dropped", "releases"]
        and 'aria-pressed="${value === current}" data-hv' in text
        and "pref('historyView')" in text
        and "setPref('historyView'" in text
        and "update({ historyView })" in text
        and all(k in w for k in keys for w in words)
    )


def _phone_main_move_resets_both_scrollers() -> bool:
    """A move to another view or project goes to the top of `.main` and `.app`."""
    code = _web("js", "main.js")
    return "$('.main').scrollTop = 0;" in code and "$('.app').scrollTop = 0;" in code


def _phone_has_a_language_button() -> bool:
    """The top bar ends with a `data-lang` button painted like the sidebar's; the bar is shown on a
    phone only and the sidebar's button goes with the sidebar."""
    bar = _web("index.html").split('class="phonebar"')[1].split("</header>")[0]
    button = re.search(r'<button[^>]*id="lang-phone"[^>]*>', bar)
    return (
        button is not None
        and "data-lang" in button.group(0)
        and bar.rindex("lang-phone") > bar.rindex("plansync-phone")
        and "paint($('#lang-phone'), languageButton());" in _web("js", "main.js")
        and bool(
            re.search(r"\.phonebar,\s*\.bnav\s*\{\s*display:\s*none", _web("css", "shell.css"))
        )
        and _decls("sidebar.css", ".langph").get("margin-left") == "auto"
    )


@pytest.mark.parametrize(
    "check",
    [
        _phone_redraw_keeps_every_scroll,
        _phone_main_move_resets_both_scrollers,
        _phone_shell_follows_the_visible_viewport,
        _phone_bar_takes_its_room,
        _phone_bar_height_has_one_source,
        _phone_kpi_compaction_is_home_only,
        _phone_home_has_four_tiles,
        _phone_triage_is_bounded_and_its_heads_stick,
        _phone_paged_graph_keeps_its_top,
        _phone_history_switch_groups_and_memory,
        _phone_has_a_language_button,
    ],
)
def test_the_board_on_a_phone_as_shipped(check: Callable[[], bool]) -> None:
    assert check()
