"""The Chantier Web's menu and panel as shipped: no Kanban page, Notifications, Help last, the Grill
button off, the panel's backdrop, the History's filter words in both languages, the public key's
reading of the board's feed, and Home opening on the project's and the plan's paths. Static reads
of the web client's files."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from chantier.board import overview

BOTH = 2  # the feed key is built in the view's two places
WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
DOCS = Path(__file__).resolve().parents[5] / "docs"


def _read(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def test_the_kanban_page_is_gone_but_the_batch_kanban_stays() -> None:
    registry = _read("js", "views", "registry.js")
    assert "kanban" not in re.findall(r"id: '(\w+)'", registry)
    for gone in (("js", "views", "kanban.js"), ("css", "views", "kanban.css")):
        assert not WEB.joinpath(*gone).exists()
    for present in ("batch-kanban.js", "kanban-cards.js"):
        assert WEB.joinpath("js", "views", present).exists()
    assert "kanban.css" not in _read("index.html")
    for path in WEB.rglob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert "go: 'kanban'" not in text and 'data-go="kanban"' not in text, path.name
    assert not (DOCS / "chantier-web" / "kanban-pc.png").exists()
    assert "kanban-pc" not in (DOCS / "chantier-web.md").read_text(encoding="utf-8")


def test_the_menu_order_ends_with_help_and_history_is_on_all_projects() -> None:
    registry = _read("js", "views", "registry.js")
    ids = re.findall(r"^\s*(?:\{ )?id: '(\w+)'", registry, re.M)
    assert ids[0] == "home" and ids[-1] == "help" and ids.index("config") == len(ids) - 2
    assert "overview: history" in registry


@pytest.mark.parametrize(("lang", "word"), [("en", "Notifications"), ("fr", "Notifications")])
def test_the_inbox_is_shown_as_notifications(lang: str, word: str) -> None:
    text = _read("js", "i18n", f"{lang}.js")
    assert f"'nav.inbox': '{word}'" in text


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_the_history_filters_have_their_words_and_no_kanban_word_is_left(lang: str) -> None:
    words = _read("js", "i18n", f"{lang}-history.js")
    for key in ("history.filter_kinds", "history.filter_projects", "history.project_open"):
        assert f"'{key}'" in words
    root = _read("js", "i18n", f"{lang}.js")
    assert "'overview.no_events'" in root and "'overview.history_link'" in root
    assert "'nav.kanban'" not in root and "'new.kanban'" not in root


def test_the_grill_button_is_hidden_by_a_constant() -> None:
    text = _read("js", "panel", "griller.js")
    assert re.search(r"export const GRILL_BUTTON = false;", text)
    assert re.search(r"!GRILL_BUTTON \|\| !grillable\(", text)


def test_a_click_on_the_backdrop_leaves_through_confirm_leave() -> None:
    main = _read("js", "main.js")
    click = re.search(r"\$\('#backdrop'\)\.addEventListener\('click'.*?\}\);", main, re.S)
    assert click
    assert click.group().index("confirmLeave()") < click.group().index("closePanel()")
    assert 'id="backdrop"' in _read("index.html")
    assert "--backdrop:" in _read("css", "tokens.css")


def test_the_board_feed_holds_only_what_the_public_key_may_read() -> None:
    assert overview.FEED_ROWS == 20  # noqa: PLR2004
    source = Path(overview.__file__).read_text(encoding="utf-8")
    assert "cost" not in json.dumps(re.findall(r'"(\w+)"', source.split("def board_data")[0]))


def test_the_history_feed_key_holds_the_project() -> None:
    feed = (WEB / "js" / "views" / "history-feed.js").read_text(encoding="utf-8")
    assert "export const askedKey = (project, period, date) =>" in feed
    assert "askedKey(project, period, date)" in feed
    view = (WEB / "js" / "views" / "history.js").read_text(encoding="utf-8")
    assert (
        view.count("askedKey(snapshot().project,") + view.count("askedKey(state.project,") == BOTH
    )


WORD_KEY = re.compile(r"^\s*'([\w.]+)':", re.M)


def _home_project_first() -> bool:
    text = _read("js", "views", "home.js")
    return -1 < text.find("${projectBlock(state)}") < text.find("${batchBlock(state)}")


def _home_project_words() -> bool:
    text = _read("js", "views", "home-project.js")
    return "'project.p_plan'" in text and "project.p_folder" not in text


def _home_project_keys() -> bool:
    keys = [set(WORD_KEY.findall(_read("js", "i18n", f"{lang}.js"))) for lang in ("en", "fr")]
    return keys[0] == keys[1] and "project.p_plan" in keys[0] and "project.p_folder" not in keys[0]


@pytest.mark.parametrize("check", [_home_project_first, _home_project_words, _home_project_keys])
def test_home_opens_on_the_project_and_plan_paths(check: Callable[[], bool]) -> None:
    assert check()


def test_batches_is_an_all_projects_entry_between_notifications_and_history() -> None:
    registry = _read("js", "views", "registry.js")
    entry = re.search(r"\{ id: 'batches'[^}]*\}", registry)
    assert entry and "overview: batches" in entry.group() and "module" not in entry.group()
    ids = re.findall(r"^\s*(?:\{ )?id: '(\w+)'", registry, re.M)
    assert ids.index("inbox") < ids.index("batches") < ids.index("history")
    router = _read("js", "core", "router.js")
    assert "projectViews" in router
    assert "view.module" in _read("js", "ui", "sidebar.js")
    for lang, word in (("en", "Batches"), ("fr", "Batchs")):
        assert f"'nav.batches': '{word}'" in _read("js", "i18n", f"{lang}.js")


def test_the_batches_page_centres_by_the_table_and_follows_until_the_user_moves() -> None:
    centring = _read("js", "model", "centring.js")
    for name in ("signature", "targetOf", "scrollFor"):
        assert f"export const {name}" in centring or f"export function {name}" in centring
    page = _read("js", "views", "batches.js")
    for word in ("suspend(", "recentre(", "'wheel'", "'keydown'", "'touchmove'", "bindDrag("):
        assert word in page
    assert "data-project" not in page and "data-col=" in page


@pytest.fixture(scope="module")
def probe() -> dict[str, Any]:
    """The Batches page's code run under Node (`web_batches_probe.mjs`); skipped with no node."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [node, str(Path(__file__).with_name("web_batches_probe.mjs")), str(WEB)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    found: dict[str, Any] = json.loads(done.stdout)
    return found


