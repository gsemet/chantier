"""The Chantier Web's collapsible sidebar as shipped (`clients/web/DESIGN.md`, "The collapsed
sidebar"): the control is a real button with its words in both languages, and the choice goes
through the store under one key that names no project. Static reads of the web client's files."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
FOLD = "js/ui/sidebar-fold.js"


def _read(path: str) -> str:
    return (WEB / path).read_text(encoding="utf-8")


def test_the_control_is_a_real_button_at_the_sidebars_top() -> None:
    index = _read("index.html")
    side = index[index.index('<aside class="side">') : index.index("</aside>")]
    assert re.search(r'<button[^>]*id="side-fold"[^>]*type="button"[^>]*data-fold', side)
    assert side.index('id="project-side"') < side.index('id="side-fold"') < side.index("side-nav")
    main = _read("js/main.js")
    assert "fold.title = foldLabel(folded)" in main and "aria-label" in main
    assert "data-fold" in main and "toggleSidebar" in main


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_the_new_words_exist_in_both_languages(lang: str) -> None:
    words = _read(f"js/i18n/{lang}.js")
    for key in ("side.collapse", "side.expand", "nav.with_count"):
        assert f"'{key}':" in words, (lang, key)


def test_the_choice_goes_through_the_store_under_one_key_that_names_no_project() -> None:
    code = _read(FOLD)
    assert "localStorage" not in code
    assert "from '../core/store.js'" in code and "pref(KEY)" in code and "setPref(KEY" in code
    key = re.search(r"const KEY = '([a-z]+)';", code)
    assert key and "project" not in key.group(1).lower()
    assert "try {" in code  # a storage that throws leaves the choice to the page's life
    early = _read("js/fold-early.js")
    assert "applyFold();" in early and "localStorage" not in early
    index = _read("index.html")
    assert index.index("js/fold-early.js") < index.index("js/main.js")


@pytest.mark.parametrize("path", ["css/sidebar.css"])
def test_the_sidebars_fold_rules_are_scoped_to_its_head(path: str) -> None:
    """A bare `.fold` rule would also size the PR columns' fold chevrons (27x17) as 36x36."""
    css = _read(path)
    selectors = re.findall(r"^([^{}/\n][^{}]*)\{", css, flags=re.M)
    for selector in selectors:
        for part in (p.strip() for p in selector.split(",")):
            if re.search(r"\.fold\b(?!ed)", part):
                assert part.startswith((".sidehead ", ".app.folded .sidehead ")), part
