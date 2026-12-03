"""The spend of a batch recorded on T3 Code, read through T3 Code's store (every id made up)."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, nullcontext
from pathlib import Path

import pytest
from batch_helpers import record, write_record
from conftest import PLUGIN_ROOT, Chantier
from cost_world import call_usd, money, msg, slug
from t3_world import CHIEF, STEER, STEER_CALLS, TIED_CALLS, UNTIED_CALLS, T3World, t3_world

from chantier.core.errors import EXIT_BUDGET, EXIT_EXTERNAL, EXIT_PRECONDITION
from chantier.costs import t3code
from chantier.costs.t3code import STORE_FILE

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


def _calls(w: T3World, session: str, *at: str) -> None:
    """A Claude transcript of one call at each time."""
    text = "".join(msg(f"{session}-{i}", 300, timestamp=t) for i, t in enumerate(at))
    (w.projects / slug(w.repo) / f"{session}.jsonl").write_text(text, encoding="utf-8")


def _one_session(w: T3World, claims: Sequence[tuple[str, str | None]], chiefs: list[str]) -> None:
    """Two steering threads that T3 Code resumes on the one Claude session `uuid-steer`."""
    w.threads.append(("thread-steer-2", "claudeAgent", "uuid-steer"))
    w.store()
    d = record(w.repo)
    d["foreman_transcripts"] = [t for t, _ in claims]
    d["foreman_claims"] = [{"transcript": t, "since": s} for t, s in claims]
    write_record(w.repo, {**d, "chief_transcripts": chiefs or d["chief_transcripts"]})


def test_two_foreman_threads_on_one_claude_session_price_it_once(world: T3World) -> None:
    """Both windows open at the batch's opening (a Foreman's first stint): they overlap, and the
    transcript is priced once, as one thread would price it."""
    early, late = "2998-01-01T00:00:00Z", "2998-12-01T00:00:00Z"
    _calls(world, "uuid-steer", early, early, early, late, late)
    single = world.run("cost")
    assert single[0] == 0, single
    _one_session(world, [("thread-steer-2", None), (STEER, "2998-06-01T00:00:00Z")], [])
    code, out, err = world.run("cost")
    assert code == 0, err
    assert out[0] == single[1][0], (out, single)
    foreman = next(x for x in out if x.startswith("Foreman: "))
    assert money(foreman) == pytest.approx(5 * PRICED, abs=1e-3) and "(5 calls" in foreman


def test_two_chief_threads_on_one_claude_session_count_both_windows_once(world: T3World) -> None:
    """A direct batch whose Chief of Staff claimed twice, from two threads on one Claude session,
    with another session's claim between: the calls of both windows count, once each; the gap's
    and the earlier calls do not; the whole session is priced once."""
    t = [f"2998-0{m}-01T00:00:00Z" for m in range(1, 8)]
    _calls(world, "uuid-steer", t[0], t[2], t[2], t[2], t[4], t[4], t[6], t[6], t[6], t[6])
    _calls(world, "uuid-chief", t[4])
    claims = [(STEER, t[1]), (CHIEF, t[3]), ("thread-steer-2", t[5])]
    _one_session(world, claims, [STEER, CHIEF, "thread-steer-2"])
    code, out, err = world.run("cost")
    assert code == 0, err
    calls = 3 + 4 + 1 + TIED_CALLS  # both windows, the other claim's session, the tied Driver
    assert out[0].startswith(f"batch-01: ${calls * PRICED:.3f} over {calls} model calls"), out
    code, out, err = world.run("cost", "--explain")
    whole = next(x for x in out if x.startswith("Chief of Staff, whole session: "))
    assert money(whole) == pytest.approx((10 + 1) * PRICED, abs=0.006), whole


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


def test_a_cr_whose_only_driver_is_untied_is_unknown_with_its_cause(world: T3World) -> None:
    code, out, err = world.run("cost", "--by", "cr")
    assert code == 0, err
    line = next(x for x in out if x.startswith(f"{world.ids[1]}:"))
    assert line.startswith(f"{world.ids[1]}: unknown ("), line
    assert "agents not tied to a CR: may hold all of it" in line and "$0.00" not in line, line
    code, out, err = world.run("cost", "--summary")
    most = next(x for x in out if x.startswith("Most: "))
    assert f"{world.ids[1]} unknown" in most and "$0.00" not in most, most
    world.run("status", "--refresh")
    crs = {c["id"]: c for c in record(world.repo)["crs"]}
    assert crs[world.ids[1]]["cost_usd"] is None
    assert crs[world.ids[0]]["cost_usd"] == pytest.approx(TIED_CALLS * PRICED, abs=1e-3)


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


@contextmanager
def _locked(w: T3World) -> Iterator[None]:
    """T3 Code writing: another connection holds the store's exclusive write lock."""
    db = sqlite3.connect(w.data / STORE_FILE, isolation_level=None)
    db.execute("BEGIN EXCLUSIVE")
    try:
        yield
    finally:
        db.rollback()
        db.close()


