"""The cost shares in the web client, rendered for real: the receipt, the Costs page's tiles and
the Home are built by the client's own modules under Node (`web_cost_shares_render.mjs`, browser
globals stubbed) from fixture states, the "Copy as image" button and its menu with them. Plus two
reads of the shipped files: the words in both languages and the trend colours. Node is on every
runner the project's CI uses; a machine with none skips the renders."""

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
KEY = re.compile(r"^\s*'([\w.]+)':", re.M)
ZERO = re.compile(r"(?<![\d.])0 %")
NODE = shutil.which("node")

CAUSE = "untied tasks hold spend"
RECEIPT: dict[str, Any] = {
    "steering": {"label": "Foreman, x", "usd": 1.0},
    "drivers": [],
    "split": [],
}
MEASURED = {
    "orchestration": {"pct": 31, "floor": False, "cause": None},
    "chief": {"pct": 18, "floor": False, "cause": None},
}
FLOOR = {**MEASURED, "orchestration": {"pct": 31, "floor": True, "cause": CAUSE}}
UNMEASURED = {
    "orchestration": {"pct": None, "floor": False, "cause": "calls not priced"},
    "chief": {"pct": None, "floor": False, "cause": "no thread"},
}


def state(
    shares: dict[str, Any] | None,
    *,
    live: bool = True,
    receipt: bool = True,
    trend: dict[str, Any] | None = None,
    steering: str = "foreman",
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "id": "batch-9",
        "batch": "batch-9",
        "state": "paused" if live else "closed",
        "mode": "stack",
        "steering": steering,
        "crs": [],
        "spent_usd": 10,
        "cost_usd": 10,
        "budget_usd": 50,
        "cost_trend": trend,
    }
    if receipt:
        body["cost_receipt"] = {**RECEIPT, **({"shares": shares} if shares else {})}
    data = {"batch": body, "history": []} if live else {"batch": None, "history": [body]}
    return {
        "data": data,
        "historyOpen": [],
        "batchId": None,
        "now": "2026-12-12T10:00:00Z",
        "project": "p",
    }


FIXTURES: dict[str, dict[str, Any]] = {
    "measured": {
        "state": state(
            MEASURED,
            trend={
                "orchestration": {"delta": 2, "since": "batch-8", "floor": False},
                "chief": {"delta": -3, "since": "batch-8", "floor": False},
            },
        )
    },
    "floor": {
        "state": state(
            FLOOR, trend={"orchestration": {"delta": 2, "since": "batch-8", "floor": True}}
        )
    },
    "unmeasured": {"state": state(UNMEASURED)},
    "direct": {"state": state(MEASURED, steering="direct")},
    "pending": {"state": state(None, receipt=False)},
    "old": {"state": state(None, live=False)},
    "oldlive": {"state": state(None)},
    "french": {"lang": "fr", "state": state(UNMEASURED)},
}


def stamped(
    crs: tuple[str, ...] = (), *, batch_state: str = "paused", receipt: bool = True
) -> dict[str, Any]:
    """A paused (or other) batch whose CRs are in the given states."""
    out = state(MEASURED if receipt else None, live=batch_state != "closed", receipt=receipt)
    body = out["data"]["batch"] or out["data"]["history"][0]
    body["state"] = batch_state
    body["crs"] = [{"cr": f"CR-{n}", "title": "t", "state": c} for n, c in enumerate(crs, 1)]
    return out


ENDED = ("merged", "done", "cancelled", "abandoned")
STAMPS: dict[str, tuple[dict[str, Any], str | None]] = {
    "ended": (stamped(ENDED), "READY TO CLOSE"),
    "cancelled": (stamped(("cancelled", "cancelled")), "READY TO CLOSE"),
    "pending": (stamped(ENDED, receipt=False), "READY TO CLOSE"),
    "open": (stamped(("merged", "ready", "merged")), "NOT FINISHED"),
    "empty": (stamped(), "NOT FINISHED"),
    "running": (stamped(("merged", "merged"), batch_state="running"), "NOT FINISHED"),
    "closed": (stamped(("merged",), batch_state="closed"), None),
}
for _name, (_state, _) in STAMPS.items():
    FIXTURES[f"stamp-{_name}"] = {"state": _state}
