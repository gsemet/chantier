"""The seatless watcher (`watch --no-seat`, an isolated Griller's): the server it starts and when
it starts none, the take-over of that server by a start that holds the seat (a watcher, or `serve
--seat`), what it tells and when it ends. `FakeBoard` stands for the server."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pytest
from conftest import PLUGIN_ROOT, SKILL, Chantier
from conftest import Surface as Surface_
from test_board_running import _prepare_board
from test_watch_foreman import FM, write_batch
from watch_fakes import PID, FakeBoard, entry, served, serving

from chantier import __version__, procs
from chantier.board import restart
from chantier.board.projects import open_projects, project_name
from chantier.board.restart import TOOK_OVER
from chantier.board.seats import SEAT_CHECK_S
from chantier.clients.tui.link import Linked, Refusal, Refused
from chantier.commands.arrival_line import arrival_lines
from chantier.commands.msg import delivered
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.forge import autostart, feed, journal, lock, schemas, state
from chantier.forge import times as forge_times
from chantier.forge.watch import END, EVENTS, IDLE, RETRY_S, SILENT_S, Watch
from chantier.forge.watch_lines import (
    NO_BOARD,
    SEATLESS_IDLE_END,
    SEATLESS_NO_KEY,
    SEATLESS_NO_LINK,
    SEATLESS_TOOK_OVER,
    Ended,
)
from chantier.forge.watch_reads import checked
from chantier.forge.watch_seat import seat_named
from chantier.forge.watch_seatless import SeatlessWatch
from chantier.host_rows import load_rows
from chantier.plansync.surface import Surface

ME, OTHER = "s-me", "s-other"
OLD_PID, PORT = 4242, 8765
TOLD = ["sync-conflict@1", "sync-resumed@1"]
PASSED = ["arrived@1", "board@1", "merged@1", "checks-red@1", "msg@1"]


def _seat(repo: Path, transcript: str) -> bytes:
    folder = repo / ".agents" / "changes"
    folder.mkdir(parents=True, exist_ok=True)
    data = {"session": f"{transcript}-session", "transcript": transcript}
    (folder / "seat.json").write_text(json.dumps(data), encoding="utf-8")
    return (folder / "seat.json").read_bytes()


def _watcher(
    monkeypatch: pytest.MonkeyPatch, board: FakeBoard, key: str = ME, kind: type[Watch] = Watch
) -> Watch:
    monkeypatch.setattr(autostart, "session_key", lambda: key)
    return kind(board.repo, 0, __version__, board=board)


def _journal(repo: Repo, *types: str) -> None:
    events = [{"type": t, **schemas.PUBLISHED[t].example} for t in types]
    assert len(journal.append(repo, events, "plansync")) == len(events)


@pytest.mark.parametrize("case", ["no-seat", "another-s-seat", "running", "no-key", "dev-build"])
def test_what_a_seatless_watcher_starts_at_its_launch(
    repo: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    found = Repo.find()
    kept = _seat(repo, OTHER) if case in ("another-s-seat", "running", "dev-build") else None
    if case == "dev-build":
        monkeypatch.setattr(autostart, "other_dev_build", lambda *_a: "/other/build")
    board = served(found) if case == "running" else FakeBoard(found, starts=serving)
    key = autostart.NONE if case == "no-key" else ME
    w = _watcher(monkeypatch, board, key, SeatlessWatch)
    if case == "no-key":
        with pytest.raises(Ended) as end:
            w.start()
        assert end.value.line == SEATLESS_NO_KEY.format(project=w.project)
        assert board.spawned == []
        w.close()
        return
    line = w.start()[0]
    w.close()
    spawns = case in ("no-seat", "another-s-seat")
    assert board.spawned == ([feed.board_argv(found, None)] if spawns else [])
    assert (f"; started the board (PID {PID})" in line) == spawns
    assert (NO_BOARD in line) == (case == "dev-build") and board.registered == []
    assert board.spawned == [] or board.spawned[0][-3:] == ["board", "--stop-idle", "--seatless"]
    seat = repo / ".agents" / "changes" / "seat.json"
    assert (seat.read_bytes() if seat.exists() else None) == kept


def test_watch_refuses_no_seat_with_once(chantier: Chantier) -> None:
    code, _, err = chantier("watch", "--no-seat", "--once", "--after", 0)
    assert code == EXIT_USAGE and "--no-seat and --once do not go together" in err


def test_watch_refuses_no_seat_in_the_recorded_foreman_s_session(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_batch(repo, "running", [])
    monkeypatch.setattr(autostart, "session_key", lambda: FM)
    args = argparse.Namespace(audience=None, once=False, stream=False, no_seat=True, after=None)
    with pytest.raises(ChantierError) as refused:
        checked(Repo.find(), args)
    assert refused.value.code == EXIT_PRECONDITION
    assert "a batch records this session as its Foreman" in str(refused.value)


@pytest.mark.parametrize("seatless", [True, False])
def test_a_seat_holder_s_watcher_takes_over_a_seatless_server_only(
    repo: Path, monkeypatch: pytest.MonkeyPatch, seatless: bool
) -> None:
    found = Repo.find()
    _seat(repo, ME)
    board = FakeBoard(found, entry(seatless=True) if seatless else entry(), starts=serving)
    w = _watcher(monkeypatch, board)
    line = w.start()[0]
    w.close()
    took = TOOK_OVER.format(pid=PID)
    assert board.stopped == ([PID] if seatless else [])
    assert board.spawned == ([feed.board_argv(found, f"{ME}-session")] if seatless else [])
    assert (took in line) == seatless and bool(board.registered) != seatless


def test_a_server_another_start_is_stopping_is_joined_and_not_claimed(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = Repo.find()
    _seat(repo, ME)
    board = FakeBoard(found, entry(seatless=True))
    board.replaced = entry(pid=PID + 1, seated=True)
    w = _watcher(monkeypatch, board)
    line = w.start()[0]
    w.close()
    assert board.spawned == [] and board.registered == [(w.project, f"{ME}-session")]
    assert "took over" not in line


@pytest.mark.parametrize("ends", [True, False], ids=["it-ends", "it-stays"])
def test_a_stop_with_no_answer_waits_for_the_server_s_end(
    repo: Path, monkeypatch: pytest.MonkeyPatch, ends: bool
) -> None:
    def silent(*_a: Any) -> Any:
        raise ConnectionRefusedError

    clock = iter(range(0, 10**6, 60))
    monkeypatch.setattr(restart, "call_op", silent)
    monkeypatch.setattr(restart, "_clock", lambda: next(clock))
    monkeypatch.setattr(restart, "_sleep", lambda _s: None)
    monkeypatch.setattr(procs, "alive", lambda _pid: not ends)
    git_dir = Repo.find().git_dir
    if ends:
        assert restart.take_over(git_dir, entry(seatless=True), "k") is False
        return
    with pytest.raises(ChantierError, match=r"board not taken over.*does not answer"):
        restart.take_over(git_dir, entry(seatless=True), "k")


@pytest.mark.parametrize(("seatless", "forge"), [(True, False), (True, True), (False, False)])
def test_serve_seat_takes_over_a_seatless_server_only(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, seatless: bool, forge: bool
) -> None:
    record: dict[str, Any] = {
        "pid": OLD_PID,
        "host": "127.0.0.1",
        "port": PORT,
        "version": __version__,
        "started": "2026-01-01T00:00:00Z",
    }
    if seatless:
        record["seatless"] = True
    path, bound = _prepare_board(repo, chantier, monkeypatch, (True, record, None))
    home = open_projects().home
    answer = {"board": True, "version": __version__, "served": open_projects().served.as_posix()}
    monkeypatch.setattr("chantier.board.command.probe", lambda *_a, **_k: answer)
    asked: list[str] = []

    def stop(host: str, port: int, key: str, op: str, timeout: float) -> Any:
        asked.append(op)
        state.remove_entry(home.git_dir, state.BOARD, OLD_PID)  # the stopped server's `finally`
        return 200, {"data": {"stopping": True}}

    monkeypatch.setattr(restart, "call_op", stop)
    monkeypatch.setattr("chantier.board.command.register_seat", lambda *_a, **_k: True)
    monkeypatch.setattr(procs, "alive", lambda _pid: False)
    flags = ["--forge-always"] if forge else []
    code, out, err = chantier("board", "--seat", "s-chief", "--port", 0, *flags)
    assert code == 0, err
    assert asked == (["board.stop"] if seatless else [])
    assert (len(bound) == 1) == seatless  # it serves itself, else it joins
    assert any(TOOK_OVER.format(pid=OLD_PID) in x for x in out) == seatless
    if seatless:
        written = json.loads(path.read_text("utf-8"))["board"]
        assert "seatless" not in written and written["seated"] is True
        assert written.get("forge") == ("always" if forge else None)


def test_the_seatless_watcher_tells_the_publication_lines_and_its_take_over(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = Repo.find()
    board = FakeBoard(found, entry(seatless=True))
    w = _watcher(monkeypatch, board, kind=SeatlessWatch)
    w.start()
    quiet = forge_times.quiet_s()
    _journal(found, "sync-resumed@1")
    assert w.poll(0.0) is None and w.poll(quiet) is None  # it wakes nothing
    _journal(found, TOLD[0], *PASSED)
    assert w.poll(quiet + 1) is None
    assert w.poll(2 * quiet + 1) == EVENTS
    assert [e["type"] for e in w.events] == TOLD[::-1] and w.cursor == 2 + len(PASSED)
    assert len(w.tell(2 * quiet + 1)) == len(TOLD) + 1  # the two lines, then still watching
    _seat(repo, OTHER)  # a Site Manager takes the seat, then the server
    board.running = entry(pid=PID + 1, seated=True)
    now = 2 * quiet + 1 + max(RETRY_S, SEAT_CHECK_S)
    assert w.poll(now) is None  # it never ends on the seat
    assert [after for after, _ in board.feeds] == [0, w.cursor]
    assert w.poll(now + quiet) == EVENTS
    took = SEATLESS_TOOK_OVER.format(project=w.project, pid=PID + 1)
    assert w.tell(now + quiet)[:-1] == [took] and board.spawned == []
    w.close()


def test_a_server_with_no_seat_holder_behind_it_is_no_take_over(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = Repo.find()
    board = FakeBoard(found, entry(seatless=True))
    w = _watcher(monkeypatch, board, kind=SeatlessWatch)
    w.start()
    assert w.poll(0.0) is None
    board.running = entry(pid=PID + 1)  # `webui`'s, say, after the Griller's died
    assert w.poll(RETRY_S) is None and w.poll(RETRY_S + forge_times.quiet_s()) is None
    assert [after for after, _ in board.feeds] == [0, 0] and w.look.take() == []
    w.close()


@pytest.mark.parametrize("case", ["key", "refused", "not_served", "stray", "silent"])
def test_the_seatless_watcher_s_ends_on_a_server_ask_for_no_stop(
    repo: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    found = Repo.find()
    board = FakeBoard(found, entry(seatless=True))
    w = _watcher(monkeypatch, board, kind=SeatlessWatch)
    if case == "stray":
        board.answers = PID + 1
    if case == "silent":
        board.transport = None
    w.start()
    if case in ("key", "refused", "not_served"):
        items: dict[str, Refusal | Refused] = {
            "key": Refusal("no", "key"),
            "refused": Refusal("no", "protocol"),
            "not_served": Refused("events", 404, "gone"),
        }
        board.feeds[0][1].extra = [items[case]]
    ended = next((t for t in range(int(3 * SILENT_S)) if w.poll(float(t)) == END), None)
    assert ended is not None
    (line,) = w.lines(END)
    assert "for an isolated Griller, grill on with no watcher" in line
    assert not [word for word in ("--no-seat", "taskkill", "kill ") if word in line]
    w.close()


def test_a_seat_of_another_project_of_the_surface_names_a_session(surface: Surface_) -> None:
    mine = Repo.find(project=str(surface.project))
    assert not seat_named(mine)
    other = surface.root / "projects" / "other" / "changes"
    other.mkdir(parents=True)
    (other / "seat.json").write_text('{"session": "s", "transcript": "t"}', encoding="utf-8")
    assert seat_named(mine)


@pytest.mark.parametrize("named", [True, False], ids=["seat-names-a-session", "seat-free"])
def test_a_lost_server_is_started_again_only_with_the_seat_free(
    repo: Path, monkeypatch: pytest.MonkeyPatch, named: bool
) -> None:
    found = Repo.find()
    board = FakeBoard(found, entry(seatless=True), starts=serving)
    w = _watcher(monkeypatch, board, kind=SeatlessWatch)
    w.start()
    assert w.poll(0.0) is None  # the link answered
    if named:
        _seat(repo, OTHER)
    board.running = None
    board.feeds[0][1].extra = [Linked(None, None, "reset")]
    assert w.poll(1.0) is None and w.poll(1.0 + RETRY_S) is None
    if not named:
        assert board.spawned == [feed.board_argv(found, None)]
        w.close()
        return
    assert board.spawned == [] and w.poll(1.0 + 2 * RETRY_S) is None
    assert w.poll(1.0 + RETRY_S + SILENT_S) == END
    command = autostart.watch_command(found, 0, seatless=True)
    line = SEATLESS_NO_LINK.format(project=w.project, watch=command)
    assert w.lines(END) == [line] and "--no-seat" in line
    w.close()


def test_a_seatless_watcher_with_nothing_to_tell_ends_after_two_hours(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = Repo.find()
    w = _watcher(monkeypatch, served(found), kind=SeatlessWatch)
    w.start()
    end = forge_times.idle_end_s()
    assert w.poll(0.0) is None and w.poll(end - 1) is None and w.poll(end) == IDLE
    command = autostart.watch_command(found, 0, seatless=True)
    assert w.lines(IDLE) == [SEATLESS_IDLE_END.format(project=w.project, watch=command)]
    w.close()


@pytest.mark.parametrize("kind", ["watcher", "seatless", None])
def test_a_seatless_watcher_is_a_watcher_for_the_writer_only(
    repo: Path, monkeypatch: pytest.MonkeyPatch, kind: str | None
) -> None:
    found, surface = Repo.find(), Surface()
    project = project_name(found)
    surface.projects, surface.events = {"p": found}, []
    make = lock.SeatlessLock if kind == "seatless" else lock.WatcherLock
    held = make(found.git_dir, project, ME)
    if kind:
        assert held.acquire()
    monkeypatch.setattr(autostart, "session_key", lambda: ME)
    _journal(found, "arrived@1")
    monkeypatch.setattr(state, "live_entry", lambda *_a: entry())
    surface._tell({"type": "sync-late@1"})
    mine = [ME] if kind == "watcher" else []
    assert lock.watchers(found.git_dir, project) == mine
    assert delivered(found, ME) == bool(mine)
    assert bool(arrival_lines(found)) == (kind != "watcher")  # untold: no watcher tells them
    assert bool(autostart.not_running_line(found)) == (kind != "watcher")
    assert surface.events[0][0] == ([found] if kind else [])
    held.release()


MARKS: dict[str, tuple[str, list[str]]] = {
    "claude": ("untested", []),
    "copilot": ("untested", []),
    "t3code": ("proved", ["proved", "untested", "untested", "untested"]),
}


def _words(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


@pytest.mark.parametrize("name", MARKS)
def test_only_the_watcher_row_is_opened_to_the_griller(name: str) -> None:
    rows = {r.capability: r for r in load_rows(name)}
    watch = rows["run-watcher"]
    assert "griller" in watch.roles and "griller" not in rows["run-board"].roles
    assert (watch.mark, [w.mark for w in watch.ways]) == MARKS[name]
    pull = {"copilot": watch.means, "t3code": watch.ways[-1].means if watch.ways else ()}
    assert all("no pull path" in " ".join(m) for host_name, m in pull.items() if host_name == name)


def test_the_cards_and_the_rules_name_the_seatless_watcher() -> None:
    references = SKILL / "references"
    card = _words(references / "griller-skill.md")
    topic = _words(references / "topics" / "griller-offline.md")
    assert "Start the board; only the Site Manager does." in card
    assert "Start the board or the watcher" not in card and "help griller-offline" in card
    named = (
        "offer",
        "no live planning sync",
        "take-over",
        "End and restart",
        "after the isolation test",
    )
    assert not [w for w in named if w not in topic]
    for text in (card, topic):  # every mention of `sync now` forbids it
        assert len(re.findall("sync now", text)) == len(re.findall(r"no `[^`]*sync now", text))
    for name in ("seat", "board"):
        assert "seatless watcher" in _words(references / "topics" / f"{name}.md")
    assert "a seatless watcher started" in _words(references / "topics" / "watcher.md")
    rules = _words(PLUGIN_ROOT / "CONSTITUTION.md")
    assert "or by a seatless watcher (`watch --no-seat`)" in rules
    assert "its second sender is that take-over" in rules
