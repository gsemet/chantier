"""The planning folder's `STATUS.json`: a batch's merged CRs, its creation time and its CRs per
status, the `services` snapshot (no key in it), and the project's and the plan's paths (the plan's
only in a planning surface), which the board's own payload does not carry."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, open_batch, record, write_record
from conftest import Chantier

from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import autostart, lock, state
from chantier.lifecycle.stages import stage_layout
from chantier.status.figures import figures_text
from chantier.status.views import dashboard_view
from chantier.status.write import write_dashboard

KEY, READ_KEY = "private-key-text-aaaa", "public-key-text-bbbb"


def written(repo: Path) -> dict[str, Any]:
    r = Repo.find()
    write_dashboard(r, stage_layout(r))
    data: dict[str, Any] = json.loads((changes(repo) / "STATUS.json").read_text("utf-8"))
    return data


def test_batch_entry_holds_merged_created_and_counts(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "One", "Two", "Three", "Four", "Five", "Six")
    data = record(repo)
    states = ["queued", "working", "ready", "merged", "merged", "cancelled"]
    merges = {3: ("2026-11-20T10:00:00Z", 1.0), 4: ("2026-11-22T10:00:00Z", 3.0)}
    for n, (c, status) in enumerate(zip(data["crs"], states, strict=True)):
        c["status"] = status
        if n in merges:
            c["merged_at"], c["cost_usd"] = merges[n]
    write_record(repo, data)

    entry = written(repo)["batches"][0]

    assert entry["counts"] == {"queued": 1, "working": 1, "ready": 1, "merged": 2, "cancelled": 1}
    assert entry["created"] == data["created"]
    assert [m["cr"] for m in entry["merged"]] == [data["crs"][4]["id"], data["crs"][3]["id"]]
    assert [m["cost_usd"] for m in entry["merged"]] == [3.0, 1.0]
    assert entry["merged"][0]["when"] == "2026-11-22T10:00:00Z"
    assert (entry["crs_total"], len(entry["crs"])) == (len(states), len(states) - 3)  # active only


def test_services_name_the_live_processes_and_hold_no_key(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "One")
    git = Repo.find().git_dir
    state.write_board(git, "127.0.0.1", 8765, "0.0.1", "x")
    state.set_key(git, KEY, READ_KEY)
    name = (Repo.find().project_dir or Repo.find().root).name
    held = lock.WatcherLock(git, name, "sess-a")
    assert held.acquire()
    try:
        services = written(repo)["services"]
    finally:
        held.release()

    server = services["board"]
    assert server["pid"] == os.getpid()
    assert server["url"] == "http://127.0.0.1:8765/" and server["local_url"] is None
    assert server["build_note"] == "server is chantier 0.0.1, this is chantier " + (
        __import__("chantier").__version__
    )
    assert services["forge"] is None and services["plansync"] is None
    assert services["watchers"] == ["sess-a"] and services["at"]
    text = (changes(repo) / "STATUS.json").read_text("utf-8")
    assert KEY not in text and READ_KEY not in text
    assert "?k=" not in text


def test_no_server_gives_a_null_server(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "One")
    services = written(repo)["services"]
    assert services["board"] is None and services["watchers"] == []


STATES = ["queued", "working", "ready", "merged", "merged", "cancelled"]


def six_states(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """A batch of six CRs, one per state and two merged (the older one with no PR nor cost)."""
    open_batch(repo, chantier, monkeypatch, "One", "Two", "Three", "Four", "Five", "Six")
    data = record(repo)
    for c, status in zip(data["crs"], STATES, strict=True):
        c["status"] = status
    data["created"] = "2026-11-22T06:40:00Z"
    data["crs"][3]["merged_at"] = "2026-11-20T10:00:00Z"
    data["crs"][3].pop("pr", None)
    data["crs"][4].update(
        merged_at="2026-11-22T10:00:00Z", cost_usd=3.0, pr="https://example.test/pr/5"
    )
    write_record(repo, data)
    monkeypatch.setattr(clock, "_fixed", [datetime(2026, 11, 22, 10, 0, tzinfo=UTC)])
    return data


def status_out(chantier: Chantier) -> list[str]:
    code, out, err = chantier("status")
    assert code == 0, err
    return out


@pytest.mark.parametrize(
    ("spend", "word"),
    [
        ({"spent_usd": None}, "spent unknown"),
        ({"spent_usd": 1.5, "unpriced": {"m-x": 3}}, "spent at least $1.50"),
        ({"spent_usd": 0.0}, "spent $0.00"),
    ],
)
def test_status_prints_the_figures_and_the_merged_crs(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    spend: dict[str, Any],
    word: str,
) -> None:
    data = six_states(repo, chantier, monkeypatch)
    write_record(repo, {**data, **spend})
    out = status_out(chantier)

    figures = next(x for x in out if x.startswith("figures: "))
    assert figures.startswith("figures: 6 CRs: 2 merged, 1 ready, 1 working, 1 queued, 1 cancelled")
    assert figures.endswith(f"; started 3 h 20 min ago; {word}; $3.00 per merged CR")
    head = out.index("merged in this batch (2 of 6):")
    five, four = data["crs"][4], data["crs"][3]
    assert out[head + 1].startswith(f"  {five['id']} ")
    assert out[head + 1].endswith(" | https://example.test/pr/5 | $3.00 | 2026-11-22T10:00:00Z")
    assert out[head + 2].startswith(f"  {four['id']} ")
    assert out[head + 2].endswith(" | - | - | 2026-11-20T10:00:00Z")
    assert head < min(i for i, x in enumerate(out) if x.startswith("CR-"))  # before the rows


def test_status_figures_equal_the_index_s(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One reading: the figures `status` prints are the ones the pane's index holds."""
    six_states(repo, chantier, monkeypatch)
    entry = written(repo)["batches"][0]

    out = status_out(chantier)
    figures = next(x for x in out if x.startswith("figures: "))
    assert figures == f"figures: {figures_text(entry, 'unknown')}"
    shown = [x.split(" ")[2] for x in out if x.startswith("  CR-")]
    assert shown == [m["cr"] for m in entry["merged"]] != []


