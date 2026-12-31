"""The Foreman's watcher: a `watch` run by the session the running or paused batch records as its
Foreman reads only that batch's merge, red-CI, conflict and wait-met lines, starts no server and
never ends on the seat; the `watch: not running` line and `status` name it. Then CR-535's net, for
either watcher: a `prs.get` read through the server when the forge reader may have missed a merge.
No test
sleeps."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import Chantier
from forge_world import BOARD_LINE, CYCLE, QUIET
from test_watch_stream import IDLE_S, paused_crs, seat_of_another
from watch_fakes import FakeBoard, served

from chantier import __version__
from chantier.board.projects import project_name
from chantier.board.seats import SEAT_CHECK_S
from chantier.connectors import UNCLAIMED
from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import autostart, journal, lock, watch_lines
from chantier.forge import times as forge_times
from chantier.forge.autostart import watch_command
from chantier.forge.feed import Board
from chantier.forge.lines import watch_lines as status_watch_lines
from chantier.forge.schemas import merged_text, red_text
from chantier.forge.schemas_forge import conflict_event, conflict_text
from chantier.forge.times import STALE_CYCLES
from chantier.forge.watch import END, EVENTS, IDLE, SEAT, Watch
from chantier.forge.watch_lines import Ended
from chantier.forge.watch_reads import Rules

KINDS = 5  # then the "still watching" line
FM, SM = "fm-1", "sm-1"
BATCH = "batch-01"
MERGED = {
    "type": "merged@1",
    "batch": BATCH,
    "cr": "CR-1",
    "pr": "P",
    "into": "main",
    "into_cr": None,
    "merged_at": "t",
}
RED = journal.red_event(BATCH, "CR-1", "P", "c" * 40)
CONFLICT = conflict_event(BATCH, "CR-1", "P", "d" * 40)
MET = {
    "type": "wait-cleared@1",
    "batch": BATCH,
    "cr": "CR-1",
    "wait": "w1",
    "wait_type": "pipeline",
    "ref": "abc",
    "seen_at": "t",
}
SLOT = {
    "type": "surface-slot@1",
    "project": "p",
    "batch": BATCH,
    "cr": "CR-1",
    "until": "2030-01-01T10:03:00Z",
    "from": "q CR-2",
}
ARRIVED = {
    "type": "arrived@1",
    "project": "p",
    "folder": "1-inbox/x",
    "stage": "inbox",
    "before": None,
    "via": "pull",
    "upstream": None,
}
CONFIG = {"type": "config@1", "key": "batch.slots", "old": 1, "new": 2, "batch": None}
OTHER_BATCH = {**MERGED, "batch": "batch-02"}
WAKING: list[dict[str, Any]] = [MERGED, RED, CONFLICT, MET, SLOT]
QUIETLY: list[dict[str, Any]] = [BOARD_LINE, CONFIG, OTHER_BATCH, {**CONFLICT, "batch": "batch-02"}]


def write_batch(
    repo: Path,
    status: str,
    crs: list[dict[str, Any]],
    foreman: str | None = FM,
    steering: str | None = None,
) -> None:
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    data = {"id": BATCH, "status": status, "crs": crs, "foreman_transcript": foreman}
    if steering:
        data["steering"] = steering
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")


def watcher(
    repo: Path, mp: pytest.MonkeyPatch, board: FakeBoard | None = None, **rules: Any
) -> Watch:
    mp.setattr(autostart, "session_key", lambda: FM)
    found = Repo.find()
    return Watch(found, 0, __version__, Rules(stream=True, **rules), board or served(found))


@pytest.mark.parametrize("status", ["running", "paused"])
def test_the_foremans_watcher_tells_its_batchs_four_kinds_and_runs_on(
    repo: Path, monkeypatch: pytest.MonkeyPatch, status: str
) -> None:
    write_batch(repo, status, paused_crs("open"))
    w = watcher(repo, monkeypatch)
    found, told = w.repo, []
    for t in range(80):
        if t in (0, 40):  # the quiet lines in the same window move the cursor, say nothing
            lines = [*QUIETLY, *WAKING] if t == 0 else [{**MERGED, "cr": "CR-2"}]
            journal.append(found, lines, "forge")
            journal.append(found, [ARRIVED], "plansync")
        if t == SEAT_CHECK_S + 5:
            seat_of_another(repo)  # another session's seat does not end it
        reason = w.poll(float(t))
        assert reason in (None, EVENTS)
        if reason == EVENTS:
            told.append(w.tell(float(t)))
    w.close()
    first, second = told
    assert first[:3] == [merged_text(MERGED), red_text(RED), conflict_text(CONFLICT)]
    assert len(first) == KINDS + 2 and first[-2].startswith("state: ")
    assert first[3].startswith("forge saw pipeline met: CR-1 w1")
    assert first[4].startswith("surface slot free for p: take CR-1 before ")
    assert second[0].startswith("forge saw merged: CR-2") and "still watching" in second[-1]
    assert second[-1].endswith(f"{watch_command(found, w.cursor, True)})") and w.cursor > len(first)


@pytest.mark.parametrize("case", ["other", "closed", "direct"])
def test_the_foremans_watcher_ends_with_its_line_when_the_batch_no_longer_records_it(
    repo: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    write_batch(repo, "running", paused_crs("open"))
    w = watcher(repo, monkeypatch)
    ended = None
    for t in range(3 * SEAT_CHECK_S):
        if t == SEAT_CHECK_S + 1:
            write_batch(
                repo,
                "closed" if case == "closed" else "running",
                paused_crs("open"),
                {"other": "fm-2", "direct": None}.get(case, FM),
            )
        if reason := w.poll(float(t)):
            ended = reason
            break
    assert ended == END and w.code(END) == 0
    want = watch_lines.FOREMAN_CLOSED if case == "closed" else watch_lines.FOREMAN_OTHER
    assert w.lines(END) == [want.format(batch=BATCH)]
    w.close()


def test_the_foremans_watcher_of_a_paused_batch_with_no_pr_open_ends_at_the_idle_period(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(forge_times.TEST_ENV, f"{CYCLE:g}:{QUIET:g}:{IDLE_S}")
    write_batch(repo, "paused", paused_crs("merged"))
    w = watcher(repo, monkeypatch)
    ended = next((t for t in range(5 * IDLE_S) if w.poll(float(t))), None)
    assert ended == IDLE_S and w.poll(float(ended)) == IDLE
    assert w.lines(IDLE)[-1].startswith(f"watch: no event for {BATCH} in 2 h; the Foreman's")
    assert w.lines(EVENTS)[-1].startswith(f"watch: {BATCH} still running: for the Foreman")
    w.close()


def test_the_foremans_watcher_starts_no_server_and_ends_at_once_with_no_server(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_batch(repo, "running", paused_crs("open"))
    found = Repo.find()
    board = FakeBoard(found)
    w = watcher(repo, monkeypatch, board)
    with pytest.raises(Ended) as e:
        w.start()
    assert board.spawned == [] and "timer is the Foreman's wake" in e.value.line
    assert e.value.line == watch_lines.FOREMAN_NO_SERVER.format(project=project_name(found))
    w.close()


@pytest.mark.parametrize("status", ["running", "paused"])
@pytest.mark.parametrize("session", [FM, SM])
def test_the_not_running_line_and_the_status_line_name_the_foremans_watcher(
    repo: Path, monkeypatch: pytest.MonkeyPatch, status: str, session: str
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    monkeypatch.setattr(autostart, "session_key", lambda: session)
    write_batch(repo, status, paused_crs("open"))
    found = Repo.find()
    command = watch_command(found, 0)
    assert command.endswith(" --stream")
    if session == FM:
        assert autostart.not_running_line(found) == [
            f"watch: not running: for the Foreman, start in the background: {command}"
        ]
        return
    assert autostart.not_running_line(found)[0].startswith(
        "watch: not running: for the Site Manager"
    )
    d = autostart.open_record(found)
    assert d is not None
    assert "foreman watch: not running" in status_watch_lines(found, d)
    held = lock.WatcherLock(found.git_dir, project_name(found), FM)
    assert held.acquire()
    assert "foreman watch: running" in status_watch_lines(found, d)
    held.release()
    write_batch(repo, status, paused_crs("open"), None)  # direct mode: no such line
    d = autostart.open_record(found)
    assert d is not None
    assert not any(x.startswith("foreman watch:") for x in status_watch_lines(found, d))


@pytest.mark.parametrize("steering", ["direct", "foreman"])
def test_a_direct_batch_never_records_a_foremans_watcher(
    repo: Path, monkeypatch: pytest.MonkeyPatch, steering: str
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    monkeypatch.setattr(autostart, "session_key", lambda: FM)
    write_batch(repo, "running", paused_crs("open"), FM, steering)
    found = Repo.find()
    line = autostart.not_running_line(found)[0]
    assert line.startswith("watch: not running: for the Site Manager") == (steering == "direct")
    assert (autostart.foreman_batch(found) is None) == (steering == "direct")


@pytest.mark.parametrize(("epoch", "code"), [(1, 0), (0, 1)])
def test_order_merged_as_the_foreman_on_a_paused_batch_needs_the_current_epoch(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    epoch: int,
    code: int,
) -> None:
    cr = open_batch(repo, chantier, monkeypatch, "Alpha")[0]
    data = record(repo)
    data["status"] = "paused"
    write_record(repo, data)
    assert (chantier("order", "merged", cr, "--epoch", epoch)[0] == 0) == (code == 0)
    assert (record(repo)["crs"][0]["status"] == "merged") == (code == 0)


# CR-535: the watcher's net, a `prs.get` read through the server (the fake's `prs`, `asked`)

PR1 = "https://github.com/o/r/pull/7"
CHECK = "watch: forge check: CR-1 " + PR1 + " merged on the forge at t "


def prs_row(into_cr: str | None = None) -> dict[str, Any]:
    into = {"branch": "chantier/b/cr-2", "cr": into_cr} if into_cr else {"branch": "main"}
    return {"cr": "CR-1", "pr": PR1, "why": "merged", "merged_at": "t", "merged_into": into,
            "landed_with": None}  # fmt: skip


def prs_answer(**data: Any) -> tuple[int, dict[str, Any]]:
    data = {"batch": "batch-01", "rows": [prs_row()], "closed": False, "error": None} | data
    return 200, {"ok": True, "status": 200, "data": data, "error": None}


NOT_MADE = "watch: forge check not made: "
# (the case, what the read answers, the net's lines at the IDLE end)
TOLD = CHECK + "into main, not recorded: check the forge, then order merged CR-1 --epoch <n>"
NETS: list[Any] = [
    ("merged", prs_answer(), [TOLD]),
    ("into a CR", prs_answer(rows=[prs_row("CR-2")]), [CHECK + "into CR-2's branch, not "
     "recorded: check the forge: not landed, tell the user, record nothing until CR-2 lands"]),
    ("record has it", prs_answer(), []),
    ("no row", prs_answer(rows=[]), []),
    ("closed", prs_answer(closed=True), []),
    ("no server", prs_answer(rows=[]), [NOT_MADE + "no live recorded server"]),
    ("timeout", TimeoutError(), [NOT_MADE + "the server at 127.0.0.1:1 did not answer in 30 s"]),
    ("refused", (401, {"ok": False, "error": "bad key"}),
     [NOT_MADE + "the server refused: bad key"]),
    ("forge", prs_answer(error="gh: not found"),
     [NOT_MADE + "the forge read failed: gh: not found"]),
    ("skipped", prs_answer(error="skipped: merged@1: bad field"), [TOLD]),
    ("unclaimed", prs_answer(error=UNCLAIMED.format(link="https://x/1")),
     [TOLD, NOT_MADE + UNCLAIMED.format(link="https://x/1")]),
]  # fmt: skip


@pytest.mark.parametrize(("case", "answer", "net"), NETS, ids=[c[0] for c in NETS])
def test_the_net_tells_at_the_idle_end_a_merge_the_record_lacks_or_why_it_could_not_ask(
    repo: Path, monkeypatch: pytest.MonkeyPatch, case: str, answer: Any, net: list[str]
) -> None:
    monkeypatch.setenv("CHANTIER_FORGE_TEST_TIMES", f"{int(CYCLE)}:{int(QUIET)}:30")
    crs = [{"id": f"CR-{n}", "status": "working", "order": n, "pr": None} for n in (1, 2)]
    crs[0]["status"] = "merged" if case == "record has it" else "working"
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True)
    data = {"id": "batch-01", "status": "paused", "crs": crs}
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    found = Repo.find()
    board = served(found)
    board.answer_prs = answer
    w = Watch(found, 0, __version__, board=board)
    reason = next(r for t in range(60) if (r := w.poll(board.clock() + t)) is not None)
    assert (reason, board.asked) == (IDLE, [])  # the 30 s idle end comes before the first wake's
    if case == "no server":
        board.running = None
    out = w.lines(reason)
    w.close()
    assert [x for x in out if x.startswith("watch: forge check")] == net  # told once
    assert out[-1].startswith("watch: no event for ") and len(board.asked) == (case != "no server")


# (the forge reader's entry: None for none, else its fields, the age of this project's read and, for
# other test times, their value and stale bound; whether a wake asks)
HUBS: list[Any] = [(None, True), ({"idle": True}, True), ({}, False), ({"age": 200}, True),
                   ({"age": 100, "times": "20:20:7200:600", "bound": 600}, False),
                   ({"age": 100, "times": "20:20:7200:90", "bound": 90}, True),
                   ({"age": 100, "times": "20:20:7200"}, True)]  # fmt: skip
IDS = ["no-reader", "idle", "recent read", "old read", "in 4th", "past 4th", "3 fields"]


@pytest.mark.parametrize("stream", [True, False], ids=["stream", "plain"])
@pytest.mark.parametrize(("reader", "asks"), HUBS, ids=IDS)
def test_a_wake_asks_only_while_the_hubs_read_is_stale_and_never_tells_a_merge_twice(
    repo: Path, monkeypatch: pytest.MonkeyPatch, reader: dict[str, Any] | None, asks: bool,
    stream: bool,
) -> None:  # fmt: skip
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True)
    crs = [{"id": "CR-1", "status": "ready", "order": 0, "pr": PR1}]
    data = {"id": "batch-01", "status": "running", "crs": crs}
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    found = Repo.find()
    board = served(found)
    board.answer_prs = prs_answer()
    if reader is not None:
        if "times" in reader:
            monkeypatch.setenv(forge_times.TEST_ENV, reader["times"])
        at = clock.after(-reader.get("age", 0))
        board.hub_entry = {"pid": 1, "idle": reader.get("idle", False),
                           "projects": {found.root.name: {"read_at": at}}}  # fmt: skip
    w = Watch(found, 0, __version__, Rules(stream=stream), board)
    told: list[str] = []
    spacing = (reader or {}).get("bound", STALE_CYCLES * CYCLE)
    for t in range(int(3 * spacing) + 1):  # three spacings: three asks when stale
        board.now = float(t)
        if w.poll(float(t)) == EVENTS:
            told += w.tell(float(t))
    assert board.asked == ([n * spacing for n in (1, 2, 3)] if asks else [])  # none at its start
    held = w.net.take() if not stream else []
    w.close()
    assert sum(x.startswith(CHECK) for x in [*told, *held]) == (1 if asks else 0)


def test_the_net_asks_nothing_at_an_events_end_a_seat_end_an_end_or_in_once(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = Repo.find()
    board = served(found)
    w = Watch(found, 0, __version__, board=board)
    w.net.at = 0.0  # a check just made: no wake asks
    assert w.poll(0.0) is None
    for reason in (EVENTS, SEAT, END):
        w.lines(reason)
    w.close()

    def never(*_a: object) -> None:
        raise AssertionError("the net asked")

    monkeypatch.setattr(FakeBoard, "prs", never)
    monkeypatch.setattr(Board, "prs", never)
    assert board.asked == [] and chantier("watch", "--once", "--after", "0")[0] == 0


def test_the_foremans_watcher_tells_a_merge_its_net_finds_at_once_and_not_again_at_its_end(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    idle = int(2 * STALE_CYCLES * CYCLE) - 1  # after its first wake's check, before its second
    monkeypatch.setenv("CHANTIER_FORGE_TEST_TIMES", f"{int(CYCLE)}:{int(QUIET)}:{idle}")
    crs = [{"id": "CR-1", "status": "working", "order": 0, "pr": None}]
    write_batch(repo, "paused", crs)  # no PR to follow: it ends on idle
    board = served(Repo.find())
    board.answer_prs = prs_answer()
    w = watcher(repo, monkeypatch, board)
    wake = STALE_CYCLES * CYCLE  # the forge reader's read is stale: the net asks at its first wake
    assert w.poll(0.0) is None and w.poll(wake - 1) is None
    board.now = wake
    assert w.poll(wake) == EVENTS
    first = w.tell(wake)
    assert first[0].startswith(CHECK) and first[0].endswith("order merged CR-1 --epoch <n>")
    reason = next(r for t in range(int(wake) + 1, 200) if (r := w.poll(float(t))) is not None)
    board.now = float(idle)
    out = w.lines(reason)
    w.close()
    assert reason == IDLE and board.asked == [wake, float(idle)]
    assert not any(x.startswith("watch: forge check") for x in out)
    assert out[-1].startswith("watch: no event for ") and "the Foreman's watcher ended" in out[-1]
