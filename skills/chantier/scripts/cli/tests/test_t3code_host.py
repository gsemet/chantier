"""Tests for T3 Code (`t3code`) host detection, preflight, playbook, brief, help, liveness,
costs, board Griller refusal, and skill installation."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import PLUGIN_ROOT, Chantier
from t3_world import STEER, t3_world, write_store
from test_playbook_timing import _timing

from chantier.board import griller_host
from chantier.board.projects import Project
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.costs.t3code import STORE_FILE, T3Store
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
    assert len(view["hosts"]["t3code"]["roles"]) == len(plugin_roles("t3code")) + 1  # foreman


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
    # pause and close work cleanly on t3code without a false $0.00: no T3 Code store here
    monkeypatch.setenv("CHANTIER_T3CODE_DATA", str(repo / "no-t3-store"))
    for step in (
        ("foreman", "transcript", "thread-abc", "--epoch", "1"),
        ("order", "drop", "CR-101", "--note", "trash"),
        ("cancel", "CR-101", "--epoch", "1"),
        ("order", "done", "O-1", "--epoch", "1"),
        ("pause", "--epoch", "1"),
    ):
        code, _, err = chantier(*step)
        assert code == 0, (step, err)
    _close_unread_t3_batch(repo, chantier)


def _close_unread_t3_batch(repo: Path, chantier: Chantier) -> None:
    """A T3 batch whose store is gone: refused, then closed only with `--unpriced`."""
    store_gone = "T3 Code's store is not found"
    for args in (("close",), ("close", "--yes")):  # never closed on an unknown cost unasked
        code, out, err = chantier(*args)
        assert code == EXIT_PRECONDITION and store_gone in err and "--unpriced" in err, (out, err)
    code, out, err = chantier("close", "--unpriced")
    assert code == 0 and any(x.startswith(f"Spent: unknown: {store_gone}") for x in out), out
    code, out, err = chantier("close", "--unpriced", "--yes")
    assert code == 0, (out, err)
    assert out[0].startswith("closed batch-01:")
    closed = json.loads(
        (repo / ".agents" / "changes" / "5-archives" / "batches" / "batch-01.json").read_text(
            encoding="utf-8"
        )
    )
    assert closed["cost_usd"] is None
    assert str(closed["cost_cause"]).startswith(store_gone)
    assert str(closed["closed_unpriced"]["cause"]).startswith(store_gone)


def test_the_shipped_foreman_card_and_t3_row_ask_for_the_whole_thread_id() -> None:
    """Read from the checkout under test: no `<uuid>` asked of a T3 Code Foreman, and the row
    says the id is given exactly as `$T3CODE_THREAD_ID` prints it."""
    card = (PLUGIN_ROOT / "skills/chantier/references/foreman.md").read_text(encoding="utf-8")
    assert "foreman transcript <uuid>" not in card
    (row,) = [r for r in load_rows("t3code") if r.capability == "own-session-id"]
    means = " ".join(row.means)
    assert "`$T3CODE_THREAD_ID` exactly as printed" in means
    for words in ("any prefix such as `mcp:` kept", "never shortened", "never added to"):
        assert words in means, means


def _store(tmp_path: Path, threads: list[tuple[str, str]]) -> T3Store:
    write_store(tmp_path, [(t, "claudeAgent", n) for t, n in threads], [])
    return T3Store(sqlite3.connect(tmp_path / STORE_FILE))


@pytest.mark.parametrize(
    ("threads", "found"),
    [
        ([("mcp:thread-made-up", "uuid-a")], "uuid-a"),  # the bare id recorded, `mcp:` stored
        ([("thread-made-up", "uuid-a"), ("mcp:thread-made-up", "uuid-b")], "uuid-a"),  # exact wins
        ([("t3-other", "thread-made-up"), ("mcp:thread-made-up", "uuid-b")], "thread-made-up"),
        ([("mcp:launch:thread-made-up", "uuid-a")], None),  # another prefix: no match
        ([("acp:thread-made-up", "uuid-a")], None),
        ([("mcp:thread-made-up-2", "uuid-a"), ("xthread-made-up", "uuid-b")], None),  # look-alikes
    ],
)
def test_the_t3_lookup_adds_only_the_mcp_prefix_by_exact_match(
    tmp_path: Path, threads: list[tuple[str, str]], found: str | None
) -> None:
    store = _store(tmp_path, threads)
    parts = store.parts("thread-made-up")
    assert [p.session for p in parts][:1] == ([found] if found else [])
    store.db.close()


def test_an_id_already_prefixed_never_gets_a_second_mcp_prefix(tmp_path: Path) -> None:
    """`mcp:thread-made-up` is not stored, `mcp:mcp:thread-made-up` is: the recorded id, already
    prefixed, finds nothing, where a second `mcp:` would have found that thread."""
    store = _store(tmp_path, [("mcp:mcp:thread-made-up", "uuid-a")])
    assert store.parts("mcp:thread-made-up") == []
    assert store.thread_of("mcp:thread-made-up") is None
    assert [p.session for p in store.parts("mcp:mcp:thread-made-up")] == ["uuid-a"]  # it is there
    store.db.close()


@pytest.mark.parametrize("stored", [f"mcp:{STEER}", f"mcp:launch:{STEER}", f"{STEER}-2"])
def test_a_bare_recorded_steering_id_prices_its_mcp_thread_and_its_tasks(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, stored: str
) -> None:
    w = t3_world(repo, chantier, monkeypatch, tmp_path)
    code, whole, err = w.run("cost")
    assert code == 0, err
    w.threads = [(stored if t == STEER else t, p, n) for t, p, n in w.threads]
    w.tasks = [(a, stored if t == STEER else t, c, title) for a, t, c, title in w.tasks]
    w.store()
    code, out, err = w.run("cost")
    if stored == f"mcp:{STEER}":
        assert code == 0 and out[0] == whole[0], (out, err)  # the tasks it started counted too
    else:
        assert code == EXIT_EXTERNAL and "the Foreman's thread: not in T3 Code's store" in err


def test_t3code_board_griller_refuses_cleanly(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Add T3 Code")
    data = record(repo)
    data["host"] = "t3code"
    write_record(repo, data)
    r = Repo.find(repo)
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


@pytest.mark.parametrize(("host", "wake"), [("t3code", 1800), ("claude", 3300), ("copilot", 240)])
def test_the_shipped_wake_agrees_with_the_t3code_row_and_card(host: str, wake: int) -> None:
    """The shipped default, read through the playbook's loader with no project file; on T3 Code the
    host row `steering-wake-bound` and the heartbeat card name the same 30 minutes."""
    resolved = _timing([])[host]
    assert resolved["general"]["steering_wake"]["value"] == wake
    if host != "copilot":
        assert resolved["columns"]["session"]["steering_wake"]["value"] == wake
    if host == "t3code":
        (row,) = [r for r in load_rows("t3code") if r.capability == "steering-wake-bound"]
        assert "default for `t3code` is `30m`." in " ".join(row.means)
        card = PLUGIN_ROOT / "skills/chantier/references/topics/host-heartbeat-t3code.md"
        assert "`30m` by default" in card.read_text(encoding="utf-8")
