"""The `escalation` key of a role: set, defaulted, printed, recorded and refused."""

from __future__ import annotations

import json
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
from chantier.playbook.lines import escalate_line

SONNET = "sonnet (claude-sonnet-5-5, Claude Sonnet 5.5)"


def test_an_escalation_is_set_per_role_and_a_plain_default_takes_it_back(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    yaml = repo / "chantier.yaml"
    yaml.write_text(HEAD + A + "escalation: sonnet\n", encoding="utf-8")
    _, out, _ = chantier("playbook")
    assert f"coder: agent=chantier:coder model=(its file's) escalation={SONNET} [repository]" in out
    assert out[-2] == ESCALATE.replace(
        "coder opus (claude-opus-5-5, Claude Opus 5.5)", f"coder {SONNET}"
    )
    yaml.write_text(HEAD + A + "escalation: default\n", encoding="utf-8")
    _, out, _ = chantier("playbook")
    assert out[-2] == ESCALATE and not any("[repository]" in ln for ln in out)
    opus = "opus (claude-opus-5-5, Claude Opus 5.5)"
    assert f"coder: agent=chantier:coder model=(its file's) escalation={opus}" in out
    assert team(out) == []


def test_a_user_escalation_is_on_the_team_line_and_the_recorded_map_is_kept(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    yaml = repo / "chantier.yaml"
    yaml.write_text(HEAD + A + "escalation: sonnet\n", encoding="utf-8")
    ids = open_batch(repo, chantier, monkeypatch, "Escalation one", "Escalation two")
    held = record(repo)["escalation"]
    assert held["coder"] == {
        "id": "claude-sonnet-5-5",
        "name": "Claude Sonnet 5.5",
        "start": "sonnet",
        "mode": "named",
        "layer": "repository",
    }
    assert held["debugger"]["id"] == "claude-opus-5-5" and "layer" not in held["debugger"]
    _, took, _ = chantier("take", ids[0], "--epoch", 1)
    assert team(took) == [f"team: coder effort=medium escalation={SONNET} [repository]"]
    yaml.write_text(HEAD + A + "escalation: haiku\n", encoding="utf-8")  # the batch keeps its map
    _, out, _ = chantier("playbook", "--batch", record(repo)["id"])
    assert out[-2].startswith(f"escalate: coder {SONNET}; conflict-resolver opus")
    assert chantier("playbook")[1][-2].startswith("escalate: coder haiku")
    data = record(repo)
    del data["escalation"]  # a record from before the setting: the shipped defaults'
    write_record(repo, data)
    assert chantier("playbook", "--batch", record(repo)["id"])[1][-2] == ESCALATE


def test_open_records_the_shipped_escalation_with_no_user_file(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Escalation default")
    held = record(repo)["escalation"]
    assert sorted(held) == ["coder", "conflict-resolver", "debugger"]
    assert all(e["id"] == "claude-opus-5-5" and e["mode"] == "named" for e in held.values())
    assert "playbook" not in record(repo)


def test_escalation_lines_with_no_role_that_has_one() -> None:
    assert escalate_line({}) == "escalate: (none on this host)"
    assert escalation.escalation_map(None, None, "claude") == {}


def test_on_copilot_an_escalation_starts_generic_unless_the_role_has_the_users_agent(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "copilot")
    yaml = repo / "chantier.yaml"
    yaml.write_text(COPILOT_HEAD + A + "escalation: gpt-6.1-sol\n", encoding="utf-8")
    code, out, err = chantier("playbook", "--host", "copilot")
    sol = "gpt-6.1-sol (gpt-6.1-sol, GPT-6.1 Sol) (generic)"
    assert code == 0, err
    assert f"escalation={sol} [repository]" in next(ln for ln in out if ln.startswith("coder: "))
    assert out[-2].startswith(f"escalate: coder {sol}; conflict-resolver {OPUS_COPILOT}")
    yaml.write_text(COPILOT_HEAD + A + "agent: mine\n", encoding="utf-8")  # the shipped one is off
    code, out, err = chantier("playbook", "--host", "copilot")
    assert code == 0, err
    assert "coder: agent=mine [repository] model=(its file's)" in out
    assert out[-2] == "escalate: " + "; ".join(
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
    assert out[-2] == "escalate: (none on this host)"


TERRA = "gpt-6.1-terra (gpt-6.1-terra, GPT-6.1 Terra)"
SOL = "gpt-6.1-sol (gpt-6.1-sol, GPT-6.1 Sol)"
T3 = "openai/gpt-5 (openai/gpt-5, openai/gpt-5)"
FALLBACK_CELLS = [
    # (id, host, the host's keys in chantier.yaml, or None for the shipped defaults alone) ->
    # the `fallback:` line, printed right after `escalate:`
    ("claude shipped", "claude", None, "fallback: (none)"),
    ("claude one", "claude", "fallback: [sonnet]", f"fallback: {SONNET} [repository]"),
    ("claude two", "claude", "fallback: [sonnet, haiku]",
     f"fallback: {SONNET}, haiku (claude-haiku-5-5, Claude Haiku 5.5) [repository]"),
    ("copilot shipped", "copilot", None, "fallback: (none)"),
    ("copilot catalogue", "copilot", "fallback: [gpt-6.1-terra, gpt-6.1-sol]",
     f"fallback: {TERRA}, {SOL} [repository]"),
    ("copilot own agent", "copilot",
     "fallback: [gpt-6.1-terra]\n    roles:\n      coder:\n        agent: mine",
     f"fallback: {TERRA} [repository]; no fallback for coder: its own agent"),
    ("t3code shipped", "t3code", None, "fallback: (none)"),
    ("t3code open id", "t3code", "fallback: [openai/gpt-5]", f"fallback: {T3} [repository]"),
]  # fmt: skip


@pytest.mark.parametrize("cell", FALLBACK_CELLS, ids=[c[0] for c in FALLBACK_CELLS])
def test_the_fallback_line_per_host_with_the_shipped_defaults_or_a_list(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, cell: tuple[str, ...]
) -> None:
    _, name, keys, line = cell
    host(monkeypatch, name)
    if keys is not None:
        (repo / "chantier.yaml").write_text(f"hosts:\n  {name}:\n    {keys}\n", encoding="utf-8")
    code, out, err = chantier("playbook", *([] if name == "t3code" else ["--host", name]))
    assert code == 0, err
    assert out[-1] == line and out[-2].startswith("escalate: ")


def test_the_fallback_list_is_read_live_by_a_batch_and_never_recorded(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    yaml = repo / "chantier.yaml"
    yaml.write_text(HEAD + A + "skills: [jira]\n", encoding="utf-8")
    ids = open_batch(repo, chantier, monkeypatch, "Live list one", "Live list two")
    batch = record(repo)["id"]
    assert chantier("playbook", "--batch", batch)[1][-1] == "fallback: (none)"
    _, before, _ = chantier("take", ids[0], "--epoch", 1)
    yaml.write_text(
        HEAD + A + "skills: [jira]\n" + "    fallback: [sonnet]\n", encoding="utf-8"
    )  # added while the batch runs
    _, out, _ = chantier("playbook", "--batch", batch)
    assert out[-1] == f"fallback: {SONNET} [repository]"
    held = json.dumps(record(repo)).replace(json.dumps(str(repo))[1:-1], "")  # the run's path
    assert "fallback" not in held  # live: nothing of it in the record
    _, after, _ = chantier("take", ids[1], "--epoch", 1)
    assert team(after) == team(before) == ["team: coder effort=medium skills=jira [repository]"]
    assert not [ln for ln in before + after if "fallback:" in ln or "sonnet" in ln]
    yaml.write_text(HEAD + A + "skills: [jira]\n" + "    fallback: [sonnet, sonnet]\n", "utf-8")
    _, out, _ = chantier("playbook", "--batch", batch)
    assert out[-1] == (
        'fallback: not readable: chantier.yaml:6: hosts.claude.fallback: "sonnet" is listed '
        "twice (claude-sonnet-5-5)"
    )
    code, out, err = chantier("playbook")  # without --batch: one of the problems it refuses with
    assert code == EXIT_PRECONDITION and any("is listed twice" in ln for ln in [*out, err])


@pytest.mark.parametrize("user", ["", A + "escalation: gpt-6.1-sol\n"], ids=["shipped", "user"])
def test_a_generic_escalation_gives_the_contract_with_or_without_a_user_file(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, user: str
) -> None:
    host(monkeypatch, "copilot")
    if user:
        (repo / "chantier.yaml").write_text(COPILOT_HEAD + user, encoding="utf-8")
    code, _, err = chantier("open", str(prepared(repo, chantier, "Esc coder")), *FROM_AGENTS_MD)
    assert code == 0, err
    assert record(repo)["escalation"]["coder"]["mode"] == "generic"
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