def _junk(w: T3World) -> None:
    (w.data / STORE_FILE).write_bytes(b"not a database, made up" * 64)


SPENT = (STEER_CALLS + TIED_CALLS + UNTIED_CALLS) * PRICED
STORED = 0.01  # a figure recorded before the store became unreadable


def _budget(w: T3World, budget: float, spent: float | None = None) -> None:
    d = record(w.repo)
    d["crs"] = [{k: v for k, v in c.items() if k != "lease"} for c in d["crs"]]  # no lease yet
    write_record(w.repo, {**d, "budget_usd": budget, "spent_usd": spent, "spent_at": None})


def _round(w: T3World) -> tuple[int, list[str], str]:
    return w.run("round", w.ids[0], "--note", "round 1")


@pytest.mark.parametrize(("budget", "refused"), [(SPENT / 2, True), (SPENT * 10, False)])
def test_status_refresh_records_the_t3_spend_and_the_budget_check_reads_it(
    world: T3World, budget: float, refused: bool
) -> None:
    _budget(world, budget)
    code, out, err = world.run("status", "--refresh")
    assert code == 0, (out, err)
    assert record(world.repo)["spent_usd"] == pytest.approx(SPENT, abs=1e-3)
    code, out, err = _round(world)
    assert (code == EXIT_BUDGET) is refused, (code, out, err)
    assert not any(line.startswith("spend not refreshed") for line in out), out


@pytest.mark.parametrize(
    ("change", "cause"),
    [
        (_no_store, "T3 Code's store is not found"),
        (_junk, "T3 Code's store cannot be read: DatabaseError:"),
        (None, "T3 Code's store is locked"),
    ],
)
def test_an_unreadable_t3_store_checks_the_budget_on_the_last_recorded_figure(
    world: T3World,
    monkeypatch: pytest.MonkeyPatch,
    change: Callable[[T3World], None] | None,
    cause: str,
) -> None:
    _budget(world, SPENT * 10, STORED)
    monkeypatch.setattr(t3code, "LOCK_WAIT", 0.05)  # the locked case waits this, not 2 s
    if change is not None:
        change(world)
    with _locked(world) if change is None else nullcontext():
        code, out, err = world.run("status", "--refresh")
        assert code == EXIT_EXTERNAL, (out, err)
        said = f"spend not updated: no priced calls in the Foreman transcripts: {cause}"
        assert any(line.startswith(said) for line in out), out
        code, out, err = _round(world)
    assert code == 0, (out, err)
    head = f"spend not refreshed: no priced calls in the Foreman transcripts: {cause}"
    line = next(x for x in out if x.startswith("spend not refreshed: "))
    assert line.startswith(head) and line.endswith("; budget checked on $0.01 (age unknown)"), line
    assert record(world.repo)["spent_usd"] == STORED


def _paused(w: T3World) -> None:
    for i, cr in enumerate(w.ids, 1):
        assert w.chantier("order", "drop", cr, "--note", "trash")[0] == 0
        assert w.chantier("cancel", cr, "--epoch", "1")[0] == 0
        assert w.chantier("order", "done", f"O-{i}", "--epoch", "1")[0] == 0
    code, out, err = w.chantier("pause", "--epoch", "1")
    assert code == 0, (out, err)