def test_centring_targets_follow_the_spec_table(probe: dict[str, Any]) -> None:
    # finished + queued: the boundary; finished only: the last one's bottom; queued only: the first
    # one's top; a CR in progress: the middle of its band; nothing: no target
    assert probe["targets"] == [320, 300, 40, 420, None]


def test_the_scroll_stops_at_both_ends_and_a_cost_moves_nothing(probe: dict[str, Any]) -> None:
    assert probe["scrolls"] == [0, 800, 1600, 0]
    plain, costly, moved = probe["sig"]
    assert plain == costly and plain != moved


def test_the_columns_are_the_open_batches_in_picker_order(probe: dict[str, Any]) -> None:
    assert probe["order"]["cols"] == ["zeta", "alpha", "gamma"]  # not sorted: the picker's order
    assert probe["order"]["text"].count("Recentre") == len(probe["order"]["cols"])
    assert probe["empty"]["cols"] == []
    assert "No batch is running or paused in any project." in probe["empty"]["text"]


def test_the_same_cr_in_two_projects_has_its_own_keys_and_light(probe: dict[str, Any]) -> None:
    keys_a, keys_b = probe["keys"]
    assert not set(keys_a) & set(keys_b)
    assert probe["relit"] == [True, False]  # a light in one column is not put back in the other
    assert probe["relitAfterClear"] == [False, True]