FIXTURES["stamp-french"] = {"lang": "fr", "state": STAMPS["ended"][0]}

# "Copy as image": what the browser offers, and whether the menu was asked open or a copy runs.
ABLE = {"secure": True, "write": True}
COPIES: dict[str, tuple[dict[str, bool], dict[str, bool]]] = {
    "shut": (ABLE, {}),
    "open": (ABLE, {"copyMenu": True}),
    "busy": (ABLE, {"copyMenu": True, "copying": True}),
    "unsupported": ({"secure": True, "write": False}, {"copyMenu": True}),
    "insecure": ({"secure": False, "write": True}, {"copyMenu": True}),
}
LANGS = ("en", "fr")
for _lang in LANGS:
    for _name, (_page, _ui) in COPIES.items():
        FIXTURES[f"copy-{_name}-{_lang}"] = {
            "lang": _lang,
            "page": _page,
            "state": {**state(MEASURED), **_ui},
        }
ENTRIES = {
    "en": ("Short, without the detail", "Long, the whole receipt"),
    "fr": ("Court, sans le détail", "Long, le ticket entier"),
}
WHY_NOT = {
    "unsupported": {"en": "cannot copy an image", "fr": "ne sait pas copier une image"},
    "insecure": {"en": "only works on this machine", "fr": "ne marche que sur cette machine"},
}


@pytest.fixture(scope="module")
def pages() -> dict[str, dict[str, str]]:
    if NODE is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [NODE, str(HERE / "web_cost_shares_render.mjs"), str(WEB)],
        input=json.dumps(FIXTURES),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    found: dict[str, dict[str, str]] = json.loads(done.stdout)
    return found


PLACES = ("receipt", "costs", "home")


@pytest.mark.parametrize("place", PLACES)
def test_a_measured_share_is_a_percent_with_its_trend_in_colour(
    pages: dict[str, dict[str, str]], place: str
) -> None:
    page = pages["measured"][place]
    assert "31 %" in page and "18 %" in page
    assert "▲ 2 pts since batch-8" in page and "trend up" in page
    assert "▼ 3 pts since batch-8" in page and "trend down" in page
    assert ">not measured<" not in page and "not computed yet" not in page


@pytest.mark.parametrize("place", PLACES)
def test_a_floor_reads_at_least_with_its_cause_and_its_trend_mark_in_tooltips(
    pages: dict[str, dict[str, str]], place: str
) -> None:
    page = pages["floor"][place]
    assert "at least 31 %" in page
    assert re.search(rf'title="[^"]*{CAUSE}', page)
    assert re.search(r'class="trend up" title="A floor', page)


@pytest.mark.parametrize("place", PLACES)
def test_a_share_not_measured_says_so_with_its_cause_in_a_tooltip_and_never_zero(
    pages: dict[str, dict[str, str]], place: str
) -> None:
    page = pages["unmeasured"][place]
    assert ">not measured<" in page
    assert "calls not priced" in page and "no thread" in page
    assert re.search(r'title="[^"]*calls not priced', page)
    assert not ZERO.search(page) and "not computed yet" not in page
    assert ">calls not priced<" not in page  # the cause is the tooltip, not the value
    assert "non mesuré" in pages["french"][place]


@pytest.mark.parametrize("place", PLACES)
def test_the_orchestration_tooltip_names_its_steering(
    pages: dict[str, dict[str, str]], place: str
) -> None:
    assert re.search(r'title="Foreman \+ CR Drivers', pages["measured"][place])
    assert re.search(r'title="steering \+ CR Drivers', pages["direct"][place])


