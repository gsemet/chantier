"""The watcher confirms that the server which answers its link is the one `server.json` records
(the one that holds the forge reader), links again after a restart from its cursor, and ends with a
line that names both PIDs when it cannot; `status` says when the forge reader sees no subscriber,
when its
last read is stale, and a merge its last read saw that the journal lacks. `FakeBoard`
stands for the server."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batch_helpers import changes, open_batch, record, write_record
from conftest import Chantier
from forge_world import CYCLE, T1
from test_watch_board import BOARD, ME, seat
from watch_fakes import PID, FakeBoard, entry, served

from chantier import __version__, connectors
from chantier.board import running
from chantier.board.projects import project_name
from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import autostart, journal, lock, state
from chantier.forge.lines import unsubscribed, watch_lines
from chantier.forge.watch import END, RETRY_S, SILENT_S, Watch
from chantier.forge.watch_lines import STRAY

STRAY_PID = PID + 1000
GONE = 99_999_999  # no process has this PID


def test_a_link_answered_by_another_process_is_no_link_and_the_watcher_ends_naming_both(
    repo: Path,
) -> None:
    found = Repo.find()
    board = FakeBoard(found, entry())
    board.answers = STRAY_PID
    w = Watch(found, 0, __version__, board=board)
    w.start()
    journal.append(found, [BOARD], "board")
    assert w.poll(0.0) is None and w.feed is None and w.stray == STRAY_PID
    assert w.events == [] and w.cursor == 0  # nothing the stray gave is taken
    assert w.poll(RETRY_S) is None and len(board.feeds) > 1  # linked to it again, still no link
    assert w.poll(SILENT_S - 1) is None
    assert w.poll(SILENT_S) == END and w.code(END) == 1
    assert w.end is not None
    stop = running.stop_command(STRAY_PID)
    text = {**w._where(), "stray": STRAY_PID, "pid": PID, "stop": stop}
    assert w.end.line == STRAY.format(**text)
    assert f"PID {STRAY_PID}" in w.end.line and f"PID {PID}" in w.end.line
    w.close()


@pytest.mark.parametrize("restart", ["new-pid", "same-pid"])
def test_a_restarted_server_gets_the_watchers_link_again_from_its_cursor(
    repo: Path, restart: str
) -> None:
    found = Repo.find()
    board = served(found)
    w = Watch(found, 0, __version__, board=board)
    w.start()
    journal.append(found, [BOARD], "board")
    assert w.poll(0.0) is None and w.cursor == 1
    if restart == "new-pid":
        board.running = entry(pid=PID + 1)  # a new process, as `serve --restart` records it
    journal.append(found, [BOARD | {"text": "y"}], "board")
    assert w.poll(RETRY_S) is None
    assert [after for after, _ in board.feeds] == ([0, 2] if restart == "new-pid" else [0])
    assert w.poll(RETRY_S * 2) is None and w.stray is None
    assert [e["seq"] for e in w.events] == [1, 2]  # no line told twice, none lost
    w.close()


@pytest.mark.parametrize("ours", [True, False])
def test_the_start_line_says_started_only_for_the_board_this_watcher_spawned(
    repo: Path, monkeypatch: pytest.MonkeyPatch, ours: bool
) -> None:
    monkeypatch.setattr(autostart, "session_key", lambda: ME)
    seat(repo, ME)
    found = Repo.find()

    def starts(board: FakeBoard) -> None:  # another start won the surface when not ours
        board.running = entry() if ours else entry(pid=GONE)

    w = Watch(found, 0, __version__, board=FakeBoard(found, starts=starts))
    assert ("started the board" in w.start()[0]) is ours
    w.close()


def _server(pid: int) -> dict[str, Any]:
    return {
        "pid": pid,
        "host": "127.0.0.1",
        "port": 1,
        "version": __version__,
        "served": "x",
        "started": clock.now(),
    }


@pytest.mark.parametrize(
    ("reader", "server", "said"),
    [
        (None, None, "no forge reader runs"),
        ({"idle": True}, None, "sees no subscriber"),
        ({}, os.getpid() + 1, "the recorded server is PID"),
        ({}, None, None),
    ],
    ids=["no-reader", "idle-reader", "other-server", "observed"],
)
def test_status_says_when_a_watcher_runs_and_the_hub_sees_no_subscriber(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    reader: dict[str, Any] | None,
    server: int | None,
    said: str | None,
) -> None:
    monkeypatch.setattr(autostart, "session_key", lambda: ME)
    monkeypatch.setattr("chantier.procs.alive_since", lambda *_a, **_k: True)
    found = Repo.find()
    if reader is not None:
        state.write_forge(found.git_dir, {**state.forge_record(__version__), **reader})
    if server is not None:
        state.modify(found.git_dir, lambda d: d.__setitem__(state.BOARD, _server(server)))
    held = lock.WatcherLock(found.git_dir, project_name(found), ME)
    assert held.acquire()
    d: Any = SimpleNamespace(status="running", foreman_transcript=None, steering="direct")
    try:
        out = watch_lines(found, d)
    finally:
        held.release()
    (mine,) = [x for x in out if x.startswith("watch: this session's watcher runs")]
    assert "pull path:" in mine
    if said is None:
        assert unsubscribed(found) is None and "not subscribed" not in mine
    else:
        assert "not subscribed to the forge reader" in mine and said in mine


# CR-535: H7, and what `status` says of the forge reader's last read (no forge call)


def test_h7_a_ready_hand_back_needs_a_pr_recorded(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,) = open_batch(repo, chantier, monkeypatch, "Alpha")
    assert chantier("take", a, "--epoch", 1)[0] == 0
    assert chantier("agents", "set", a, "agent-x", "--epoch", 1)[0] == 0
    link = "https://github.com/o/r/pull/1"
    code, _, err = chantier("handback", a, "ready", link, "--no-gate", "x")
    assert code != 0 and f"{a}: ready means a PR recorded (`chantier ship`)" in err


MISSED = (
    "merged on the forge at {t} in the forge reader's last read, the journal has no merged line"
)
STATUS_CASES = [
    # (id, forge reader fields or None for no forge reader, the entry, the clause's time or None,
    # missed line)
    ("no forge reader", None, {}, "none yet", False),
    ("idle", {"idle": True}, {"read_at": "now"}, "now", False),
    ("no read yet", {}, {}, "none yet", False),
    ("old read", {}, {"read_at": "old"}, "old", False),
    ("recent read, older forge reader", {}, {"read_at": "now"}, None, False),
    ("missed", {}, {"read_at": "now", "merged": "mine"}, None, True),
    ("journal has it", {}, {"read_at": "now", "merged": "mine"}, None, False),
    ("record has it merged", {}, {"read_at": "now", "merged": "mine"}, None, False),
    ("another PR", {}, {"read_at": "now", "merged": "other"}, None, False),
    ("into another CR", {}, {"read_at": "now", "merged": "into"}, None, True),
]
THEN = {  # what the steering session does: order merged, or wait for the CR it went into
    "missed": "check the forge, then order merged {a}",
    "into another CR": (
        "check the forge: not landed, tell the user, record nothing until CR-9 lands"
    ),
}


def _status_hub(
    found: Repo, data: dict[str, Any], reader: dict[str, Any], fields: dict[str, Any]
) -> dict[str, str]:
    """Record the forge reader with this project's entry; the times it used, by name."""
    times = {"now": clock.now(), "old": clock.after(-10 * int(CYCLE))}
    pr = {"mine": "https://github.com/o/r/pull/7", "other": "https://github.com/o/r/pull/8"}
    pr["into"] = pr["mine"]
    entry: dict[str, Any] = {"error": None, "error_at": None, "waits_unseen": []}
    cr = data["crs"][0]["id"]
    for key, value in fields.items():
        entry[key] = times[value] if key == "read_at" else [
            {"batch": data["id"], "cr": cr, "pr": pr[value], "merged_at": T1}
            | ({"into_cr": "CR-9", "landed_with": None} if value == "into" else {})
        ]  # fmt: skip
    record_ = {**state.forge_record(__version__), **reader, "projects": {found.root.name: entry}}
    state.write_forge(found.git_dir, record_)
    return times