def test_status_with_no_merged_cr_says_none_yet(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "One")
    out = status_out(chantier)
    assert "merged in this batch: none yet" in out
    assert next(x for x in out if x.startswith("figures: ")).endswith("; no merged CR priced yet")


@pytest.mark.parametrize(
    "case",
    [
        (READ_KEY, ["me-1"], "watcher: this session's runs"),
        ("", ["other-2"], "watcher: another session's runs (other-2)"),
        (READ_KEY, [], "watcher: not running"),
    ],
)
def test_status_names_the_server_with_its_public_link_only_and_the_watcher(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, list[str], str],
) -> None:
    read_key, sessions, watcher = case
    open_batch(repo, chantier, monkeypatch, "One")
    monkeypatch.setattr(autostart, "session_key", lambda: "me-1")
    git = Repo.find().git_dir
    state.write_board(git, "127.0.0.1", 8765, "0.0.1", "x")
    state.set_key(git, KEY, read_key)
    name = (Repo.find().project_dir or Repo.find().root).name
    held = [lock.WatcherLock(git, name, s) for s in sessions]
    assert all(h.acquire() for h in held)
    try:
        out = status_out(chantier)
    finally:
        for h in held:
            h.release()

    server = next(x for x in out if x.startswith("server: "))
    assert server.startswith(f"server: running, PID {os.getpid()}, chantier 0.0.1, server is ")
    if read_key:
        assert f"read-only: http://127.0.0.1:8765/?k={READ_KEY}" in server
    else:
        assert server.endswith("no read-only link: the server's record holds no read-only key")
    assert watcher in out
    whole = "\n".join(out)
    assert KEY not in whole and f"?k={KEY}" not in whole


def test_status_with_no_server_says_not_running(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "One")
    out = status_out(chantier)
    assert "server: not running" in out and "watcher: not running" in out


@pytest.mark.parametrize("mode", ["alone", "surface"])
def test_the_index_names_the_project_and_the_plan_paths_whole(
    mode: str, repo: Path, request: pytest.FixtureRequest
) -> None:
    if mode == "surface":
        place = request.getfixturevalue("surface")
        code, plan = place.clone.as_posix(), place.project.as_posix()
        folder = place.project / "changes"
    else:
        code, plan, folder = repo.resolve().as_posix(), None, changes(repo)
    r = Repo.find()
    write_dashboard(r, stage_layout(r))
    data = json.loads((folder / "STATUS.json").read_text("utf-8"))
    whole = [data["project_path"], data["plan_path"]]
    assert [p and Path(p).resolve().as_posix() for p in whole] == [code, plan]
    assert all(p is None or Path(p).is_absolute() for p in whole)
    board = dashboard_view(r, stage_layout(r))
    assert "project_path" not in board and "plan_path" not in board
