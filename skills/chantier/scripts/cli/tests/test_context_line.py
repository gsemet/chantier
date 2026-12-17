"""The Drivers' `context:` line (CR-548): the limits a take records, the window each Driver
compacts at, `maximum reached`, and the commands that print the line."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import Chantier

from chantier.commands import context_size
from chantier.core.records import BatchRecord, CrEntry, OrderRecord
from chantier.core.repo import Repo

SHIPPED = {"autocompact": 300000, "maximum": 400000, "layer": "defaults"}
LIMITS = "autocompact 300000 (Claude Code compacts), maximum 400000"


def _record(host: str, unit: str, limits: dict[str, Any] | None, own: bool = False) -> BatchRecord:
    """A batch whose agent `a1` drives `unit` (a CR, a release CR, the stack or a QA order)."""
    d = BatchRecord(id="batch-01", host=host, foreman_transcript="uuid-f")
    holder: Any
    if unit in ("cr", "release"):
        holder = CrEntry(id="CR-1", agent="a1", kind="release" if unit == "release" else "change")
        d.crs = [holder]
    elif unit == "stack":
        d.stack_agent, holder = "a1", d
    else:
        holder = OrderRecord(id="O-1", kind="qa", agent="a1")
        d.orders = [holder]
    if limits is not None:
        holder.context_limits = limits
    if own:  # the user's own agent runs the CR Driver: its own file carries the window
        d.playbook = {"roles": {"cr-driver": {"agent": "mine"}}}
    return d


OWN = {"autocompact": 250000, "maximum": 400000, "layer": "defaults"}
PAST = 1000


@pytest.mark.parametrize(
    ("unit", "limits", "tokens", "tail"),
    [
        ("cr", SHIPPED, PAST, LIMITS),
        ("release", SHIPPED, PAST, LIMITS),
        ("stack", SHIPPED, PAST, LIMITS),
        ("qa", SHIPPED, PAST, LIMITS),
        (
            "cr",
            {"autocompact": 300000, "maximum": 900, "layer": "repository"},
            PAST,
            "autocompact 300000 (Claude Code compacts), maximum 900 [repository]; maximum reached",
        ),
        ("cr", SHIPPED, 400000, LIMITS),  # at the maximum, not past it
        (
            "cr",
            OWN,
            PAST,
            "autocompact 300000 (Claude Code compacts) (setting 250000 does not reach this "
            "agent), maximum 400000",
        ),
        ("own", OWN, PAST, "autocompact 250000 (Claude Code compacts), maximum 400000"),
        ("cr", None, PAST, f"{LIMITS} (current settings)"),
    ],
)
def test_the_line_carries_the_limits_of_the_take(
    monkeypatch: pytest.MonkeyPatch,
    unit: str,
    limits: dict[str, Any] | None,
    tokens: int,
    tail: str,
) -> None:
    """On Claude Code; `own`: the user's own agent runs the CR Driver."""
    from chantier.costs import sessions  # noqa: PLC0415

    monkeypatch.setattr(sessions, "agent_context", lambda *_: tokens)
    monkeypatch.setattr(context_size, "current_limits", lambda _repo: dict(SHIPPED))
    repo = cast(Repo, SimpleNamespace(session_root=Path()))
    d = _record("claude", "cr" if unit == "own" else unit, limits, own=unit == "own")
    assert (
        context_size.context_line(repo, d, "a1") == f"context: {tokens} tokens (agent a1); {tail}"
    )


@pytest.mark.parametrize(
    ("host", "agent", "head", "tail"),
    [
        (
            "copilot",
            "a1",
            "not measured (Copilot gives no per-agent record)",
            "autocompact 300000 (Copilot compacts), maximum 400000",
        ),
        (
            "t3code",
            "a1",
            "not measured (T3 Code gives no per-agent record)",
            "autocompact 300000 (T3 Code compacts), maximum 400000",
        ),
        (  # an agent no unit records: the current settings
            "claude",
            "a2",
            "not measured (no transcript found for agent a2)",
            f"{LIMITS} (current settings)",
        ),
        ("claude", None, "not measured (no agent recorded)", f"{LIMITS} (current settings)"),
    ],
)
def test_a_line_not_measured_carries_the_limits_too(
    monkeypatch: pytest.MonkeyPatch, host: str, agent: str | None, head: str, tail: str
) -> None:
    from chantier.costs import sessions  # noqa: PLC0415

    monkeypatch.setattr(sessions, "agent_context", lambda *_: None)
    monkeypatch.setattr(context_size, "current_limits", lambda _repo: dict(SHIPPED))
    repo = cast(Repo, SimpleNamespace(session_root=Path()))
    line = context_size.context_line(repo, _record(host, "cr", SHIPPED), agent)
    assert line == f"context: {head}; {tail}"