@pytest.mark.parametrize(
    ("case", "reader", "fields", "stale", "missed"), STATUS_CASES, ids=[c[0] for c in STATUS_CASES]
)
def test_status_names_a_merge_the_hub_read_and_the_journal_lacks_and_a_stale_read(  # noqa: PLR0913, PLR0917 - the case's columns and the fixtures
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    reader: dict[str, Any] | None,
    fields: dict[str, Any],
    stale: str | None,
    missed: bool,
) -> None:
    (a,) = open_batch(repo, chantier, monkeypatch, "Alpha")
    link = "https://github.com/o/r/pull/7"
    data = record(repo)
    data["crs"][0].update(pr=link, status="merged" if case == "record has it merged" else "ready")
    write_record(repo, data)
    found = Repo.find()
    times = _status_hub(found, data, reader, fields) if reader is not None else {}
    if case == "journal has it":
        line = {"type": "merged@1", "batch": data["id"], "cr": a, "pr": link, "into": "main"}
        journal.append(found, [{**line, "merged_at": T1, "into_cr": None}], "forge")

    def never(*_a: object, **_k: object) -> None:
        raise AssertionError("status called the forge")

    monkeypatch.setattr(connectors, "read", never)
    code, out, err = chantier("status")
    assert code == 0, err
    hub_text = next(x for x in out if x.startswith("forge reader: ") and " merged on " not in x)
    clause = f"; its last read of the forge is {times.get(str(stale), stale)}, so a merge since"
    assert (clause in hub_text) is (stale is not None), hub_text
    assert (" not shown here" in hub_text) is (stale is not None)
    told = [x for x in out if MISSED.format(t=T1) in x]
    assert told == (
        [f"forge reader: {a} {link} {MISSED.format(t=T1)} for it; for the steering session: "
         f"{THEN[case].format(a=a)}"] if missed else []
    )  # fmt: skip


def test_status_names_a_batch_record_it_cannot_read(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Alpha")
    (changes(repo) / "4-batch" / "batch.json").write_text("{not json", encoding="utf-8")
    code, out, err = chantier("status")
    assert code != 0 and "batch.json is not valid JSON: " in err
    assert "no batch" not in err + "\n".join(out)
