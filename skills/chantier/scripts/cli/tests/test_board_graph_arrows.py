"""The Batch graph and the mode switch's tooltips (`clients/web/DESIGN.md`), read from the shipped
files: one column in bands by state, the open waits only, one head per waiting CR, the lit arrows
drawn again above the cards, the Batch page's phone rules, a tip on each mode word of a live
batch."""

from __future__ import annotations

import re

from test_board_design import WEB


def _read(*parts: str) -> str:
    return WEB.joinpath(*parts).read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    """The declarations of the rule whose selector list holds `selector`."""
    found = re.search(r"(?:^|,)\s*" + re.escape(selector) + r"\s*(?:,[^{]*)?\{([^}]*)\}", css, re.M)
    assert found, selector
    return found.group(1)


def _number(text: str, prop: str) -> int | str:
    found = re.search(prop + r":\s*([\d.]+)", text)
    assert found, prop
    return found.group(1)


def test_the_graph_draws_one_head_per_cr_and_the_lit_arrows_on_top() -> None:
    graph = _read("js", "views", "batch-graph.js")
    assert "marker-end" not in graph[graph.index("function path(") : graph.index("function head(")]
    drawn = graph[graph.index("function head(") : graph.index("const LIT")]
    assert 'class="head"' in drawn and "data-to=" in drawn
    assert 'class="edges top"' in graph[graph.index("export function graphBlock") :]
    lit = graph[graph.index("export function light") : graph.index("export function relight")]
    assert "path.head" in lit and "svg.edges.top" in lit
    assert 'marker-end="url(#ar)"' in _read("js", "views", "batch-gantt.js")

    css = _read("css", "views", "batch-graph-edges.css")
    top, under = _rule(css, ".batch svg.edges.top"), _rule(css, ".batch svg.edges")
    assert int(_number(top, "z-index")) > int(_number(under, "z-index"))
    hl = _rule(css, ".batch svg.edges .head.hl")
    assert "fill: var(--accent)" in hl and "stroke: none" in hl
    assert _number(_rule(css, ".batch svg.edges .head.dim"), "opacity") == _number(
        _rule(css, ".batch svg.edges path.dim"), "opacity"
    )


def test_the_web_files_place_each_release_and_show_an_abandoned_one_as_ended() -> None:
    semantics = _read("js", "model", "semantics.js")
    assert "const CLOSED = ['merged', 'done', 'cancelled', 'abandoned'];" in semantics
    ordered = semantics[
        semantics.index("export function chain(") : semantics.index("export const openAfter")
    ]
    assert "isApart(c)" in ordered and "rankOf(a) - rankOf(b)" in ordered
    assert "isRelease" not in ordered  # no ranking of releases last
    merged = semantics[
        semantics.index("function byHandBack(") : semantics.index("export function prLists")
    ]
    assert "if (batch.mode === 'parallel') return byHandBack(open);" in merged
    assert "isApart(c)" in merged and "rankOf(a) - rankOf(b)" in merged

    for lang, above, after, last in (
        (
            "en",
            "each release above the CRs it waits for",
            "each release after the CRs it waits for",
            ("the release on top", "the release last", "the release after the others"),
        ),
        (
            "fr",
            "chaque release au-dessus des CR qu",
            "release après les CR qu",
            ("la release en haut", "la release en dernier", "la release après les autres"),
        ),
    ):
        for name in (f"{lang}.js", f"{lang}-mr.js"):
            words = _read("js", "i18n", name)
            assert above in words and after in words, name
            assert not any(old in words for old in last), name
        assert "'state.abandoned':" in _read("js", "i18n", f"{lang}-batch.js"), lang
        assert "'history.kind.abandoned':" in _read("js", "i18n", f"{lang}-history.js"), lang


def test_each_mode_word_of_a_live_batch_has_a_tip_in_both_languages() -> None:
    head = _read("js", "views", "batch-head.js")
    for needle in ('aria-describedby="mstip-', 'id="mstip-', 'role="tooltip"'):
        assert needle in head
    assert "mode.switch_to" in head and "mode.current" in head

    batch = _read("css", "views", "batch.css")
    assert not re.search(r"\.bmode \.ms span", batch)
    for state in ("hover", "focus", "focus-within"):
        assert f".bmode .ms > span:{state} .tip" in batch
    assert "right: 0" in _rule(batch, ".bmode .ms .tip")

    for lang in ("en", "fr"):
        words = _read("js", "i18n", f"{lang}.js")
        assert re.search(r"'mode\.switch_to': .*\{mode\}", words), lang
        assert "'mode.current':" in words, lang
    english = 'To switch, ask the Chief of Staff to "change the batch to {mode}"'
    assert english in _read("js", "i18n", "en.js")


