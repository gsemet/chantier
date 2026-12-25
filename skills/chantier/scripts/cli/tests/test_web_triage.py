"""Triage's last column, its cards' grill dot and destination chip, and the Batch page's paused
banner, rendered for real: the client's own modules run under Node (`web_triage_render.mjs`,
browser globals stubbed) on fixture states, as `test_cost_shares_web.py` does. Plus the reads of
the shipped files that must agree (class names and sheets, words in both languages). A machine
with no Node skips the renders."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")
KEY = re.compile(r"^\s*'([\w.]+)':", re.M)


def item(slug: str, grill: str = "raw", marked: str | None = None, **more: Any) -> dict[str, Any]:
    return {
        "item": slug,
        "title": f"Title of {slug}",
        "grill": grill,
        "running_batch": marked,
        "labels": [],
        "files": 0,
        "open_waits": [],
        **more,
    }


def cr(n: int, stage: str, state: str = "working", waits: tuple[str, ...] = (), **more: Any) -> Any:
    return {
        "cr": f"CR-{n}",
        "title": f"cr {n}",
        "stage": stage,
        "state": state,
        "open_waits": [{"type": w} for w in waits],
        "times": {},
        **more,
    }


def page(
    *,
    inbox: list[dict[str, Any]] | None = None,
    batch: dict[str, Any] | None = None,
    crs: list[dict[str, Any]] | None = None,
    tab: str = "kanban",
    **top: Any,
) -> dict[str, Any]:
    body = None
    if batch is not None:
        body = {
            "id": "batch-15",
            "state": "paused",
            "mode": "stack",
            "steering": "foreman",
            "crs": crs or [],
            "crs_total": len(crs or []),
            "slots": {"taken": 0, "total": 3},
            "spent_usd": 1,
            "budget_usd": 50,
            **batch,
        }
    backlog = {"inbox": inbox or [], "P1": [], "P2": [], "P3": [], "P4": [], "3-ready": []}
    return {
        "state": {
            "data": {"backlog": backlog, "batch": body, "history": [], "next_batch": None},
            "batchTab": tab,
        }
    }


STAGES = ("raw", "grill", "specifying", "specified", "automatable")
MARKED = [item("a-marked", "grill", marked="batch-15"), item("b-plain", "grill")]
BUSY = [
    cr(1, "1-pending", "queued"),
    cr(2, "2-actives"),
    cr(3, "2-actives", "blocked"),
    cr(4, "3-done", "merged"),
    cr(5, "3-done", "done"),
    cr(6, "2-actives", "blocked", waits=("answer",)),
    cr(7, "2-actives", waits=("approval", "answer")),
]


def banner_case(crs: list[dict[str, Any]], **batch: Any) -> dict[str, Any]:
    return page(batch=batch, crs=crs)


FIXTURES: dict[str, dict[str, Any]] = {
    "marked": {
        **page(inbox=MARKED, batch={"state": "running"}, crs=BUSY),
        "drops": [
            ["a-marked", "running-batch"],
            ["a-marked", "inbox"],
            ["a-marked", "P2"],
            ["b-plain", "running-batch"],
            ["b-plain", "inbox"],
            ["b-plain", "P2"],
        ],
    },
    "stages": page(inbox=[item(f"s-{g}", g) for g in STAGES]),
    "paused-empty": page(batch={}, crs=[]),
    "no-batch": page(inbox=[item("x")]),
    "french": {**page(inbox=MARKED, batch={"state": "running"}, crs=BUSY), "lang": "fr"},
    "french-banner": {**banner_case([cr(1, "2-actives", waits=("answer",))]), "lang": "fr"},
    "b-quiet": banner_case([cr(1, "2-actives")]),
    "b-one": banner_case([cr(1, "2-actives", waits=("approval",))]),
    "b-two": banner_case(
        [cr(2, "2-actives", waits=("approval",)), cr(3, "2-actives", waits=("answer",))]
    ),
    "b-both": banner_case([cr(2, "2-actives", waits=("approval", "answer"))]),
    "b-ready": banner_case(
        [cr(1, "2-actives", "ready", readiness="ready to merge", pr=5), cr(2, "2-actives")]
    ),
    "b-ready-waits": banner_case(
        [
            cr(1, "2-actives", "ready", readiness="ready to merge", pr=5),
            cr(2, "2-actives", waits=("answer",)),
        ]
    ),
    "b-pending": banner_case([cr(1, "1-pending", "queued")]),
    "b-ended": banner_case([cr(1, "3-done", "merged"), cr(2, "3-done", "done")]),
    "b-ended-waits": banner_case([cr(1, "3-done", "merged")]),
    "b-blocked": banner_case([cr(1, "2-actives", "blocked")]),
    "b-nocr": page(batch={"crs_total": 0}, crs=[]),
    "b-running": page(batch={"state": "running"}, crs=[cr(1, "2-actives")]),
    "b-graph": page(batch={}, crs=[cr(1, "2-actives")], tab="graph"),
    "b-handed": banner_case(
        [cr(1, "2-actives", "handover", waits=("approval", "answer", "pipeline"))]
    ),
}


@pytest.fixture(scope="module")
def pages() -> dict[str, dict[str, Any]]:
    if NODE is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [NODE, str(HERE / "web_triage_render.mjs"), str(WEB)],
        input=json.dumps(FIXTURES),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    found: dict[str, dict[str, Any]] = json.loads(done.stdout)
    return found


def column(html: str, name: str) -> str:
    """The markup of a column or lane by its aria-label."""
    start = html.rfind("<section", 0, html.index(f'aria-label="{name}"'))
    return html[start : start + 20000]


def cards_in(html: str, name: str) -> str:
    """The part of the last column's `name` lane: up to the next lane."""
    lane = column(html, name)
    nxt = lane.find("<section", 10)
    return lane[:nxt] if nxt > 0 else lane