@pytest.mark.parametrize("host", ["copilot", "t3code"])
@pytest.mark.parametrize("agent", ["a1", None])
def test_a_driver_line_on_a_host_that_measures_nothing_is_short(
    monkeypatch: pytest.MonkeyPatch, host: str, agent: str | None
) -> None:
    """`round`, `note` and `phase` print `context: not measured` alone there (the limits stay in
    `playbook --context`); `context_line`, used by `stack`, `next stack` and `lease renew`, stays
    whole; Claude Code keeps the whole line."""
    monkeypatch.setattr(context_size, "current_limits", lambda _repo: dict(SHIPPED))
    repo = cast(Repo, SimpleNamespace(session_root=Path()))
    d = _record(host, "cr", SHIPPED)
    assert context_size.driver_context_line(repo, d, agent) == "context: not measured"
    assert "maximum 400000" in context_size.context_line(repo, d, agent)
    claude = _record("claude", "cr", SHIPPED)
    assert context_size.driver_context_line(repo, claude, None) == context_size.context_line(
        repo, claude, None
    )


def test_a_host_that_cannot_compact_says_so_and_unreadable_limits_are_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from chantier.costs import sessions  # noqa: PLC0415

    monkeypatch.setattr(sessions, "agent_context", lambda *_: 10)
    monkeypatch.setattr(context_size, "NO_COMPACT", frozenset({"claude"}))
    monkeypatch.setattr(context_size, "current_limits", lambda _repo: None)
    repo = cast(Repo, SimpleNamespace(session_root=Path()))
    d = _record("claude", "cr", SHIPPED)
    assert context_size.context_line(repo, d, "a1") == (
        "context: 10 tokens (agent a1); autocompact 300000 (Claude Code does not compact), "
        "maximum 400000"
    )
    d = _record("claude", "cr", None)
    assert context_size.context_line(repo, d, "a1") == (
        "context: 10 tokens (agent a1); limits not readable (current settings)"
    )


def test_take_records_the_limits_and_phase_prints_the_line_for_release_only(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (repo / "chantier.yaml").write_text("context:\n  maximum: 350000\n", encoding="utf-8")
    one, two = open_batch(repo, chantier, monkeypatch, "Ctx one", "Ctx two", args=("--slots", 2))
    assert chantier("take", one, "--epoch", 1)[0] == 0
    want = {"autocompact": 300000, "maximum": 350000, "layer": "repository"}
    assert record(repo)["crs"][0]["context_limits"] == want
    (repo / "chantier.yaml").write_text("context:\n  maximum: 360000\n", encoding="utf-8")
    assert chantier("take", two, "--epoch", 1)[0] == 0
    crs = record(repo)["crs"]
    assert crs[0]["context_limits"] == want  # a take's values stay until the next take
    assert crs[1]["context_limits"] == {**want, "maximum": 360000}
    assert chantier("phase", one, "inspector")[1] == ["ok"]
    _, out, _ = chantier("phase", one, "release", "notes")
    assert out == [
        "ok",
        "context: not measured (no agent recorded); autocompact 300000 (Claude Code compacts), "
        "maximum 360000 [repository] (current settings)",
    ]
    assert chantier("agents", "set", one, "a-one", "--epoch", 1)[0] == 0
    _, out, _ = chantier("note", one, "measured")
    assert out[1].endswith(
        "; autocompact 300000 (Claude Code compacts), maximum 350000 [repository]"
    ), out


def test_take_stack_and_a_qa_driver_record_the_limits_and_lease_renew_prints_the_line(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Ctx stack", args=("--mode", "stack"))
    assert chantier("take", "stack", "--epoch", 1)[0] == 0
    assert record(repo)["context_limits"] == SHIPPED
    data = record(repo)
    lease = {**data["stack_lease"], "n": 1, "ended": None}
    data["orders"] = [*data["orders"], {"id": "O-9", "kind": "qa", "lease": lease}]
    write_record(repo, data)
    assert chantier("agents", "set", "O-9", "agent-qa", "--epoch", 1)[0] == 0
    order = next(o for o in record(repo)["orders"] if o["id"] == "O-9")
    assert order["context_limits"] == SHIPPED
    _, out, _ = chantier("lease", "O-9", "renew", "--lease", 1)
    assert out[0].startswith("lease 1 of O-9: live until")
    assert out[1:] == [f"context: not measured (no steering transcript recorded); {LIMITS}"]
    _, out, _ = chantier("lease", "stack", "renew", "--lease", 1)
    assert len(out) == 1 and out[0].startswith("lease 1 of stack: live until")


@pytest.mark.parametrize("on", ["t3code", "copilot"])
def test_round_note_and_phase_print_the_short_line_through_the_commands(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, on: str
) -> None:
    """The commands themselves, not `driver_context_line`: a caller wired back to the whole line
    fails here."""
    (one,) = open_batch(repo, chantier, monkeypatch, "Ctx short", args=("--slots", 1), on=on)
    assert chantier("take", one, "--epoch", 1)[0] == 0
    assert chantier("agents", "set", one, "a-one", "--epoch", 1)[0] == 0
    outputs = [
        chantier("round", one)[1],
        chantier("note", one, "measured")[1],
        chantier("phase", one, "inspector", "--note", "judged")[1],
    ]
    for out in outputs:
        assert "context: not measured" in out, out
        assert not any("maximum" in ln or "autocompact" in ln for ln in out), out
