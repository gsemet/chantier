"""The Notifications page's Recent activity card, read as it ships: the page draws and mounts it
after its list, its feed subscribes and stops what it subscribes, its model is pure and reads what a
line says, and its words are in both languages. And the `actor` its lines and `log` show for an
event stored before the Site Manager's rename."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from batch_helpers import changes, open_batch
from conftest import Chantier

from chantier.board.state import project_state
from chantier.core.repo import Repo

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
KEY = re.compile(r"^\s*'([\w.]+)':", re.M)
USED = re.compile(
    r"""\bt(n?)\(\s*(?:\w+ \? )?'(activity\.[\w.]+)'(?:\s*:\s*'(activity\.[\w.]+)')?"""
)


def _read(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def test_the_notifications_page_draws_the_card_after_its_list_and_mounts_it() -> None:
    page = _read("js", "views", "inbox.js")
    assert page.index("activity.render(state)") > page.index('class="inbox-list"')
    assert "activity.mount(root)" in page
    assert (
        "### Recent activity" in _read("DESIGN.md").split("## The Inbox page")[1].split("\n## ")[0]
    )


def test_the_feed_resumes_its_journal_and_stops_every_subscription() -> None:
    feed, card = _read("js", "views", "activity-feed.js"), _read("js", "views", "activity.js")
    assert re.findall(r"\bsubscribe\('([a-z]+)'", feed) == ["events", "project"]
    # the whole line: a subscription made again loses no line (`heard` holds the assignment too)
    assert "if (project in seen) args.after = seen[project];" in feed
    stopped = re.findall(r"for \(const stop of stops\) stop\(\);", feed)
    assert len(stopped) == len(["one project", "each of all"])
    assert "for (const id of [...stops.keys()]) leave(id);" in feed
    assert "offs.push(watchActivity())" in card and "for (const off of offs) off();" in card
    assert not re.search(r"setTimeout|setInterval|localStorage", feed + card)


def test_the_model_is_pure_reads_each_detail_and_keeps_2000_lines() -> None:
    model = _read("js", "model", "activity.js")
    imports = re.findall(r"from '([^']+)'", model)
    assert not [i for i in imports if re.search(r"core/(store|transport|api)\.js", i)]
    assert not re.search(r"\b(document|localStorage)\b", model)
    for field in ("actor", "source", "result", "round", "order_kind", "reason", "note"):
        assert re.search(rf"\b{field}\b", model), field
    assert "FLOW = 2000" in model


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_the_words_the_card_uses_are_in_the_language(lang: str) -> None:
    keys = set(KEY.findall(_read("js", "i18n", f"{lang}-inbox.js")))
    used: set[str] = set()
    for parts in (
        ("views", "activity.js"),
        ("views", "activity-feed.js"),
        ("model", "activity.js"),
    ):
        for counted, *found in USED.findall(_read("js", *parts)):
            names = [name for name in found if name]
            used |= set(names) | ({f"{name}.one" for name in names} if counted else set())
    assert {"activity.heading", "activity.new.one", "activity.no_batch"} <= used
    assert used <= keys


# the second: an event recorded before the Site Manager's rename, read and shown as it
@pytest.mark.parametrize("actor", ["site-manager", "chief-of-staff"])
def test_log_and_the_boards_events_show_a_stored_actor_as_the_site_manager(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, actor: str
) -> None:
    (cr,) = open_batch(repo, chantier, monkeypatch, "One")
    event = {"t": "2026-12-01T10:00:00Z", "actor": actor, "kind": "note", "cr": cr, "note": "kept"}
    with (changes(repo) / "4-batch" / "events.jsonl").open("a", encoding="utf-8") as events:
        events.write(json.dumps(event) + "\n")
    code, out, err = chantier("log", cr)
    assert code == 0, err
    assert "2026-12-01T10:00:00Z site-manager note note=kept" in out
    shown = project_state("proj", Repo.find(), False, None)["events"]
    assert [e["actor"] for e in shown if e.get("note") == "kept"] == ["site-manager"]
