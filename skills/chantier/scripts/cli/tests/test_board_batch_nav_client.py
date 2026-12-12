"""The batch navigator's "Go to latest" action, read as it ships: its words in both languages
and the rule that shows it only while an older batch is shown."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"


def _read(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def _word(lang: str) -> str:
    match = re.search(r"'batchnav\.latest':\s*'([^']*)'", _read("js", "i18n", f"{lang}-board.js"))
    assert match
    return match.group(1)


@pytest.mark.parametrize(("lang", "word"), [("en", "Go to latest"), ("fr", "Aller au dernier")])
def test_the_action_is_worded_as_an_action_in_both_languages(lang: str, word: str) -> None:
    assert _word(lang) == word
    assert _word(lang) not in ("Latest", "Dernier")


def test_the_action_shows_only_on_an_older_batch_and_opens_the_latest() -> None:
    text = _read("js", "ui", "batch-nav.js")
    match = re.search(r"const goLatest =\s*at === latest\s*\?\s*''\s*:\s*html`(.*?)`;", text, re.S)
    assert match, "the action is rendered only when the page is not on the latest batch"
    assert 'data-batch-go=""' in match.group(1) and "t('batchnav.latest')" in match.group(1)
    assert "${goLatest}" in text
    assert '"Latest"' not in text and '"Latest"' not in _read("css", "batch-nav.css")