def test_a_marked_cr_stays_in_its_column_with_its_destination_chip(
    pages: dict[str, dict[str, Any]],
) -> None:
    html = pages["marked"]["triage"]
    inbox = cards_in(html, "Inbox")
    assert "a-marked" in inbox and "→ batch-15" in inbox
    assert inbox.count("→ batch-15") == 1  # only the marked one has the chip
    current = cards_in(html, "Current batch")
    assert "a-marked" not in current
    assert "batch-15 · running · 1 marked, waiting for order" in current
    assert "waiting for its spec" not in html and "joins soon" not in html


@pytest.mark.parametrize(
    ("stage", "dot", "word"),
    [
        ("raw", "raw", "raw"),
        ("grill", "grill", "in grill"),
        ("specifying", "grill", "in grill"),
        ("specified", "spec", "specified"),
        ("automatable", "auto", "automatable"),
    ],
)
def test_each_stage_gives_its_dot_and_keeps_its_word(
    pages: dict[str, dict[str, Any]], stage: str, dot: str, word: str
) -> None:
    html = pages["stages"]["triage"]
    card = html[html.index(f'data-slug="s-{stage}"') :].split("</div></div>")[0]
    assert f'class="gs {dot}" aria-hidden="true"' in card
    assert f">{word}<" in card
    top = card[card.index('class="card-top"') :]
    assert top.index('class="tag') < top.index('class="gs ')  # the priority chip comes first


def test_current_batch_draws_the_pending_cards_only_with_its_four_counters(
    pages: dict[str, dict[str, Any]],
) -> None:
    current = cards_in(pages["marked"]["triage"], "Current batch")
    assert 'data-key="pend-CR-1"' in current
    assert current.count('data-key="pend-') == 1
    assert '<span class="column-count">1</span>' in current
    # development 2-actives: CR-2, CR-3, CR-6, CR-7; finished 2; blocked CR-3 and CR-6 (CR-3 twice
    # counted: it is in development too); waiting: CR-6 and CR-7
    assert "4 in development · 2 finished · 2 blocked · 2 waiting for you" in current


def test_an_empty_paused_batch_says_so_and_no_batch_greys_the_lane(
    pages: dict[str, dict[str, Any]],
) -> None:
    assert "batch-15 · paused · no CR in it" in pages["paused-empty"]["triage"]
    assert "in development" in pages["paused-empty"]["triage"]
    lane = cards_in(pages["no-batch"]["triage"], "Current batch")
    assert "column-idle" in lane and "no running batch" in lane
    assert "in development" not in lane and 'data-key="pend-' not in lane


def test_the_drops_write_what_the_table_says(pages: dict[str, dict[str, Any]]) -> None:
    # marked on Current batch: nothing; marked on its own column: sent; marked elsewhere: sent;
    # unmarked on Current batch: sent (the mark); on its own column: nothing; elsewhere: sent
    assert pages["marked"]["drops"] == [False, True, True, True, False, True]


