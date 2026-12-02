"""The spend of a batch recorded on T3 Code, read through T3 Code's store (every id made up)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, Chantier
from cost_world import call_usd, money
from t3_world import STEER_CALLS, TIED_CALLS, UNTIED_CALLS, T3World, t3_world

from chantier.core.errors import EXIT_EXTERNAL

PRICED = call_usd(300)


@pytest.fixture
def world(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> T3World:
    return t3_world(repo, chantier, monkeypatch, tmp_path)


def test_a_t3_batch_prices_its_claude_threads_and_names_the_untied_driver(world: T3World) -> None:
    code, out, err = world.run("cost")
    assert code == 0, err
    calls = STEER_CALLS + TIED_CALLS + UNTIED_CALLS
    assert out[0].startswith(f"batch-01: ${calls * PRICED:.3f} over {calls} model calls"), out
    code, out, err = world.run("cost", "--by", "cr")
    assert code == 0, err
    tied = next(line for line in out if line.startswith(f"{world.ids[0]}:"))
    assert tied.startswith(f"{world.ids[0]}: at least ${TIED_CALLS * PRICED:.3f}"), tied
    assert "unknown: agents not tied to a CR: may hold part of it" in tied
    untied = next(line for line in out if line.startswith("agents not tied to a CR:"))
    assert money(untied) == pytest.approx(UNTIED_CALLS * PRICED, abs=1e-3)
    code, out, err = world.run("cost", "--explain")
    assert code == 0, err
    assert "Not counted: compaction calls are not measured on this host" in out
    assert any(
        line.startswith("On T3 Code: only the threads of the Claude provider") for line in out
    )
    assert not any("thread-" in line or "uuid-" in line for line in out), out  # no id printed


def _gone(w: T3World) -> None:
    (w.projects.glob("*/uuid-tied.jsonl").__next__()).unlink()


def _antigravity(w: T3World) -> None:
    w.threads[2] = ("thread-tied", "antigravity", "native-tied")
    w.store()


def _not_stored(w: T3World) -> None:
    w.tasks = w.tasks[1:]
    w.store()


def _unpriced(w: T3World) -> None:
    w.transcript("uuid-tied", TIED_CALLS, model="claude-made-up-9")


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (_gone, "unknown: a Driver's thread: its Claude transcript is gone"),
        (_antigravity, "unknown: a Driver's thread: provider antigravity: no transcript"),
        (_not_stored, "unknown: a Driver's thread: not in T3 Code's store"),
        (_unpriced, f"{TIED_CALLS} calls of claude-made-up-9 not priced"),
    ],
)
def test_a_driver_thread_not_priced_makes_the_spend_a_floor_with_its_cause(
    world: T3World, change: Callable[[T3World], None], said: str
) -> None:
    change(world)
    code, out, err = world.run("cost")
    assert code == 0, err
    calls = STEER_CALLS + UNTIED_CALLS
    assert out[0].startswith(f"batch-01: at least ${calls * PRICED:.3f}"), out
    assert said in out[0], out
    hint = "claude-made-up-9 has no price: add it under prices: in chantier.yaml"
    assert any(line.startswith(hint) for line in out) == (change is _unpriced)
    if change is not _unpriced:
        code, out, err = world.run("cost", "--by", "cr")
        line = next(x for x in out if x.startswith(f"{world.ids[0]}:"))
        assert line.startswith(f"{world.ids[0]}: unknown ("), line


def _steer_gone(w: T3World) -> None:
    w.threads = w.threads[1:]
    w.store()


def _no_store(w: T3World) -> None:
    w.store()
    next(w.data.iterdir()).unlink()


def _no_column(w: T3World) -> None:
    w.store(drop="provider")


@pytest.mark.parametrize(
    ("change", "cause"),
    [
        (_steer_gone, "the Foreman's thread: not in T3 Code's store"),
        (_no_store, "T3 Code's store is not found"),
        (_no_column, "T3 Code's store is not as chantier reads it: no column provider in"),
    ],
)
def test_a_t3_batch_with_no_steering_read_refuses_with_its_cause(
    world: T3World, change: Callable[[T3World], None], cause: str
) -> None:
    change(world)
    code, _, err = world.run("cost")
    assert code == EXIT_EXTERNAL
    assert f"no priced calls in the Foreman transcripts: {cause}" in err, err


def _closed(w: T3World) -> dict[str, object]:
    for i, cr in enumerate(w.ids, 1):
        assert w.chantier("order", "drop", cr, "--note", "trash")[0] == 0
        assert w.chantier("cancel", cr, "--epoch", "1")[0] == 0
        assert w.chantier("order", "done", f"O-{i}", "--epoch", "1")[0] == 0
    code, out, err = w.chantier("pause", "--epoch", "1")
    assert code == 0, (out, err)
    code, out, err = w.chantier("close", "--yes")
    assert code == 0, (out, err)
    path = w.repo / ".agents" / "changes" / "5-archives" / "batches" / "batch-01.json"
    data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return data


def test_close_keeps_a_t3_receipt_or_a_null_with_its_cause(world: T3World) -> None:
    data = _closed(world)
    calls = STEER_CALLS + TIED_CALLS + UNTIED_CALLS
    assert data["cost_usd"] == pytest.approx(calls * PRICED, abs=1e-3)
    assert isinstance(data["cost_receipt"], dict)


def test_close_of_an_unread_t3_steering_thread_keeps_a_null_and_the_cause(
    world: T3World,
) -> None:
    _steer_gone(world)
    data = _closed(world)
    assert data["cost_usd"] is None
    assert data["cost_cause"] == "the Foreman's thread: not in T3 Code's store"
    receipt = data["cost_receipt"]
    assert isinstance(receipt, dict)
    assert receipt["unknown"] == ["the Foreman's thread: not in T3 Code's store"]


@pytest.mark.parametrize(
    ("relative", "gone"),
    [
        ("docs/hosts.md", "multi-provider transcript cost pricing"),
        ("skills/chantier/scripts/cli/src/chantier/playbook/lines.py", "not used on T3 Code yet"),
    ],
)
def test_the_old_t3_cost_words_are_gone(relative: str, gone: str) -> None:
    assert gone not in (PLUGIN_ROOT / relative).read_text(encoding="utf-8")
    skip = {"tests", ".venv", "node_modules"}
    for folder in (PLUGIN_ROOT / "skills", PLUGIN_ROOT / "docs"):
        for path in folder.rglob("*.*"):
            if path.suffix in {".py", ".md", ".json", ".yaml", ".yml"} and not skip & set(
                path.parts
            ):
                assert "not measured on T3 Code yet" not in path.read_text(encoding="utf-8"), path
