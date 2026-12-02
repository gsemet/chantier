"""The board's Configuration page and a host's fallback list (`hosts.<host>.fallback`): the
route's writes and refusals called in-process on a prepared state, the view's layers, the journal's
words, the web client's block and the docs that name it."""

from __future__ import annotations

import re
from typing import Any

import pytest
from batch_helpers import host as set_host
from conftest import PLUGIN_ROOT, Chantier, Surface
from test_board_config import (
    BAD,
    CONFLICT,
    MINE,
    MINE_FILE,
    OK,
    TERRA,
    _change,
    _on_surface,
    _put_file,
)
from test_board_design import DESIGN, _web

from chantier.board import config_api
from chantier.hub import schemas

SOL = "gpt-6.1-sol"
LIST_HEAD = "hosts:\n  copilot:\n    fallback:\n"
ENTRY = "      - "  # a list's entry, in the file's indentation
HELD_LIST = MINE_FILE + "hosts:\n  copilot:\n    fallback: [gpt-6.1-sol] # mine too\n"
ROLE_RESET = "    roles:\n      coder:\n        model: default\n"
FALLBACK_PUTS = [
    # (id, project file, host, value, status, the file's text after, or the refusal's words)
    ("one model", MINE_FILE, "copilot", [TERRA], OK, MINE_FILE + LIST_HEAD + f"{ENTRY}{TERRA}\n"),
    ("two replace a list", HELD_LIST, "copilot", [TERRA, SOL], OK,
     # the comment keeps its column
     MINE_FILE + "hosts:\n  copilot:\n    fallback:               # mine too\n"
     f"{ENTRY}{TERRA}\n{ENTRY}{SOL}\n"),
    ("replace a reset", "hosts:\n  copilot:\n    fallback: default\n", "copilot", [SOL], OK,
     LIST_HEAD + f"{ENTRY}{SOL}\n"),
    ("null removes", HELD_LIST, "copilot", None, OK, MINE_FILE),
    ("null keeps a role reset", "hosts:\n  copilot:\n    fallback: [gpt-6.1-sol]\n" + ROLE_RESET,
     "copilot", None, OK, "hosts:\n  copilot:\n" + ROLE_RESET),
    ("empty", MINE_FILE, "copilot", [], BAD, "list of one or more models, or null"),
    ("a scalar", MINE_FILE, "copilot", TERRA, BAD, "list of one or more models, or null"),
    ("not a text", MINE_FILE, "copilot", [1], BAD, "list of one or more models, or null"),
    ("twice", MINE_FILE, "copilot", [TERRA, TERRA], BAD, "list of one or more models, or null"),
    ("default", MINE_FILE, "copilot", ["default"], CONFLICT, 'choose "inherited"'),
    ("unknown", MINE_FILE, "copilot", ["gpt-nope"], CONFLICT,
     r"chantier\.yaml:\d+: hosts\.copilot\.fallback: model \"gpt-nope\" is unknown"),
    ("inherit on T3 Code", MINE_FILE, "t3code", ["inherit"], CONFLICT,
     r"chantier\.yaml:\d+: hosts\.t3code\.fallback: \"inherit\" is the parent's own model"),
]  # fmt: skip


@pytest.mark.parametrize("case", FALLBACK_PUTS, ids=[c[0] for c in FALLBACK_PUTS])
def test_a_fallback_list_is_written_as_a_block_or_refused_with_the_clis_words(
    surface: Surface, monkeypatch: pytest.MonkeyPatch, case: tuple[Any, ...]
) -> None:
    name, start, host, value, status, after = case
    path = surface.project / "chantier.yaml"
    path.write_bytes(b"\xef\xbb\xbf" + start.encode())  # a byte-order mark, kept
    call = _on_surface(monkeypatch)
    sha = call("GET")[1]["sha256"]
    change = {"host": host, "key": "fallback", "value": value}
    code, dry = call("PUT", {"changes": [change], "base_sha256": sha, "dry_run": True})
    assert code == status, (name, dry)
    code, answer = call("PUT", {"changes": [change], "base_sha256": sha})
    assert code == status, (name, answer)
    if status != OK:
        assert re.search(after, answer["error"]) and re.search(after, dry["error"])
        assert path.read_bytes() == b"\xef\xbb\xbf" + start.encode()
        return
    assert path.read_bytes() == b"\xef\xbb\xbf" + after.encode()
    shown = ", ".join(value) if value else "inherited"
    assert answer["journal"][0]["text"] == f"fallback = {shown} ({host})"
    assert answer["lines"] == [f"wrote {answer['view']['file']}", config_api.FALLBACK_APPLIES]


