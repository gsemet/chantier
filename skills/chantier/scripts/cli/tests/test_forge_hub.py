"""The forge hub and `chantier watch`: the cycle, the journal both the hub and the
board's page write, the watcher's end, its refusals and what `status` says.

No test reaches a forge (`connectors.read` is replaced) and none sleeps: the cycle and the end
are driven with an injected monotonic time."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, name_server, open_batch, record
from conftest import Chantier
from forge_world import (
    B1,
    BOARD_LINE,
    CALLS,
    CYCLE,
    LINK,
    MAIN,
    NEW_VERSION,
    QUIET,
    T1,
    T2,
    World,
    crs_of,
    hub_entry,
    merged,
    shape,
    write_batch,
)
from watch_fakes import served

from chantier import __version__, connectors
from chantier.board import prs
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.hub import issue_refs, journal, lock, schemas, state
from chantier.hub.autostart import watch_command
from chantier.hub.lines import hub_line
from chantier.hub.watch import EVENTS, Watch
from chantier.hub.watch_lines import OTHER_VERSION

REAL_READ = connectors.read  # the seam as shipped, before `World` replaces it
RED_A, RED_B = {"checks": "failing", "head": "a" * 40}, {"checks": "failing", "head": "b" * 40}
A, B = "a" * 40, "b" * 40
# (what the forge shows for alpha's PRs 10 and 11 at each cycle, alpha's journal after it)
CYCLES: list[Any] = [
    (
        "merged into main, once",
        [{10: merged(MAIN, T1)}, {10: merged(MAIN, T1)}],
        [[(1, "hub", "merged@1", "CR-1", None)]] * 2,
    ),
    (
        "into another CR's branch, then landed",
        [{11: merged(B1, T1)}, {11: merged(B1, T1), 10: merged(MAIN, T2)}],
        [
            [(1, "hub", "merged@1", "CR-2", None)],
            [
                (1, "hub", "merged@1", "CR-2", None),
                (2, "hub", "merged@1", "CR-1", None),
                (3, "hub", "merged@1", "CR-2", "CR-1"),
            ],
        ],
    ),
    (
        "red CI by head",
        [{10: RED_A}, {10: RED_A}, {10: RED_B}],
        [
            [(1, "hub", "checks-red@1", "CR-1", A)],
            [(1, "hub", "checks-red@1", "CR-1", A)],
            [(1, "hub", "checks-red@1", "CR-1", A), (2, "hub", "checks-red@1", "CR-1", B)],
        ],
    ),
]


@pytest.mark.parametrize(("label", "reads", "expected"), CYCLES, ids=[c[0] for c in CYCLES])
def test_a_hub_cycle_writes_each_event_once(
    world: World, label: str, reads: list[dict[int, Any]], expected: list[list[tuple[Any, ...]]]
) -> None:
    for step, (forge, want) in enumerate(zip(reads, expected, strict=True)):
        world.forge = forge
        world.hub.cycle(step * CYCLE)
        assert shape(world.journal("alpha")) == want, label
        assert world.journal("beta") == []  # an event lands in its own project's journal only
        assert world.journal("gamma") == world.journal("delta") == []


def test_a_hub_cycle_reads_only_what_there_is_to_read_and_is_due_every_twenty_seconds(
    world: World,
) -> None:
    assert world.hub.due(0.0)
    world.hub.cycle(0.0)
    assert not world.hub.due(CYCLE - 1) and world.hub.due(CYCLE)
    # alpha and beta are read, one call each; gamma is paused with no PR left open, and delta has
    # no PR left open
    assert sorted(c[0] for c in world.calls) == [LINK.format("alpha", 10), LINK.format("beta", 20)]
    assert len(world.calls) == CALLS
    # a PR failing but not ready to merge in the record gives no event
    write_batch(world.project("alpha"), "running", crs_of("alpha", "working"))
    world.forge = {10: RED_A}
    world.hub.cycle(CYCLE)
    assert world.journal("alpha") == []


def test_the_hub_never_collects_the_issues_provider(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[object] = []

    def spy(repo: Repo) -> list[Any]:
        asked.append(repo)
        return []

    monkeypatch.setattr(issue_refs.PROVIDER, "collect", spy)
    for name in ("alpha", "beta"):  # no batch in flight, but a CR naming an issue
        write_batch(world.project(name), "paused", crs_of(name, "merged"))
        cr = world.project(name) / "changes" / "1-inbox" / "export"
        cr.mkdir(parents=True)
        (cr / "01-intent.md").write_text("# t\n\nissue: https://acme.atlassian.net/browse/P-1\n")
    world.hub.cycle(0.0)
    assert world.calls == [] and asked == []


def _paused_crs(kind: str) -> list[dict[str, Any]]:
    crs = crs_of("alpha", "cancelled" if kind == "cancelled" else "merged")
    if kind == "one open":
        crs[1]["status"] = "ready"
    if kind == "no PR":
        for c in crs:
            c["pr"], c["status"] = None, "working"
    return crs


@pytest.mark.parametrize("kind", ["one open", "every merged", "every cancelled", "no PR"])
def test_the_hub_reads_a_paused_batch_while_one_of_its_prs_is_open(world: World, kind: str) -> None:
    write_batch(world.project("alpha"), "paused", _paused_crs(kind))
    world.hub.cycle(0.0)
    mine = [c for c in world.calls if c[0].startswith(LINK.format("alpha", ""))]
    assert len(mine) == (kind == "one open")  # its PRs in the project's one call, or none
    world.forge = {11: merged(MAIN, T1)}
    world.hub.cycle(CYCLE)
    world.hub.cycle(2 * CYCLE)  # read again: no second line
    lines = [(e["source"], e["type"], e["cr"]) for e in world.journal("alpha")]
    assert lines == ([("hub", "merged@1", "CR-2")] if kind == "one open" else [])


def test_a_forge_error_lands_in_the_hub_record_not_in_the_journal(world: World) -> None:
    git_dir = world.repo("alpha").git_dir
    world.failure = ChantierError("gh: not found on PATH", 4)
    world.hub.cycle(0.0)
    mine = state.live_entry(git_dir, state.HUB)
    assert mine is not None
    assert mine["projects"]["alpha"]["error"] == "gh: not found on PATH"
    assert world.journal("alpha") == [] and world.journal("beta") == []
    world.failure = None
    world.hub.cycle(CYCLE)
    mine = state.live_entry(git_dir, state.HUB)
    assert mine is not None and mine["projects"]["alpha"]["error"] is None
    assert mine["projects"]["alpha"]["read_at"]


def test_a_native_stack_merged_in_one_go_is_told_landed_with_its_bottom(world: World) -> None:
    write_batch(world.project("alpha"), "running", crs_of("alpha", count=3))
    on_default = {"merged_on_default": True}
    world.forge = {
        10: {**merged(MAIN, T1), **on_default},
        11: {**merged(B1, "2026-11-18T10:00:01Z"), **on_default},
        12: {**merged("chantier/b/cr-2", "2026-11-18T10:00:02Z"), **on_default},
    }
    world.hub.cycle(0.0)
    world.hub.cycle(CYCLE)  # read again: still one line each
    entries = [e for e in world.journal("alpha") if e["type"] == "merged@1"]
    assert [(e["cr"], e.get("landed_with")) for e in entries] == [
        ("CR-1", None),
        ("CR-2", "CR-1"),
        ("CR-3", "CR-1"),
    ]
    told = [schemas.merged_text(e) for e in entries[1:]]
    assert told == [
        f"forge saw merged: CR-{n} {LINK.format('alpha', 9 + n)} into CR-{n - 1}'s branch at "
        f"{at}, landed with CR-1 at {T1}; for the steering session: order merged CR-{n}"
        for n, at in ((2, "2026-11-18T10:00:01Z"), (3, "2026-11-18T10:00:02Z"))
    ]


@pytest.mark.parametrize("first", ["board", "hub"])
def test_the_board_and_the_hub_share_the_journal_once(world: World, first: str) -> None:
    world.forge = {10: merged(MAIN, T1)}
    repo = world.repo("alpha")

    def board() -> None:
        withpr = [
            {
                "cr": c["id"],
                "title": "",
                "kind": None,
                "pr": c["pr"],
                "branch": c["branch"],
                "to_review": True,
                "state": "ready",
            }
            for c in crs_of("alpha")
        ]
        rows = prs.rows_of(withpr, world.read([c["pr"] for c in withpr]), {})
        journal.append(repo, [BOARD_LINE], "board")  # a board line never blocks the merge
        journal.append(repo, journal.merged_events("batch-01", rows), "board")

    if first == "board":
        board()
        world.hub.cycle(0.0)
    else:
        world.hub.cycle(0.0)
        board()
    (only,) = (e for e in world.journal("alpha") if e["type"] == "merged@1")
    assert (only["source"], only["cr"]) == (first, "CR-1")


def test_the_start_line_names_a_board_of_another_version_and_the_watcher_is_never_the_hub(
    world: World,
) -> None:
    beta = world.repo("beta")
    world.hub.close()
    for version, said in (("0.0.1", OTHER_VERSION.format(version="0.0.1")), (NEW_VERSION, "")):
        name_server(beta.git_dir, version=version)
        w = Watch(beta, 3, NEW_VERSION, board=served(beta))
        assert w.start()[0] == f"watch: beta from cursor 3 for project{said}"
        w.poll(0.0)
        free = lock.HubLock(beta.git_dir)
        assert free.acquire()  # a watcher never takes the hub's lock
        free.release()
        w.close()
    assert state.live_entry(beta.git_dir, state.HUB) is None


def _source_of(git_dir: Path, source: str) -> None:
    state.modify(git_dir, lambda d: d[state.SERVER].__setitem__("source", source))


def test_the_start_line_names_a_board_of_another_build_and_another_version_only_its_version(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("chantier.hub.lines.is_dev_checkout", lambda: True)
    monkeypatch.setattr("chantier.hub.lines.is_chantier_project", lambda _repo: True)
    beta = world.repo("beta")
    world.hub.close()
    cache = "/uv/cache/chantier"
    foreign = f"; board runs another build of chantier {NEW_VERSION} ({cache}), not this checkout's"
    for version, source, said in (
        (NEW_VERSION, cache, foreign),
        (NEW_VERSION, state.build_source(), ""),
        ("0.0.1", cache, OTHER_VERSION.format(version="0.0.1")),
    ):
        name_server(beta.git_dir, version=version)
        _source_of(beta.git_dir, source)
        w = Watch(beta, 3, NEW_VERSION, board=served(beta))
        assert w.start()[0] == f"watch: beta from cursor 3 for project{said}"
        w.close()


CONFIGS = [
    ({"key": "batch.slots", "old": 4, "new": 6, "batch": "batch-01"},
     "config changed on the board: batch.slots 4 -> 6; batch-01 keeps 4 until an order slots"),
    ({"key": "batch.slots", "old": 4, "new": 6, "batch": None},
     "config changed on the board: batch.slots 4 -> 6; from the next open (no batch)"),
    ({"key": "specifying.parallel", "old": 4, "new": 6, "batch": "batch-01"},
     "config changed on the board: specifying.parallel 4 -> 6"),
    ({"key": "specifying.parallel", "old": 4, "new": 2, "batch": None},
     "config changed on the board: specifying.parallel 4 -> 2"),
]  # fmt: skip


@pytest.mark.parametrize(("event", "text"), CONFIGS, ids=["slots", "slots-none", "up", "down"])
def test_a_config_line_ends_the_watcher_and_is_told_in_its_form(
    repo: Path, event: dict[str, Any], text: str
) -> None:
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True)
    data = {"id": "batch-01", "status": "running", "crs": []}
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    found = Repo.find()
    w = Watch(found, 0, __version__, board=served(found))
    journal.append(found, [{"type": "config@1", **event}], "board")
    ended = next(((t, r) for t in range(60) if (r := w.poll(float(t)))), None)
    w.close()
    assert ended == (int(QUIET), EVENTS)
    again = "still running: for the Chief of Staff, start again in the background now: "
    last = f"watch: batch-01 {again}{watch_command(found, 1)}"
    assert w.lines(EVENTS) == [text, last]


def test_status_and_the_start_line_name_the_journal_the_hub_and_its_version(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b, c, d = open_batch(repo, chantier, monkeypatch, "Alpha", "Beta", "Gamma", "Delta")
    found = Repo.find()
    batch = record(repo)["id"]
    base = {"type": "merged@1", "batch": batch, "pr": "P", "into": "main", "merged_at": "t"}
    stacked = {**base, "into": "chantier/b/cr-0", "into_cr": a}
    journal.append(
        found,
        [
            {**base, "cr": a, "into_cr": None},
            {**stacked, "cr": b},
            {**stacked, "cr": c},
            {**stacked, "cr": c, "landed_with": a, "landed_at": "u"},
            journal.red_event(batch, d, "P", "d" * 40),
        ],
        "hub",
    )

    def forge_lines() -> list[str]:
        return [x for x in chantier("status")[1] if x.startswith(("forge ", "watch:"))]

    order = "for the steering session: order merged"
    got = forge_lines()
    last = 5  # the journal's highest seq
    stale = "; its last read of the forge is none yet, so a merge since then is not shown here"
    assert got[0] == f"forge hub: none running{stale}" and got[-1].startswith("watch: not running:")
    assert f" watch --after {last} --stream; after the user's no" in got[-1]  # host: claude
    assert got[-1].endswith(f" watch --once --after {last}") and "watch: chantier watch" not in got
    got = got[1:-1]
    assert got[0] == f"forge saw merged: {a} P into main at t; {order} {a}"
    assert got[1] == (
        f"forge saw merged: {b} P into {a}'s branch at t; for the steering session: not landed, "
        f"tell the user, record nothing until {a} lands"
    )
    assert (
        got[2]
        == f"forge saw merged: {c} P into {a}'s branch at t, landed with {a} at u; {order} {c}"
    )
    assert not any("checks red" in x for x in got)
    state.write_hub(found.git_dir, state.hub_record(__version__))
    assert forge_lines()[0] == (
        f"forge hub: PID {os.getpid()}, the surface server, last read none yet{stale}"
    )
    assert (changes(repo) / journal.FILE).is_file()


@pytest.mark.parametrize(
    ("fields", "server", "tail"),
    [
        ({}, False, "last read none yet"),
        ({}, True, "last read none yet"),
        ({"idle": True}, True, "idle (no client subscribed)"),
        ({"version": "0.0.1"}, False, "last read none yet; hub is chantier 0.0.1"),
    ],
    ids=["hub", "server-hub", "idle", "other-version"],
)
def test_the_hub_line_names_the_surface_server_and_says_idle_while_no_client_is_subscribed(
    repo: Path, fields: dict[str, Any], server: bool, tail: str
) -> None:
    found = Repo.find()
    state.write_hub(found.git_dir, {**state.hub_record(__version__), **fields})
    if server:
        name_server(found.git_dir)  # the hub's PID is the live server's
    assert hub_line(found) == f"forge hub: PID {os.getpid()}, the surface server, {tail}"


def test_a_refused_event_is_set_aside_and_named_the_cycle_goes_on(world: World) -> None:
    # a prepared refusal: the forge gives a 7-character head, which a published head never is
    world.forge = {10: merged(MAIN, T1), 11: {"checks": "failing", "head": "abc1234"}}
    world.hub.cycle(0.0)
    assert shape(world.journal("alpha")) == [(1, "hub", "merged@1", "CR-1", None)]
    mine = state.live_entry(world.repo("alpha").git_dir, state.HUB)
    assert mine is not None
    entry = mine["projects"]["alpha"]
    assert entry["read_at"] and entry["error_at"]
    assert entry["error"].startswith("skipped: journal payload checks-red@1: head")
    assert any(LINK.format("beta", 20) in c for c in world.calls)  # the next project was read


# CR-535: the hub's entry keeps the merges of its last read, which `status` reads (the hypotheses'
# tests are in test_hub_connectors.py, `status`'s in test_watch_confirm.py).


def test_the_hub_entry_holds_the_merges_of_its_last_read_and_drops_them_with_the_batch(
    world: World,
) -> None:
    world.forge = {10: merged(MAIN, T1)}
    world.hub.cycle(0.0)
    seen: dict[str, str | None] = {"batch": "batch-01", "cr": "CR-1", "merged_at": T1}
    seen |= {"pr": LINK.format("alpha", 10), "into_cr": None, "landed_with": None}
    assert hub_entry(world, "alpha")["merged"] == [seen]
    assert hub_entry(world, "beta")["merged"] == []
    write_batch(world.project("alpha"), "paused", crs_of("alpha", "merged"))
    world.hub.cycle(CYCLE)
    assert hub_entry(world, "alpha")["merged"] == []
