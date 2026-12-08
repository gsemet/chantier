"""The Foreman's configured model: the `foreman:` line of `playbook`, the keys a session refuses,
the board's row and the cards' rule that no model outside its list starts without a yes."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from batch_helpers import host, open_batch, record
from conftest import SKILL, Chantier, Surface
from test_board_config import OK, _change, _on_surface, _row

from chantier.core.errors import EXIT_PRECONDITION
from chantier.host_rows import load_rows
from chantier.playbook.models import MODELS
from chantier.plugin_files import HOSTS, plugin_roles

SONNET = "(claude-sonnet-5-5, Claude Sonnet 5.5)"
OPUS = "claudeAgent/claude-opus-5-5"
LINES = [
    ("claude", "", f"model=sonnet {SONNET} effort=medium"),
    (
        "claude",
        "model: opus\neffort: high",
        "model=opus (claude-opus-5-5, Claude Opus 5.5) [repository] effort=high [repository]",
    ),
    (
        "claude",  # a written value equal to the shipped one is still the user's
        "model: claude-sonnet-5-5",
        f"model=sonnet {SONNET} [repository] effort=medium",
    ),
    ("t3code", "", "model=claude-sonnet-5-5 next=gemini-4-carbon, gpt-6.1-terra effort=medium"),
    ("t3code", f"model: {OPUS}", f"model={OPUS} [repository] effort=medium"),
    (
        "t3code",
        "model: inherit",
        "model=inherit (inherit, Inherit parent thread) [repository] effort=medium",
    ),
    ("copilot", "", "model=claude-sonnet-5.5 (claude-sonnet-5.5, Claude Sonnet 5.5)"),
    (
        "copilot",
        "model: claude-opus-5.5",
        "model=claude-opus-5.5 (claude-opus-5.5, Claude Opus 5.5) [repository]",
    ),
]


def _write(folder: Path, host_name: str, role: str, keys: str) -> None:
    body = "".join(f"        {line}\n" for line in keys.splitlines())
    text = f"hosts:\n  {host_name}:\n    roles:\n      {role}:\n{body}"
    (folder / "chantier.yaml").write_text(text, encoding="utf-8")


@pytest.mark.parametrize("case", LINES, ids=[f"{c[0]}-{c[1] or 'shipped'}" for c in LINES])
def test_playbook_prints_the_foremans_line_with_no_agent(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, str],
) -> None:
    host_name, keys, want = case
    host(monkeypatch, host_name)
    if keys:
        _write(surface.clone, host_name, "foreman", keys)
    code, out, err = chantier("playbook")
    assert code == 0, err
    assert [ln for ln in out if ln.startswith("foreman:")] == [f"foreman: {want}"], out
    assert "foreman" not in plugin_roles(host_name)  # a session, never an agent


KEPT = [
    ("claude", "opus", "opus (claude-opus-5-5, Claude Opus 5.5)"),
    ("t3code", OPUS, OPUS),
]


@pytest.mark.parametrize("case", KEPT, ids=[c[0] for c in KEPT])
def test_a_batch_reads_its_foreman_now_and_no_driver_is_told_of_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: tuple[str, str, str]
) -> None:
    host_name, model, named = case
    want = f"foreman: model={named} [repository] effort=high [repository]"
    yaml = repo / "chantier.yaml"
    coder = f"hosts:\n  {host_name}:\n    roles:\n      coder:\n        skills: [jira]\n"
    own = f"      foreman:\n        model: {model}\n        effort: high\n"
    yaml.write_text(coder + own, encoding="utf-8")
    (cr,) = open_batch(repo, chantier, monkeypatch, "Foreman kept", on=host_name)
    for command in (("take", cr, "--epoch", 1), ("handoff", cr)):
        code, out, err = chantier(*command)
        assert code == 0, err
        told = [ln.split()[1] for ln in out if ln.startswith("team: ")]
        assert told == ["coder"], out
    shown = ("playbook", "--batch", record(repo)["id"])
    assert want in chantier(*shown)[1]
    yaml.write_text(coder, encoding="utf-8")  # the file drops the Foreman: so does the batch
    code, out, err = chantier(*shown)
    assert code == 0, err
    (line,) = [ln for ln in out if ln.startswith("foreman:")]
    assert line != want and "[repository]" not in line and line.endswith("effort=medium")


REFUSED = [
    ("claude", "foreman", "agent: mine", '"agent" is not set on a session'),
    ("claude", "foreman", "escalation: opus", '"escalation" is not set on a session'),
    ("t3code", "foreman", "skills: [a]", '"skills" is not set on a session'),
    ("copilot", "foreman", "tools: [a]", '"tools" is not set on a session'),
    ("copilot", "foreman", "effort: medium", "Copilot cannot start an agent with an effort"),
    ("claude", "chief-of-staff", "model: opus", "is not one of the plugin's roles"),
    ("claude", "griller", "model: opus", "is not one of the plugin's roles"),
]


@pytest.mark.parametrize("case", REFUSED, ids=[f"{c[1]}-{c[2]}" for c in REFUSED])
def test_a_session_takes_a_model_and_an_effort_and_nothing_else(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, str, str],
) -> None:
    host_name, role, keys, said = case
    host(monkeypatch, host_name)
    _write(surface.clone, host_name, role, keys)
    code, out, _ = chantier("playbook")
    assert code == EXIT_PRECONDITION
    (line,) = [ln for ln in out if said in ln]
    assert re.search(r"chantier\.yaml:\d+: role ", line) and f'"{role}"' in line, line


@pytest.mark.parametrize("host_name", HOSTS)
def test_the_boards_row_has_a_model_and_no_agent_and_a_save_is_journalled(
    surface: Surface, monkeypatch: pytest.MonkeyPatch, host_name: str
) -> None:
    call = _on_surface(monkeypatch)
    view = call("GET")[1]
    row = _row(view, host_name, "foreman")
    assert row["session"] and row["start"] == "session" and row["description"]
    assert row["agent"]["effective"] is None and not row["escalation"]["allowed"]
    assert not _row(view, host_name, "coder")["session"]
    wanted = {"claude": "claude-opus-5-5", "copilot": "claude-opus-5.5", "t3code": OPUS}[host_name]
    change = _change("foreman", "model", wanted, host_name)
    code, answer = call("PUT", {"changes": [change], "base_sha256": view["sha256"]})
    assert code == OK, answer
    assert [j["text"] for j in answer["journal"]] == [f"foreman.model = {wanted} ({host_name})"]
    saved = (surface.project / "chantier.yaml").read_text(encoding="utf-8")
    assert "foreman:" in saved and f"model: {wanted}" in saved
    assert _row(answer["view"], host_name, "foreman")["model"]["effective"]["id"] == wanted


def test_the_cards_hold_the_rule_and_no_start_foreman_row_names_a_model() -> None:
    cards = SKILL / "references"
    chief = (cards / "chief-of-staff.md").read_text(encoding="utf-8")
    concepts = (cards / "concepts.md").read_text(encoding="utf-8")
    for text in (chief, concepts):
        assert "outside" in text and "list" in text and "explicit yes" in text
        assert "effect on cost" in text and "grant of autonomy" in text
    assert "a model outside its role's list" in chief and "`brief foreman`" in chief
    assert "needs no question" in chief and "needs no question" in concepts
    ids = [m.id for known in MODELS.values() for m in known if m.id != "inherit"]  # not a model
    for host_name in HOSTS:
        (row,) = [r for r in load_rows(host_name) if r.capability == "start-foreman"]
        said = json.dumps(row.means)
        assert "`brief foreman`" in said, host_name
        assert not [i for i in ids if i in said] and not re.search("opus|sonnet|haiku", said)