def test_the_graph_draws_one_column_in_bands_and_the_open_waits_only() -> None:
    semantics = _read("js", "model", "semantics.js")
    assert "reducedEdges" not in semantics and "export function levels(" in semantics
    assert "orderLevels" not in semantics

    graph = _read("js", "views", "batch-graph.js")
    drawn = graph[
        graph.index("export function drawEdges") : graph.index("export function bindLight")
    ]
    assert "reducedEdges" not in graph and "metEdges(rows)" in drawn  # every declared wait
    assert "rows.filter(isOpen)" not in drawn
    assert "met" in drawn  # a met arrow is dashed
    css_met = _rule(_read("css", "views", "batch-graph-edges.css"), ".batch svg.edges path.met")
    assert "stroke-dasharray" in css_met
    assert "edges(" in _read("js", "views", "batch-gantt.js")
    block = graph[graph.index("const BANDS") : graph.index("const LANE")]
    for band in ("finished", "progress", "coming"):
        assert f"'{band}'" in block and f"'batch.band_{band}'" in block, band
    assert "levels(rows)" in block and 'data-band="' in block
    for old in ("orderLevels", "data-fold", "toggleFold", "unfolded", "gbar", "lvl"):
        assert old not in graph, old
    assert "data-fold" not in _read("js", "views", "batch.js")
    assert "toggleFold" not in _read("js", "views", "batch.js")

    # a narrow column's card wraps its top row rather than push the number or the state out
    card = _read("css", "components", "card.css")
    narrow = card[card.index("@container gin (width < 240px)") :]
    assert "flex-wrap: wrap" in _rule(narrow, ".card-compact .card-top")
    assert "text-overflow: ellipsis" in _rule(narrow, ".card-compact .card-top > .card-drop")
    assert "-webkit-line-clamp: 2" in _rule(narrow, ".card-compact .card-title")

    css = _read("css", "views", "batch-graph.css")
    assert "--graph-width" not in css and "--graph-width" not in _read("css", "tokens.css")
    assert ".lvl" not in css and ".gbar" not in css and "graph-level" not in css
    assert "graph-level" not in _read("css", "components", "chip.css")
    gantt = _read("css", "views", "batch-gantt.css")
    assert "overflow-x: auto" in _rule(gantt, '.batch .gscroll[data-scroll="gantt"]')

    for lang in ("en", "fr"):
        words = _read("js", "i18n", f"{lang}.js")
        for key in ("band_finished", "band_progress", "band_coming", "waits_for"):
            assert f"'batch.{key}':" in words, (lang, key)
        for key in ("no_dep", "level", "fold_merged", "fold_cancelled", "fold_show", "fold_hide"):
            assert f"'batch.{key}':" not in words, (lang, key)
        assert re.search(r"'batch\.arrow':\s*['\"][^\n]*;", words), lang
        assert "'batch.fold_abandoned':" in _read("js", "i18n", f"{lang}-batch.js"), lang


def test_the_batch_page_on_a_phone_opens_on_the_graph_with_one_row_of_figures() -> None:
    router, store = _read("js", "core", "router.js"), _read("js", "core", "store.js")
    assert "matchMedia('(max-width: 760px)').matches ? 'graph' : 'kanban'" in store
    assert "batchTab: defaultTab()," in store
    assert "defaultTab" in router and not re.search(r"(?<!DASH_)TABS\[0\]", router)

    batch = _read("css", "views", "batch.css")
    phone = batch[batch.index("@container page (max-width: 760px)") :]
    assert "1fr 1fr" not in phone and ".gcol" not in phone.split("/* the Kanban tab")[0]
    kpi = _read("css", "components.css")
    small = kpi[kpi.index(".batch .bhead .kpi") :]
    assert ".batch .bhead .kpi .sub" in small and ".batch .bhead .kpi .meter" in small

    card = _read("css", "components", "card.css")
    assert ".card-lite :is(.card-drop, .card-meta > :not(.card-end ~ *))" in card
    graph = _read("js", "views", "batch-graph.js")
    assert graph.count("variants: ['compact', 'lite']") == graph.count("variants:") > 1
    once = _read("js", "views", "batch.js")
    # no one-time scroll any more: the shared view centres by one target
    assert "let opened = false;" not in once and "scrollIntoView" not in once
    assert "viewTop()" not in once and "viewBottom()" not in once
    assert "scroll-margin-top" not in _read("css", "views", "batch-graph.css")
    assert not re.search(r"(?<![-\w])order:", _read("css", "views", "batch-prs.css"))
    assert "@container page (width <= 960px)" in batch
