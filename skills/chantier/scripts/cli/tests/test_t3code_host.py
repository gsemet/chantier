"""Tests for T3 Code (`t3code`) host detection, preflight, playbook, brief, help, liveness,
costs, board Griller refusal, and skill installation."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import PLUGIN_ROOT, Chantier

from chantier.board import griller_host
from chantier.board.projects import Project
from chantier.commands.cost.sessions import chief_read, cost_rows
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.host_rows import load_rows
from chantier.playbook import edit, models
from chantier.plugin_files import detect_host, own_transcript, plugin_roles


def _clear_host_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "CHANTIER_HOST",
        "T3CODE_THREAD_ID",
        "CLAUDE_CODE_ENTRYPOINT",
        "CLAUDE_CODE_SESSION_ID",
        "COPILOT_CLI",
        "COPILOT_AGENT_SESSION_ID",
        "AI_AGENT",
    ):
        monkeypatch.delenv(var, raising=False)


def test_detect_host_precedence_and_transcript(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_host_env(monkeypatch)
    monkeypatch.setenv("T3CODE_THREAD_ID", "thread-123")
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "claude-desktop")
    monkeypatch.setenv("COPILOT_AGENT_SESSION_ID", "cop-1")
    assert detect_host() == "t3code"
    assert own_transcript("t3code") == "thread-123"
    # explicit CHANTIER_HOST overrides T3CODE_THREAD_ID
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    assert detect_host() == "claude"
    monkeypatch.setenv("CHANTIER_HOST", "t3code")
    assert detect_host() == "t3code"
    monkeypatch.setenv("CHANTIER_HOST", "unknown-host")
    with pytest.raises(ChantierError) as exc:
        detect_host()
    assert exc.value.code == EXIT_USAGE


def test_preflight_passes_on_t3code_direct_and_foreman(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_host_env(monkeypatch)
    monkeypatch.setenv("T3CODE_THREAD_ID", "thread-abc")
    for extra in ((), ("--direct",)):
        code, out, err = chantier("preflight", *extra)
        assert code == 0, (out, err)
        assert any("P1 ok   host is a T3 Code thread" in line for line in out)
        assert any("P4 ok" in line and "on t3code" in line for line in out)
    # CHANTIER_HOST=t3code without T3CODE_THREAD_ID fails P1
    monkeypatch.delenv("T3CODE_THREAD_ID")
    monkeypatch.setenv("CHANTIER_HOST", "t3code")
    code, out, _ = chantier("preflight", "--direct")
    assert code == EXIT_PRECONDITION
    assert any("P1 FAIL" in line and "T3CODE_THREAD_ID is empty" in line for line in out)


def test_t3code_open_models_and_playbook(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_host_env(monkeypatch)
    monkeypatch.setenv("T3CODE_THREAD_ID", "thread-abc")
    found, err = models.resolve("t3code", "inherit")
    assert found == models.INHERIT_MODEL and err is None
    found, err = models.resolve("t3code", "gemini-4-neon")
    assert found is not None and found.id == "gemini-4-neon" and err is None
    found, err = models.resolve("t3code", "claudeAgent/claude-opus-5-5")
    assert found is not None and found.id == "claudeAgent/claude-opus-5-5" and err is None
    for bad in ("", "   ", "1.2.3", "a/b/c", "/model", "provider/", "has space"):
        found, err = models.resolve("t3code", bad)
        assert found is None and err is not None, bad

    (repo / "chantier.yaml").write_text(
        "hosts:\n"
        "  t3code:\n"
        "    roles:\n"
        "      coder:\n"
        "        model: claudeAgent/claude-opus-5-5\n"
        "        escalation: antigravity/gemini-4-neon\n",
        encoding="utf-8",
    )
    code, out, err_out = chantier("playbook")
    assert code == 0, (out, err_out)
    assert any("coder" in line and "claudeAgent/claude-opus-5-5" in line for line in out)
    view = edit.config_view(Repo.find(repo))
    assert view["hosts"]["t3code"]["open_models"] is True
    assert len(view["hosts"]["t3code"]["roles"]) == len(plugin_roles("t3code"))


def test_t3code_brief_host_and_help(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_host_env(monkeypatch)
    monkeypatch.setenv("T3CODE_THREAD_ID", "thread-abc")
    code, out, err = chantier("brief", "chief-of-staff")
    assert code == 0, (out, err)
    brief_path = Path(out[-1].removeprefix("Read ").removesuffix(" whole, first."))
    text = brief_path.read_text(encoding="utf-8")
    assert "host: t3code" in text
    assert "=== host rows: t3code" in text
    assert "spec-writer prompt, first line:" in text

    code, out, err = chantier("host", "own-session-id")
    assert code == 0, (out, err)
    assert out[0] == "host: t3code (this session)"
    assert "(proved)" in out[1]
    assert len(load_rows("t3code")) == len(load_rows("claude"))

    code, out, err = chantier("help", "host-sessions", "--host", "t3code")
    assert code == 0, (out, err)
    assert any("t3_thread_launch" in line for line in out)


def test_t3code_open_take_and_driver_brief(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_host_env(monkeypatch)
    monkeypatch.setenv("T3CODE_THREAD_ID", "thread-abc")
    code, _, err = chantier("init")
    assert code == 0, err
    code, _, err = chantier("file", "Delete an item", "--slug", "delete-item")
    assert code == 0, err
    code, _, err = chantier("triage", "1-inbox/delete-item", "--ready")
    assert code == 0, err
    code, out, err = chantier(
        "open", "3-ready/delete-item", "--direct", "--slots", "1", "--default-branch", "main"
    )
    assert code == 0, (out, err)
    assert "opened batch-01 on t3code" in out[0]
    code, _, err = chantier("foreman", "set", "thread-abc", "--epoch", "1")
    assert code == 0, err
    code, out, err = chantier("take", "CR-101", "--epoch", "1")
    assert code == 0, (out, err)
    assert any("brief cr-driver CR-101" in line for line in out)
    code, out, err = chantier("brief", "cr-driver", "CR-101", "--lease", "1")
    assert code == 0, (out, err)
    assert any("chantier cr-driver for CR-101" in line for line in out)
    brief_path = Path(out[-1].removeprefix("Read ").removesuffix(" whole, first."))
    assert "=== host rows: t3code" in brief_path.read_text(encoding="utf-8")
    # pause and close work cleanly on t3code without a false $0.00
    code, _, err = chantier("order", "drop", "CR-101", "--note", "trash")
    assert code == 0, err
    code, _, err = chantier("cancel", "CR-101", "--epoch", "1")
    assert code == 0, err
    code, _, err = chantier("order", "done", "O-1", "--epoch", "1")
    assert code == 0, err
    code, _, err = chantier("pause", "--epoch", "1")
    assert code == 0, err
    code, out, err = chantier("close")
    assert code == 0, (out, err)
    assert any("Spent: not measured on T3 Code yet" in line for line in out)
    code, out, err = chantier("close", "--yes")
    assert code == 0, (out, err)
    assert out[0].startswith("closed batch-01:")
    closed = json.loads(
        (repo / ".agents" / "changes" / "5-archives" / "batches" / "batch-01.json").read_text(
            encoding="utf-8"
        )
    )
    assert closed["cost_usd"] is None
    assert closed["cost_cause"] == "not measured on T3 Code yet"


def test_t3code_costs_and_board_griller_refuse_cleanly(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Add T3 Code")
    data = record(repo)
    data["host"] = "t3code"
    write_record(repo, data)
    r = Repo.find(repo)
    batch_rec = BatchRecord.model_validate(data)
    assert chief_read(r, batch_rec) == "not measured on this host"
    with pytest.raises(ChantierError) as exc:
        cost_rows(r, batch_rec, "t3code", ["thread-abc"])
    assert exc.value.code == EXIT_PRECONDITION
    assert "T3 Code" in str(exc.value)

    _clear_host_env(monkeypatch)
    monkeypatch.setenv("T3CODE_THREAD_ID", "thread-abc")
    proj = Project(id="p", repo=r)
    avail = griller_host.availability(proj)
    assert avail["available"] is False
    assert avail["host"] == "t3code"
    assert avail["reason"] == griller_host.NOT_PROVED_T3CODE


def test_install_t3code_skills_script(tmp_path: Path) -> None:
    path = PLUGIN_ROOT / "scripts" / "install_t3code_skills.py"
    spec = importlib.util.spec_from_file_location("install_t3code_skills", path)
    assert spec and spec.loader
    mod: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    dest = tmp_path / "skills"
    lines = mod.install_skills(dest, source_root=PLUGIN_ROOT)
    assert len(lines) == len(mod.SKILLS)
    for name in mod.SKILLS:
        link = dest / name
        assert link.is_symlink()
        assert link.resolve() == (PLUGIN_ROOT / "skills" / name).resolve()
    removed = mod.install_skills(dest, source_root=PLUGIN_ROOT, uninstall=True)
    assert all(line.startswith("removed ") for line in removed)
    assert all(not (dest / name).exists() for name in mod.SKILLS)
