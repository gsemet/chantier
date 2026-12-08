"""The `escalation` key of a role: set, defaulted, printed, read at each start and refused."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from batch_helpers import FROM_AGENTS_MD, host, open_batch, prepared, record, write_record
from conftest import PLUGIN_ROOT, Chantier
from test_driver_prompt import brief_facts
from test_playbook_config import (
    COPILOT_HEAD,
    ESCALATE,
    HEAD,
    OPUS_COPILOT,
    REFUSAL,
    A,
    team,
)

from chantier.core.errors import EXIT_PRECONDITION
from chantier.playbook import escalation
from chantier.playbook.lines import View, escalate_line
from chantier.playbook.lists import Starts

SONNET = "sonnet (claude-sonnet-5-5, Claude Sonnet 5.5)"
HAIKU = "haiku (claude-haiku-5-5, Claude Haiku 5.5)"
OPUS = "opus (claude-opus-5-5, Claude Opus 5.5)"
CODER = f"coder: agent=chantier:coder model={SONNET} escalation="


def test_an_escalation_is_set_per_role_and_a_plain_default_takes_it_back(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    yaml = repo / "chantier.yaml"
    yaml.write_text(HEAD + A + "escalation: [sonnet, haiku]\n", encoding="utf-8")
    _, out, _ = chantier("playbook")
    assert f"{CODER}{SONNET} next={HAIKU} [repository]" in out
    assert out[-1] == ESCALATE.replace(f"coder {OPUS}", f"coder {SONNET}")
    yaml.write_text(HEAD + A + "escalation: default\n", encoding="utf-8")
    _, out, _ = chantier("playbook")
    assert out[-1] == ESCALATE and not any("[repository]" in ln for ln in out)
    assert f"{CODER}{OPUS}" in out
    assert team(out) == []


def test_an_escalation_is_read_at_each_start_and_an_old_records_models_are_not_used(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    yaml = repo / "chantier.yaml"
    yaml.write_text(HEAD + A + "escalation: sonnet\n", encoding="utf-8")
    ids = open_batch(repo, chantier, monkeypatch, "Escalation one", "Escalation two")
    held = record(repo)
    assert not held.get("escalation") and not held.get("effort")
    _, took, _ = chantier("take", ids[0], "--epoch", 1)
    assert team(took) == []
    yaml.write_text(HEAD + A + "escalation: haiku\n", encoding="utf-8")  # changed after `open`
    shown = ("playbook", "--batch", held["id"])
    assert chantier(*shown)[1][-1].startswith(f"escalate: coder {HAIKU}; ")
    assert f"escalation: {HAIKU}" in chantier("brief", "coder", ids[0])[1]
    yaml.unlink()
    opus = {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "start": "opus"}
    old = record(repo)  # a record from before the lists: models, escalation and effort frozen
    old["escalation"] = {"coder": {**opus, "mode": "named", "layer": "repository"}}
    old["effort"] = {"coder": {"value": "high", "layer": "repository"}}
    old["playbook"] = {
        "files": ["chantier.yaml"],
        "roles": {"coder": {"model": opus, "effort": "high", "start": "named"}},
        "layers": {"roles": {"coder": {"model": "repository", "effort": "repository"}}},
    }
    write_record(repo, old)
    code, out, err = chantier(*shown)
    assert code == 0 and f"{CODER}{OPUS}" in out, err
    _, took, _ = chantier("take", ids[1], "--epoch", 1)
    assert team(took) == []
    printed = chantier("brief", "coder", ids[1])[1]
    assert f"model: {SONNET}" in printed and "effort: medium" in printed


def test_escalation_lines_with_no_role_that_has_one() -> None:
    assert escalate_line(View(Starts())) == "escalate: (none on this host)"
    assert escalation.escalation_map(None, None, "claude") == {}


def test_on_copilot_an_escalation_starts_generic_unless_the_role_has_the_users_agent(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "copilot")
    yaml = repo / "chantier.yaml"
    yaml.write_text(COPILOT_HEAD + A + "escalation: [gpt-6.1-sol, gpt-6.1-terra]\n", "utf-8")
    code, out, err = chantier("playbook", "--host", "copilot")
    sol = "gpt-6.1-sol (gpt-6.1-sol, GPT-6.1 Sol)"  # the agent file's model: a named start
    terra = "gpt-6.1-terra (gpt-6.1-terra, GPT-6.1 Terra) (generic)"
    assert code == 0, err
    assert f"escalation={sol} next={terra} [repository]" in next(
        ln for ln in out if ln.startswith("coder: ")
    )
    assert out[-1].startswith(f"escalate: coder {sol}; conflict-resolver {OPUS_COPILOT}")
    yaml.write_text(COPILOT_HEAD + A + "agent: mine\n", encoding="utf-8")  # the shipped one is off
    code, out, err = chantier("playbook", "--host", "copilot")
    assert code == 0, err
    assert "coder: agent=mine [repository] model=(its file's)" in out
    assert out[-1] == "escalate: " + "; ".join(
        f"{role} {OPUS_COPILOT}" for role in ("conflict-resolver", "debugger")
    )
    yaml.write_text(
        COPILOT_HEAD + A + "agent: mine\n" + A + "escalation: gpt-6.1-sol\n", encoding="utf-8"
    )
    code, out, err = chantier("playbook", "--host", "copilot")
    refusal = REFUSAL.replace('remove "model"', 'remove "escalation"')
    assert code == EXIT_PRECONDITION and any(
        ln.startswith("chantier.yaml:6:") and refusal in ln for ln in out + err.splitlines()
    )


def test_defaults_that_carry_no_escalation_print_none_on_this_host(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    plugin = tmp_path / "plugin"
    shutil.copytree(PLUGIN_ROOT / "agents", plugin / "agents")
    shutil.copytree(PLUGIN_ROOT / "com.github.copilot", plugin / "com.github.copilot")
    (plugin / "config").mkdir()
    lines = (PLUGIN_ROOT / "config" / "chantier.defaults.yml").read_text(encoding="utf-8")
    kept = [ln for ln in lines.splitlines() if not ln.lstrip().startswith("escalation:")]
    (plugin / "config" / "chantier.defaults.yml").write_text("\n".join(kept), encoding="utf-8")
    monkeypatch.setenv("CHANTIER_PLUGIN_ROOT", str(plugin))
    host(monkeypatch)
    code, out, err = chantier("playbook")
    assert code == 0, err
    assert out[-1] == "escalate: (none on this host)"


@pytest.mark.parametrize("user", ["", A + "escalation: gpt-6.1-terra\n"], ids=["shipped", "user"])
def test_a_generic_escalation_gives_the_contract_with_or_without_a_user_file(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, user: str
) -> None:
    host(monkeypatch, "copilot")
    if user:
        (repo / "chantier.yaml").write_text(COPILOT_HEAD + user, encoding="utf-8")
    code, _, err = chantier("open", str(prepared(repo, chantier, "Esc coder")), *FROM_AGENTS_MD)
    assert code == 0, err
    assert ("playbook" in record(repo)) == bool(user)
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    crid = record(repo)["crs"][0]["id"]
    heading = (
        "coder contract (a generic agent: copy it unchanged, without the two leading spaces, "
        "after the opening lines):"
    )
    for args in (("take", crid, "--epoch", 1), ("round", crid), ("handoff", crid)):
        code, out, err = chantier(*args)
        assert code == 0, err
        assert not [ln for ln in out if "coder contract (a generic" in ln], args
    _, short, _ = chantier("brief", "coder", crid)
    assert [ln for ln in brief_facts(short) if "coder contract (a generic" in ln] == [heading]
    (line,) = [ln for ln in short if ln.startswith("escalation: ")]
    assert line.endswith("(generic)")