def _archived(w: T3World) -> tuple[dict[str, object], str]:
    path = w.repo / ".agents" / "changes" / "5-archives" / "batches" / "batch-01.json"
    data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return data, path.with_suffix(".md").read_text(encoding="utf-8")


def _closed(w: T3World) -> dict[str, object]:
    _paused(w)
    code, out, err = w.chantier("close", "--yes")
    assert code == 0, (out, err)
    return _archived(w)[0]


def _files(w: T3World) -> dict[str, bytes]:
    """Every file of the planning folder, to show that a refusal touched none."""
    root = w.repo / ".agents" / "changes"
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_close_keeps_a_t3_receipt_or_a_null_with_its_cause(world: T3World) -> None:
    data = _closed(world)
    calls = STEER_CALLS + TIED_CALLS + UNTIED_CALLS
    assert data["cost_usd"] == pytest.approx(calls * PRICED, abs=1e-3)
    assert isinstance(data["cost_receipt"], dict)
    assert "closed_unpriced" not in data


def _other_provider(w: T3World) -> None:
    w.threads[0] = (STEER, "codex", "native-steer")
    w.store()


UNPRICED_WAY = (
    "Only on the user's yes, close it with its cost unknown: `chantier close --unpriced` shows "
    "what goes, then `chantier close --unpriced --yes`."
)


@pytest.mark.parametrize(
    ("change", "cause"),
    [
        (_steer_gone, "the Foreman's thread: not in T3 Code's store"),
        (_other_provider, "the Foreman's thread: provider codex: no transcript chantier reads"),
    ],
)
def test_close_refuses_an_unread_t3_steering_thread_and_unpriced_closes_it_unknown(
    world: T3World, change: Callable[[T3World], None], cause: str
) -> None:
    change(world)
    _paused(world)
    before = _files(world)
    for args in (("close",), ("close", "--yes")):
        code, _, err = world.chantier(*args)
        assert code == EXIT_PRECONDITION, err
        assert cause in err and "Nothing was deleted." in err, err
        assert "run `chantier close` again" in err and UNPRICED_WAY in err, err
    assert _files(world) == before
    code, out, err = world.chantier("close", "--unpriced")
    assert code == 0, err
    assert f"Spent: unknown: {cause}" in out
    assert out[-1] == "ask the user, then `chantier close --unpriced --yes`", out
    assert _files(world) == before
    code, out, err = world.chantier("close", "--unpriced", "--yes")
    assert code == 0, err
    line = f"Closed with its final cost unknown, on the user's word: {cause}"
    assert out[-1] == line, out
    data, text = _archived(world)
    assert data["cost_usd"] is None and data["cost_cause"] == cause
    unpriced = data["closed_unpriced"]
    assert isinstance(unpriced, dict) and unpriced["cause"] == cause and unpriced["declared"]
    receipt = data["cost_receipt"]
    assert isinstance(receipt, dict) and receipt["unknown"] == [cause]
    assert f"- {line}" in text and "$0.00" not in text.split("Chief of Staff")[0]


def _stack_agent(w: T3World) -> None:
    write_record(w.repo, {**record(w.repo), "stack_agent": "agent-stack-made-up"})


@pytest.mark.parametrize(
    ("change", "refused"),
    [
        (None, "with --unpriced: the flag covers only a batch whose final cost cannot be priced"),
        (_unpriced, "with --unpriced: the flag covers only a batch whose final cost cannot be"),
        (_stack_agent, "something still runs: stack agent agent-stack-made-up is recorded"),
    ],
)
def test_unpriced_passes_only_the_pricing_refusal(
    world: T3World, change: Callable[[T3World], None] | None, refused: str
) -> None:
    if change is _stack_agent:
        _steer_gone(world)  # unpriceable, and an agent still recorded as running
    elif change is not None:
        change(world)  # `_unpriced`: a floor is a priced cost
    _paused(world)
    if change is _stack_agent:
        _stack_agent(world)
    before = _files(world)
    for args in (("close", "--unpriced"), ("close", "--unpriced", "--yes")):
        code, _, err = world.chantier(*args)
        assert code == EXIT_PRECONDITION and refused in err, err
    assert _files(world) == before
    if change is not _stack_agent:
        assert world.chantier("close", "--yes")[0] == 0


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