def test_the_drop_rule_is_shared_by_a_post_it_and_a_group() -> None:
    for name in ("move.js", "groups.js"):
        assert "dropWrites" in (WEB / "js" / "triage" / name).read_text("utf-8")


def text_of(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


def banner(pages: dict[str, dict[str, Any]], name: str) -> str | None:
    found = re.search(r'<div class="pbanner"[^>]*>(.*?)</div>', pages[name]["batch"], re.S)
    return text_of(found.group(1)) if found else None


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("b-quiet", "batch-15 is paused No CR is ready for now."),
        (
            "b-one",
            "batch-15 is paused No CR is ready. 1 CR waits for you: CR-1 (approval).",
        ),
        (
            "b-two",
            "batch-15 is paused No CR is ready. "
            "2 CRs wait for you: CR-2 (approval), CR-3 (answer).",
        ),
        (
            "b-both",
            "batch-15 is paused No CR is ready. 1 CR waits for you: CR-2 (approval, answer).",
        ),
        ("b-ready", "batch-15 is paused"),
        ("b-ready-waits", "batch-15 is paused 1 CR waits for you: CR-2 (answer)."),
        ("b-pending", "batch-15 is paused"),
        ("b-ended", "batch-15 is paused"),
        ("b-blocked", "batch-15 is paused No CR is ready for now."),
        ("b-nocr", "batch-15 is paused No CR is ready for now."),
        ("b-graph", "batch-15 is paused No CR is ready for now."),
    ],
)
def test_the_paused_banner_by_the_cell_of_its_table(
    pages: dict[str, dict[str, Any]], name: str, text: str
) -> None:
    assert banner(pages, name) == text


def test_a_handed_over_cr_asks_the_user_nothing(pages: dict[str, dict[str, Any]]) -> None:
    assert banner(pages, "b-handed") == "batch-15 is paused No CR is ready for now."
    assert "0 waiting for you" in pages["b-handed"]["triage"]
    assert "<span>waits: pipeline</span>" in pages["b-handed"]["batch"]  # no approval, no answer


def test_no_banner_for_a_running_batch_or_no_batch(pages: dict[str, dict[str, Any]]) -> None:
    assert banner(pages, "b-running") is None
    assert "pbanner" not in pages["no-batch"]["batch"]
    assert 'role="status"' in pages["b-quiet"]["batch"].split('class="pbanner"')[1][:40]


def test_a_batch_with_no_cr_yet_keeps_its_line_under_the_banner(
    pages: dict[str, dict[str, Any]],
) -> None:
    html = pages["b-nocr"]["batch"]
    assert html.index("pbanner") < html.index("Paused, no CR yet")


def test_a_blocked_cr_with_no_user_wait_is_counted_blocked_only(
    pages: dict[str, dict[str, Any]],
) -> None:
    assert "CR-1" not in (banner(pages, "b-blocked") or "")
    # b-blocked has no Triage lane in its fixture; the shared rule is the same function: see the
    # marked fixture, where CR-3 (blocked, no wait) is blocked but not waiting for you
    assert "2 blocked · 2 waiting for you" in pages["marked"]["triage"]


def test_the_lane_and_the_banner_read_in_french(pages: dict[str, dict[str, Any]]) -> None:
    html = pages["french"]["triage"]
    assert "Batch actuel" in html and "1 marquée(s), en attente d\u2019ordre" in html
    assert "4 en développement" in html and "2 vous attendent" in html
    french = banner(pages, "french-banner") or ""
    assert "Aucune CR n\u2019est prête. 1 CR vous attend : CR-1 (" in french
    assert "batch-15 est en pause" in (banner(pages, "french-banner") or "")


def test_the_dot_classes_and_the_sheet_agree_and_the_words_are_in_both_languages() -> None:
    css = (WEB / "css" / "views" / "triage.css").read_text("utf-8")
    for stage in ("raw", "grill", "spec", "auto"):
        assert re.search(rf"\.gs\.{stage} \{{", css)
    assert ".gs.specified" not in css and ".gs.automatable" not in css
    chip = (WEB / "css" / "components" / "chip.css").read_text("utf-8")
    assert ".tag.dest" in chip
    for part in ("write", "batch"):
        keys = {
            lang: set(KEY.findall((WEB / "js" / "i18n" / f"{lang}-{part}.js").read_text("utf-8")))
            for lang in ("en", "fr")
        }
        assert keys["en"] == keys["fr"]
    write = (WEB / "js" / "i18n" / "en-write.js").read_text("utf-8")
    assert "state_specifying" not in write and "state_written" not in write
