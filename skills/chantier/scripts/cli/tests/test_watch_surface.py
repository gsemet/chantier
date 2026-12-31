"""The surface watch and `surface read`, on the surface of `surface_fakes`: each important event
once, nothing else, no write in any project."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from conftest import SKILL, Chantier, Surface
from surface_fakes import MERGE, NOT_DUE, SESSION, Run, Surface2, T, batch_ask, batch_crs
from watch_fakes import KEY, entry

from chantier.board import reads
from chantier.clients.tui.link import Linked
from chantier.commands.surface_read import HEARD
from chantier.core.errors import EXIT_USAGE
from chantier.forge import lock
from chantier.forge import times as forge_times
from chantier.forge.watch import END, EVENTS, IDLE, RETRY_S, SILENT_S
from chantier.forge.watch_lines import SURFACE_NO_LINK, Ended
from chantier.forge.watch_surface import WAKE, SurfaceWatch


@pytest.fixture
def two(surface: Surface, monkeypatch: pytest.MonkeyPatch) -> Surface2:
    return Surface2(surface, monkeypatch)


def _blocked() -> list[dict[str, Any]]:
    return batch_crs(status="blocked", blocked_reason="no key", title="Import prices")


def _wait(type_: str) -> list[dict[str, Any]]:
    wait = {"id": "w1", "type": type_, "ref": "", "note": "Which way?", "since": T}
    return batch_crs(waits=[wait])


RELEASE = {"id": "CR-2", "status": "working", "kind": "release", "order": 1}
SOURCES: list[tuple[str, dict[str, Any], str]] = [
    ("block", {"crs": _blocked()}, 'alpha: CR-1 "Import prices" is blocked'),
    ("question", {"crs": _wait("answer")}, "alpha: CR-1"),
    ("approval", {"crs": _wait("approval")}, "waits for your approval"),
    ("merge", {"crs": batch_crs(status="ready")}, f"{MERGE} (1 of 1 in the merge order)"),
    ("end", {"crs": batch_crs("merged"), "status": "paused"}, "batch-01 ended, every CR of it"),
    ("budget", {"budget_usd": 5.0, "spent_usd": 6.0}, "batch-01 exceeded its budget ($6.00 of"),
    ("ask", {"asks": [batch_ask(1, "blocked batch-01 in a worktree")]}, "new ask for you (A-1)"),
    ("refused push", {"asks": [batch_ask(1, "CR-1: push b refused")]}, "on CR-1 (A-1)"),
]


@pytest.mark.parametrize(("batch", "said"), [s[1:] for s in SOURCES], ids=[s[0] for s in SOURCES])
def test_each_source_is_told_once_with_its_project_and_a_link(
    two: Surface2, batch: dict[str, Any], said: str
) -> None:
    two.batch()
    run = Run(two.watch())
    assert run.told() == []
    two.batch(**batch)
    (line,) = run.told()
    assert said in line and line.startswith("watch: alpha: ")
    assert "?p=alpha&v=batch&b=batch-01" in line or "https://github.com/" in line
    assert KEY + "=" not in line and "#" not in line
    assert run.told() == []
    assert Run(two.watch()).told() == []  # a restarted watch repeats nothing
    data = two.data()
    alpha = next(p for p in data["projects"] if p["id"] == "alpha")
    assert {n["kind"] for n in alpha["needs_you"]} <= {"question", "approval", "merge", "blocked"}
    shown = reads.for_read_key(two.ctx, data)["projects"]
    assert not any("text" in e for p in shown for e in p["surface_events"])


QUIET: list[tuple[str, dict[str, Any]]] = [
    ("progress and heartbeat", {"heartbeat": T, "crs": batch_crs(round=2)}),
    (
        "a merged CR",
        {
            "crs": [
                *batch_crs(status="merged"),
            ],
            "asks": [batch_ask(1, "merged CR-1 x")],
        },
    ),
    ("an empty paused batch", {"crs": [], "status": "paused"}),
    ("released", {"asks": [batch_ask(1, "released CR-1 x")]}),
    ("started", {"asks": [batch_ask(1, "started CR-1 -> qa: why")]}),
    ("waits for", {"asks": [batch_ask(1, "CR-1 waits for qa: why")]}),
    ("not due", {"asks": [batch_ask(1, NOT_DUE)]}),
]


@pytest.mark.parametrize("batch", [q[1] for q in QUIET], ids=[q[0] for q in QUIET])
def test_what_does_not_matter_prints_nothing(two: Surface2, batch: dict[str, Any]) -> None:
    two.batch()
    run = Run(two.watch())
    two.batch(**batch)
    assert run.told() == []


REPEATS: list[tuple[str, str, dict[str, Any]]] = [
    ("merge", "ready-to-merge CR-1", {"crs": batch_crs(status="ready")}),
    ("block", "blocked 1-import-prices no key", {"crs": _blocked()}),
    ("question", "question CR-1 which way?", {"crs": _wait("answer")}),
    ("approval", "question CR-1 approve it", {"crs": _wait("approval")}),
    ("budget", "budget spent", {"budget_usd": 5.0, "spent_usd": 6.0}),
    # a number further in the text is no CR
    (
        "merge with a gap",
        "ready-to-merge CR-1 u gaps: not run on 2 hosts",
        {"crs": batch_crs(status="ready")},
    ),
]


@pytest.mark.parametrize(("ask", "batch"), [r[1:] for r in REPEATS], ids=[r[0] for r in REPEATS])
def test_an_ask_that_repeats_an_event_is_told_once_with_it(
    two: Surface2, ask: str, batch: dict[str, Any]
) -> None:
    two.batch()
    run = Run(two.watch())
    two.batch(**batch, asks=[batch_ask(1, ask)])
    assert len(run.told()) == 1
    two.batch(asks=[batch_ask(1, ask)])  # the event gone: the ask is not told after it
    assert run.told() == []


def test_an_occurrence_is_told_again_and_an_old_one_never(two: Surface2) -> None:
    two.batch(asks=[batch_ask(1, "qa f 2 findings", read=T)])
    two.batch(name="beta", crs=batch_crs("merged"), status="paused")
    run = Run(two.watch())
    (line,) = run.told()  # what is open now: beta's end; not the ask already read
    assert "beta: batch-01 ended" in line
    two.batch(asks=[batch_ask(1, "x", read=T), batch_ask(2, "planning sync off", read=T)])
    assert "(A-2)" in run.told()[0]  # read before it was seen: told once
    two.batch(
        asks=[
            batch_ask(1, "x", read=T),
            batch_ask(2, "planning sync off"),
            batch_ask(3, "refused x"),
        ]
    )
    assert "(A-3)" in run.told()[0]  # a second one, on its own
    two.batch(budget_usd=5.0, spent_usd=6.0)
    assert "budget" in run.told()[0]
    two.batch(budget_usd=10.0, spent_usd=6.0)
    assert run.told() == []
    two.batch(budget_usd=10.0, spent_usd=11.0)
    assert "budget" in run.told()[0]  # raised, then exceeded again
    two.batch(crs=batch_crs("merged"), status="paused")
    assert "batch-01 ended" in run.told()[0]
    two.close("CR-1", "CR-2")
    assert run.told() == []  # told at its pause, not at its close
    two.batch(crs=batch_crs("merged"), status="paused", id="batch-02")
    assert "batch-02 ended" in run.told()[0]


def test_a_batch_closed_between_two_reads_is_told_and_one_closed_before_is_not(
    two: Surface2,
) -> None:
    two.batch()
    run = Run(two.watch())
    run.told()
    two.close("CR-1", "CR-2")
    assert "5-archives" not in (line := run.told()[0])
    assert "batch-01 ended" in line
    (lock := Path(two.root / ".git" / "chantier" / "surface-watch" / f"{SESSION}.json")).unlink()
    assert not lock.exists()
    assert Run(two.watch()).told() == []  # closed before this first start


QUIET_PAUSED: dict[str, Any] = {"status": "paused", "crs": []}
OPEN_CASES: list[tuple[str, dict[str, Any], str]] = [
    ("running", {}, WAKE),
    ("paused with an open PR", {"status": "paused"}, WAKE),
    ("a due ask unread", {**QUIET_PAUSED, "asks": [batch_ask(1, "refused x")]}, WAKE),
    ("the ask read", {**QUIET_PAUSED, "asks": [batch_ask(1, "refused x", read=T)]}, IDLE),
    ("paused, nothing open", QUIET_PAUSED, IDLE),
    (
        "an ask of an ended CR unread",
        {"status": "paused", "crs": batch_crs("merged"), "asks": [batch_ask(1, "blocked CR-1 x")]},
        IDLE,
    ),
]


@pytest.mark.parametrize(
    ("batch", "reason"), [c[1:] for c in OPEN_CASES], ids=[c[0] for c in OPEN_CASES]
)
def test_it_wakes_every_ten_minutes_while_work_is_open_and_else_ends_at_once(
    two: Surface2, batch: dict[str, Any], reason: str
) -> None:
    two.batch(**batch)
    watch = two.watch()
    watch.start()
    step = forge_times.quiet_s() + 1
    found = watch.poll(0.0) or watch.poll(step)
    if reason == WAKE:
        if found == EVENTS:  # the open events first
            watch.tell(step)
            found = None
        assert found is None
        found = watch.poll(step + forge_times.SURFACE_WAKE_S)
    assert found == reason
    lines = watch.lines(found)
    assert ("say nothing" if reason == WAKE else "no further wake") in lines[-1]
    assert not any("(A-1)" in x for x in lines)


def _clocked(w: SurfaceWatch, clock: list[float]) -> SurfaceWatch:
    w.wall = lambda: clock[0]
    return w


def test_after_a_relayed_go_it_watches_until_that_batch_opens(two: Surface2) -> None:
    two.batch(**QUIET_PAUSED)
    clock, step = [1000.0], forge_times.quiet_s() + 1
    w = _clocked(two.watch(await_batch=("alpha", None)), clock)
    w.start()
    assert w.poll(0.0) is None and w.poll(step) is None  # no work open, one awaited
    assert w.poll(step + forge_times.SURFACE_WAKE_S) == WAKE
    w.close()
    for later, reason in ((0.0, None), (forge_times.AWAIT_BATCH_S, IDLE)):
        clock[0] = 1000.0 + later  # started again by the printed command: the time has not moved
        w = _clocked(two.watch(), clock)
        w.start()
        assert (w.poll(0.0) or w.poll(step)) == reason
        w.close()


def test_a_running_watch_takes_up_an_awaited_batch_and_stops_once_it_opened(two: Surface2) -> None:
    two.batch(**QUIET_PAUSED)
    w = two.watch()
    w.start()
    with pytest.raises(Ended) as ended:
        two.watch(await_batch=("alpha", None)).start()
    assert "already runs" in str(ended.value) and ended.value.code == 0
    step = forge_times.quiet_s() + 1
    assert w.poll(0.0) is None and w.poll(step) is None
    two.batch()  # it opens
    assert w.poll(2 * step) is None
    two.batch(**QUIET_PAUSED)  # and pauses with nothing open: nothing is awaited any more
    assert w.poll(3 * step) == IDLE
    w.close()


def test_a_go_relayed_while_a_batch_runs_is_awaited_no_longer_than_it_runs(two: Surface2) -> None:
    two.batch()
    w = two.watch(await_batch=("alpha", "batch-01"))
    w.start()
    step = forge_times.quiet_s() + 1
    assert w.poll(0.0) is None and w.poll(step) is None
    two.batch(**QUIET_PAUSED)  # the go joined it, and it pauses with nothing open
    assert w.poll(2 * step) == IDLE
    w.close()


def test_a_lost_board_with_a_seat_named_ends_in_the_surfaces_own_words(
    two: Surface2, monkeypatch: pytest.MonkeyPatch
) -> None:
    two.batch()
    w = two.watch()
    w.start()
    assert w.poll(0.0) is None
    seat = two.root / "projects" / "alpha" / "changes" / "seat.json"
    seat.write_text('{"session": "s", "transcript": "t"}', encoding="utf-8")
    two.board.running = None
    monkeypatch.setattr(w.feed, "drain", lambda: [Linked(None, None, "reset")])
    assert w.poll(1.0) is None and w.poll(1.0 + RETRY_S) is None
    assert w.poll(1.0 + RETRY_S + SILENT_S) == END
    (line,) = w.lines(END)
    assert line.startswith(SURFACE_NO_LINK.partition("{")[0]) and "watch --surface" in line
    w.close()


def test_a_streamed_watch_wakes_its_session_and_runs_on(two: Surface2) -> None:
    two.batch()
    watch = two.watch()
    watch.stream = True
    run = Run(watch)
    run.told()
    later = run.now + forge_times.SURFACE_WAKE_S
    assert watch.poll(later) == EVENTS
    (line,) = watch.tell(later)
    assert "say nothing" in line and "still watching" in line
    assert watch.poll(later + forge_times.SURFACE_WAKE_S - 1) is None


def _files(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in (root / "projects").rglob("*")
        if p.is_file() and "/.repo/" not in p.as_posix()
    }


def test_it_takes_no_seat_writes_nothing_and_starts_a_board_only_on_the_yes(
    two: Surface2,
) -> None:
    two.batch(crs=_blocked())
    before = _files(two.root)
    w = two.watch(running=False)
    with pytest.raises(Ended) as ended:
        w.start()
    assert "ask the user once" in str(ended.value) and "--start-board" in str(ended.value)
    assert two.board.spawned == []
    w.close()
    w = two.watch(running=False, start=True, starts=lambda b: setattr(b, "running", entry()))
    run = Run(w)
    assert "started the board" in run.start[0] and "--seatless" in two.board.spawned[0]
    assert len(run.told()) == 1 and two.board.registered == []
    two.board.running = None  # the board gone, and a start allowed again
    assert run.w.poll(run.now + 60) != END
    w.close()
    assert _files(two.root) == before


TAKEN = 5555  # the PID of the server a seat holder's watcher started


def test_it_links_to_the_board_taken_over_and_leaves_a_projects_watcher_alone(
    two: Surface2,
) -> None:
    project = lock.WatcherLock(two.root / ".git", "alpha", "site-manager-session")
    assert project.acquire()
    two.batch()
    run = Run(two.watch())
    two.batch(crs=_blocked())
    assert len(run.told()) == 1 and project.held
    two.board.running = entry(pid=TAKEN)  # a seat holder's watcher took the server over
    assert run.told() == [] and run.w.pid == TAKEN
    run.w.close()
    assert lock.watchers(two.root / ".git", "alpha") == ["site-manager-session"]
    project.release()


def test_surface_read_names_each_item_with_its_link_whatever_the_project(
    two: Surface2, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    two.batch(crs=_blocked(), asks=[batch_ask(1, "blocked CR-1 no key"), batch_ask(2, "refused x")])
    code, lines, err = chantier("surface", "read")
    assert code == 0, err
    out = "\n".join(lines)
    assert "alpha: batch-01 running" in out and "beta: no batch" in out
    assert 'CR-1 "Import prices" [blocked]: ' in out and "ask A-2 of batch-01: refused x" in out
    assert "ask A-1" not in out and "waits for you" in out and HEARD not in out
    done = batch_ask(3, "ready-to-merge CR-1", read=T)
    two.batch(crs=batch_crs("merged"), asks=[done])
    assert "ask A-3" not in "\n".join(chantier("surface", "read")[1])
    two.batch(crs=_blocked(), asks=[batch_ask(2, "refused x", read=T)])
    out = "\n".join(chantier("surface", "read")[1])
    assert out.index(HEARD) < out.index("ask A-2 of batch-01: refused x")
    two.batch(crs=_blocked(), asks=[batch_ask(1, "blocked CR-1 no key"), batch_ask(2, "refused x")])
    lines = chantier("surface", "read")[1]
    monkeypatch.chdir(two.root / "projects" / "beta")
    assert chantier("--project", "alpha", "surface", "read")[1] == lines


@pytest.mark.parametrize(
    "flags",
    [
        ("--surface", "--after", "0"),
        ("--surface", "--once"),
        ("--start-board",),
        ("--await-batch", "alpha"),
        ("--surface", "--await-batch", "gamma"),
    ],
    ids=" ".join,
)
def test_the_surface_watch_takes_no_project_watchers_flag(
    two: Surface2, chantier: Chantier, flags: tuple[str, ...]
) -> None:
    code, _, err = chantier("watch", *flags)
    said = "no project gamma" if "gamma" in flags else "--surface"
    assert code == EXIT_USAGE and said in err


def test_a_push_the_site_manager_judges_not_legitimate_is_recorded_as_an_ask() -> None:
    """The Chief of Staff's watch hears of it by the ask (D22)."""
    page = (SKILL / "references" / "topics" / "refused-push-site-manager-more.md").read_text(
        encoding="utf-8"
    )
    (line,) = [x for x in page.splitlines() if x.startswith("- Not legitimate")]
    assert '`$CHANTIER asks "<question>"`' in line