def test_a_stale_hash_writes_no_list_and_a_save_of_a_role_and_a_list_says_both_lines(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    _put_file(surface.project, MINE_FILE)
    call = _on_surface(monkeypatch)
    sha = call("GET")[1]["sha256"]
    listed = {"host": "copilot", "key": "fallback", "value": [TERRA]}
    code, answer = call("PUT", {"changes": [listed], "base_sha256": "0" * 64})
    assert code == CONFLICT and answer["stale"] is True
    assert (surface.project / "chantier.yaml").read_text("utf-8") == MINE_FILE
    both = [_change("coder", "model", TERRA), listed]
    code, answer = call("PUT", {"changes": both, "base_sha256": sha})
    assert code == OK, answer
    assert answer["lines"][-2:] == [config_api.FALLBACK_APPLIES, config_api.APPLIES]


def test_the_view_shows_each_layers_list_the_repositorys_override_and_no_other_setting(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    (surface.root / "chantier.yaml").write_text(
        "hosts:\n  claude:\n    fallback: [sonnet]\n  copilot:\n    fallback: default\n", "utf-8"
    )
    _put_file(surface.project, "hosts:\n  claude:\n    fallback: [haiku]\n")
    _put_file(surface.clone, "hosts:\n  claude:\n    fallback: [opus, sonnet]\n")
    view = _on_surface(monkeypatch)("GET")[1]
    claude, copilot = view["hosts"]["claude"]["fallback"], view["hosts"]["copilot"]["fallback"]
    assert claude == {
        "layers": {
            "defaults": None,
            "surface": ["sonnet"],
            "surface project": ["haiku"],
            "repository": ["opus", "sonnet"],
        },
        "effective": [
            {"id": "claude-opus-5-5", "name": "Claude Opus 5.5"},
            {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5"},
        ],
        "layer": "repository",
        "overridden_by": MINE,
    }
    assert copilot["layers"]["surface"] == "reset" and copilot["effective"] == []
    assert copilot["overridden_by"] is None
    assert not any(o["path"].endswith(".fallback") for o in view["others"])
    assert set(view["limits"]) == {
        "specifying.parallel",
        "batch.slots",
        "context.autocompact",
        "context.maximum",
    }
    assert not any("context" in o["path"] for o in view["others"])


T3_LIST = ["openai/gpt-6", "anthropic/claude-sonnet"]
HOST_LISTS = [
    ("claude", ["sonnet", "claude-haiku-5-5"], ["claude-sonnet-5-5", "claude-haiku-5-5"]),
    ("copilot", [SOL, TERRA], [SOL, TERRA]),
    ("t3code", T3_LIST, T3_LIST),
]  # fmt: skip


@pytest.mark.parametrize("case", HOST_LISTS, ids=[c[0] for c in HOST_LISTS])
def test_each_host_has_no_list_as_shipped_and_shows_the_saved_one_as_playbook_prints_it(
    surface: Surface,
    monkeypatch: pytest.MonkeyPatch,
    chantier: Chantier,
    case: tuple[str, list[str], list[str]],
) -> None:
    host, value, ids = case
    call = _on_surface(monkeypatch)
    shipped = call("GET")[1]
    assert shipped["hosts"][host]["fallback"]["effective"] == []
    assert shipped["hosts"][host]["fallback"]["layer"] is None
    path = surface.project / "chantier.yaml"
    assert not path.is_file() or "fallback" not in path.read_text("utf-8")
    change = {"host": host, "key": "fallback", "value": value}
    code, answer = call("PUT", {"changes": [change], "base_sha256": shipped["sha256"]})
    assert code == OK, answer
    held = call("GET")[1]["hosts"][host]["fallback"]
    assert [m["id"] for m in held["effective"]] == ids and held["layer"] == "surface project"
    set_host(monkeypatch, host)
    code, out, err = chantier("playbook")
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("fallback: ")]
    at = [line.index(f"{i},") for i in ids]
    assert at == sorted(at) and line.endswith("[surface project]")


@pytest.mark.parametrize(
    ("key", "end"),
    [
        ("hosts.claude.fallback", "applies from the next agent start"),
        ("hosts.claude.roles.coder.model", "applies at the next batch"),
    ],
)
def test_a_fallback_config_line_is_told_as_applying_from_the_next_agent_start(
    key: str, end: str
) -> None:
    text = schemas.config_text({"type": "config@1", "key": key, "old": None, "new": "a, b"})
    assert text == (
        f"config changed on the board: {key} inherited -> a, b; {end}; "
        "for the Chief of Staff: tell the user, act on nothing"
    )


FALLBACK_KEYS = (
    *("", ".text", ".none", ".add", ".add_text", ".add_button"),
    *(".up", ".down", ".remove", ".inherit"),
)


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_the_models_tab_draws_each_hosts_fallback_block_and_sends_one_list_change(
    lang: str,
) -> None:
    """The fallback block: under each host's role table, its controls, one change
    `{host, key: "fallback", value}` through `judge`, its sheet linked, its words in both
    languages, the open-batch banner reworded."""
    view = _web("js", "views", "config.js")
    block = _web("js", "views", "config-fallback.js")
    host = view[view.index("function hostBlock") :]
    assert host.index("</table></div>${fallbackBlock(") < host.index("${plans}</section>")
    assert "fallbackAsked(" in view and "judge(root, asked)" in view
    assert "fallbackChange(" in block[block.index("export function fallbackAsked") :]
    for mark in ("data-fb-add=", "data-fb-text=", "host.open_models", "aria-label=", "title="):
        assert mark in block
    edits = block[block.index("const EDITS = {") :]
    for act in ("up", "down", "remove", "inherit", "add"):
        assert f"  {act}: (list" in edits
    assert "key: 'fallback', value: list.length ? list : null" in block
    links = re.findall(r'<link rel="stylesheet" href="(css/[^"]+)"', _web("index.html"))
    assert links[links.index("css/views/config-limits.css") + 1] == "css/views/config-fallback.css"
    words = _web("js", "i18n", f"{lang}-board.js")
    used = set(re.findall(r"t\('(config\.fallback[\w.]*)'", block + view))
    assert used == {f"config.fallback{k}" for k in FALLBACK_KEYS}
    assert all(f"'{k}':" in words for k in used)
    banner = re.search(r"'config\.next_batch':\s*(['\"])(.*?)\1,", words, re.S)
    assert banner and ("agent start" if lang == "en" else "démarrage d'un agent") in banner[2]
    assert "## The Configuration page, Models tab" in DESIGN.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("doc", "words"),
    [
        ("AGENTS.md", "escalation, per host, and each host's fallback list"),
        ("AGENTS.md", "each role's agent, model and escalation, and each host's fallback list)"),
        ("docs/server-api.md", 'each host\'s `fallback` (`layers`, `effective`'),
        ("docs/server-api.md", '`{host, key: "fallback", value}` (a list of one or more models'),
        ("docs/web-board.md", "a change of a fallback list applies from the next agent start"),
        ("docs/web-board.md", "Removing the last model takes the key back too"),
    ],
)  # fmt: skip
def test_the_rules_and_the_docs_name_the_pages_fallback_list(doc: str, words: str) -> None:
    text = " ".join((PLUGIN_ROOT / doc).read_text(encoding="utf-8").split())
    assert words in text