@pytest.mark.parametrize("place", PLACES)
def test_a_receipt_not_computed_yet_shows_a_dash_and_not_computed_yet(
    pages: dict[str, dict[str, str]], place: str
) -> None:
    page = pages["pending"][place]
    assert "not computed yet" in page and "—" in page
    assert ">not measured<" not in page and not ZERO.search(page)


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("name", ("old", "oldlive"))
def test_a_receipt_with_figures_and_no_shares_shows_none(
    pages: dict[str, dict[str, str]], place: str, name: str
) -> None:
    page = pages[name][place]
    assert "Orchestration" not in page and "Chief of Staff" not in page
    assert "not computed yet" not in page and "not measured" not in page


def test_the_share_words_are_in_both_languages_and_the_trend_uses_the_ink_tokens() -> None:
    keys = {
        lang: set(KEY.findall((WEB / "js" / "i18n" / f"{lang}-costs.js").read_text("utf-8")))
        for lang in ("en", "fr")
    }
    shares = {k for k in keys["en"] if k.startswith("costs.share_")}
    assert keys["en"] == keys["fr"]
    assert {"costs.share_unmeasured", "costs.share_tip_foreman", "costs.share_trend_up"} <= shares
    css = (WEB / "css" / "components.css").read_text("utf-8")
    assert re.search(r"\.trend\.up\s*\{[^}]*var\(--bad-ink\)", css)
    assert re.search(r"\.trend\.down\s*\{[^}]*var\(--ok-ink\)", css)


@pytest.mark.parametrize("name", STAMPS)
def test_the_receipt_holds_the_stamp_its_batch_earns_and_only_that_one(
    pages: dict[str, dict[str, str]], name: str
) -> None:
    page = pages[f"stamp-{name}"]["receipt"]
    wanted = STAMPS[name][1]
    for word in ("READY TO CLOSE", "NOT FINISHED"):
        assert (word in page) == (word == wanted)


def test_the_green_stamp_reads_in_french(pages: dict[str, dict[str, str]]) -> None:
    page = pages["stamp-french"]["receipt"]
    assert "PRÊT À CLORE" in page and "PAS FINI" not in page


def test_the_stamp_variant_is_green_and_the_base_stamp_stays_red() -> None:
    css = (WEB / "css" / "views" / "costs-stamp.css").read_text("utf-8")
    base = re.search(r"\.ticket \.stamp \{([^}]*)\}", css)
    variant = re.search(r"\.ticket \.stamp\.to-close \{([^}]*)\}", css)
    assert base and variant
    assert "var(--bad-ink)" in base.group(1)
    assert "var(--ok-ink)" in variant.group(1) and "--bad-ink" not in variant.group(1)


@pytest.mark.parametrize("lang", LANGS)
def test_the_copy_menu_holds_the_short_then_the_long_entry_only_when_open(
    pages: dict[str, dict[str, str]], lang: str
) -> None:
    page = pages[f"copy-open-{lang}"]["costs"]
    assert 'aria-haspopup="menu" aria-expanded="true"' in page and 'role="menu"' in page
    found = re.findall(r'role="menuitem" data-copy="(\w+)"[^>]*>([^<]+)<', page)
    assert found == list(zip(("short", "long"), ENTRIES[lang], strict=True))
    for name in ("shut", "busy"):
        other = pages[f"copy-{name}-{lang}"]["costs"]
        assert 'aria-expanded="false"' in other and 'role="menu' not in other


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", WHY_NOT)
def test_a_page_that_cannot_copy_greys_the_button_says_why_and_has_no_menu(
    pages: dict[str, dict[str, str]], name: str, lang: str
) -> None:
    page = pages[f"copy-{name}-{lang}"]["costs"]
    assert re.search(r"data-copy-receipt[^>]* disabled>", page)
    assert WHY_NOT[name][lang] in page
    assert 'role="menu' not in page and "aria-haspopup" not in page
