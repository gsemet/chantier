"""The surface watch and `surface read`, on a surface of two projects with a fake board that
serves what the real one serves for "All projects": each important event once, nothing else, no
write in any project."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from api_client import settled
from conftest import Chantier, Surface
from forge_world import crs_of, write_batch
from watch_fakes import KEY, FakeBoard, entry

from chantier.board import overview, reads
from chantier.board.context import Context
from chantier.board.key import KeyFile, key_path, load_or_create
from chantier.board.projects import open_projects
from chantier.board.seats import Seats
from chantier.clients.tui.link import Event, Linked
from chantier.core import surface as surfaces
from chantier.core.errors import EXIT_USAGE
from chantier.forge import lock
from chantier.forge import times as forge_times
from chantier.forge.watch import END, EVENTS, IDLE
from chantier.forge.watch_lines import Ended
from chantier.forge.watch_reads import Rules
from chantier.forge.watch_surface import WAKE, SurfaceWatch

T = "2026-11-20T10:00:00Z"
SESSION = "chief-1"
NOT_DUE = "stack-ready-to-merge (delivery final, not due; to come: CR-2)"
MERGE = "is ready to merge"


def _crs(state: str = "working", **first: Any) -> list[dict[str, Any]]:
    crs = crs_of("alpha", state)
    crs[0].update(first)
    return crs


def _ask(n: int, text: str, read: str | None = None) -> dict[str, Any]:
    return {"id": f"A-{n}", "text": text, "sent": T, "read": read}


class Surface2:
    """`alpha` and `beta`, their batches as each test writes them, served by one board."""

    def __init__(self, surface: Surface, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = surface.root
        for name in ("alpha", "beta"):
            (self.root / "projects" / name / "changes").mkdir(parents=True)
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SESSION)
        monkeypatch.setenv("CHANTIER_HOST", "claude")
        projects = open_projects()
        load_or_create(projects.home)
        key = KeyFile(key_path(projects.home))
        self.ctx = Context(projects, key, Seats(projects), "t", lambda: None, None)

    def batch(self, crs: list[dict[str, Any]] | None = None, **fields: Any) -> None:
        name = fields.pop("name", "alpha")
        project = self.root / "projects" / name
        write_batch(project, "running", _crs() if crs is None else crs)
        path = project / "changes" / "4-batch" / "batch.json"
        data = json.loads(path.read_text(encoding="utf-8")) | fields
        path.write_text(json.dumps(data), encoding="utf-8")

    def close(self, *crs: str) -> None:
        """What `close` leaves of alpha: the record, and no batch folder's file."""
        changes = self.root / "projects" / "alpha" / "changes"
        (changes / "4-batch" / "batch.json").unlink()
        records = changes / "5-archives" / "batches"
        records.mkdir(parents=True, exist_ok=True)
        record = {"batch": "batch-01", "state": "closed", "crs": [{"cr": c} for c in crs]}
        (records / "batch-01.json").write_text(json.dumps(record), encoding="utf-8")

    def data(self) -> dict[str, Any]:
        settled(self.ctx)
        return overview.board_data(self.ctx)

    def watch(self, running: bool = True, start: bool = False, **kw: Any) -> SurfaceWatch:
        board = SurfaceBoardFake(self, entry() if running else None, **kw)
        home = surfaces.home(self.root)
        w = SurfaceWatch(home, Rules([], 0.0, None, False), board, start)
        self.board = board
        return w


class SurfaceFeed:
    def __init__(self, surface: Surface2, pid: int) -> None:
        self.surface, self.sent, self.linked, self.pid = surface, "", False, pid

    def drain(self) -> list[Any]:
        out: list[Any] = [] if self.linked else [Linked("ws", pid=self.pid)]
        self.linked = True
        data = self.surface.data()
        seen = json.dumps(data["projects"], sort_keys=True, default=str)
        if seen != self.sent:
            self.sent = seen
            out.append(Event("board", "board", data, None))
        return out

    def close(self) -> None:
        pass


class SurfaceBoardFake(FakeBoard):
    def __init__(self, surface: Surface2, running: Any, **kw: Any) -> None:
        super().__init__(surfaces.home(surface.root), running, **kw)
        self.surface = surface

    def link(self, entry: dict[str, Any], key: str, project: str, after: int) -> Any:
        return SurfaceFeed(self.surface, entry["pid"])


@pytest.fixture
def two(surface: Surface, monkeypatch: pytest.MonkeyPatch) -> Surface2:
    return Surface2(surface, monkeypatch)


class Run:
    """A started watch driven by a clock; `told()` is the next block's event lines."""

    def __init__(self, w: SurfaceWatch) -> None:
        self.w, self.now = w, 0.0
        self.start = w.start()

    def told(self) -> list[str]:
        quiet = forge_times.quiet_s()
        self.now += quiet + 1
        first = self.w.poll(self.now)
        self.now += quiet + 1
        reason = first or self.w.poll(self.now)
        if reason not in (EVENTS, IDLE):  # `IDLE`: told as the watch ends, no work left open
            assert reason is None, (reason, self.w.end and self.w.end.line)
            return []
        return (self.w.tell(self.now) if reason == EVENTS else self.w.lines(reason))[:-1]


def _blocked() -> list[dict[str, Any]]:
    return _crs(status="blocked", blocked_reason="no key", title="Import prices")


def _wait(type_: str) -> list[dict[str, Any]]:
    wait = {"id": "w1", "type": type_, "ref": "", "note": "Which way?", "since": T}
    return _crs(waits=[wait])


RELEASE = {"id": "CR-2", "status": "working", "kind": "release", "order": 1}
SOURCES: list[tuple[str, dict[str, Any], str]] = [
    ("block", {"crs": _blocked()}, 'alpha: CR-1 "Import prices" is blocked'),
    ("question", {"crs": _wait("answer")}, "alpha: CR-1"),
    ("approval", {"crs": _wait("approval")}, "waits for your approval"),
    ("merge", {"crs": _crs(status="ready")}, f"{MERGE} (1 of 1 in the merge order)"),
    ("end", {"crs": _crs("merged"), "status": "paused"}, "batch-01 ended, every CR of it"),
    ("budget", {"budget_usd": 5.0, "spent_usd": 6.0}, "batch-01 exceeded its budget ($6.00 of"),
    ("ask", {"asks": [_ask(1, "blocked batch-01 in a worktree")]}, "new ask for you (A-1)"),
    ("refused push", {"asks": [_ask(1, "CR-1: push b refused")]}, "on CR-1 (A-1)"),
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
    ("progress and heartbeat", {"heartbeat": T, "crs": _crs(round=2)}),
    (
        "a merged CR",
        {
            "crs": [
                *_crs(status="merged"),
            ],
            "asks": [_ask(1, "merged CR-1 x")],
        },
    ),
    ("an empty paused batch", {"crs": [], "status": "paused"}),
    ("released", {"asks": [_ask(1, "released CR-1 x")]}),
    ("started", {"asks": [_ask(1, "started CR-1 -> qa: why")]}),
    ("waits for", {"asks": [_ask(1, "CR-1 waits for qa: why")]}),
    ("not due", {"asks": [_ask(1, NOT_DUE)]}),
]


@pytest.mark.parametrize("batch", [q[1] for q in QUIET], ids=[q[0] for q in QUIET])
def test_what_does_not_matter_prints_nothing(two: Surface2, batch: dict[str, Any]) -> None:
    two.batch()
    run = Run(two.watch())
    two.batch(**batch)
    assert run.told() == []


REPEATS: list[tuple[str, str, dict[str, Any]]] = [
    ("merge", "ready-to-merge CR-1", {"crs": _crs(status="ready")}),
    ("block", "blocked 1-import-prices no key", {"crs": _blocked()}),
    ("question", "question CR-1 which way?", {"crs": _wait("answer")}),
    ("approval", "question CR-1 approve it", {"crs": _wait("approval")}),
    ("budget", "budget spent", {"budget_usd": 5.0, "spent_usd": 6.0}),
]


@pytest.mark.parametrize(("ask", "batch"), [r[1:] for r in REPEATS], ids=[r[0] for r in REPEATS])
def test_an_ask_that_repeats_an_event_is_told_once_with_it(
    two: Surface2, ask: str, batch: dict[str, Any]
) -> None:
    two.batch()
    run = Run(two.watch())
    two.batch(**batch, asks=[_ask(1, ask)])
    assert len(run.told()) == 1
    two.batch(asks=[_ask(1, ask)])  # the event gone: the ask is not told after it
    assert run.told() == []


def test_an_occurrence_is_told_again_and_an_old_one_never(two: Surface2) -> None:
    two.batch(asks=[_ask(1, "qa f 2 findings", read=T)])
    two.batch(name="beta", crs=_crs("merged"), status="paused")
    run = Run(two.watch())
    (line,) = run.told()  # what is open now: beta's end; not the ask already read
    assert "beta: batch-01 ended" in line
    two.batch(asks=[_ask(1, "x", read=T), _ask(2, "planning sync off", read=T)])
    assert "(A-2)" in run.told()[0]  # read before it was seen: told once
    two.batch(asks=[_ask(1, "x", read=T), _ask(2, "planning sync off"), _ask(3, "refused x")])
    assert "(A-3)" in run.told()[0]  # a second one, on its own
    two.batch(budget_usd=5.0, spent_usd=6.0)
    assert "budget" in run.told()[0]
    two.batch(budget_usd=10.0, spent_usd=6.0)
    assert run.told() == []
    two.batch(budget_usd=10.0, spent_usd=11.0)
    assert "budget" in run.told()[0]  # raised, then exceeded again
    two.batch(crs=_crs("merged"), status="paused")
    assert "batch-01 ended" in run.told()[0]
    two.close("CR-1", "CR-2")
    assert run.told() == []  # told at its pause, not at its close
    two.batch(crs=_crs("merged"), status="paused", id="batch-02")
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
    ("a due ask unread", {**QUIET_PAUSED, "asks": [_ask(1, "refused x")]}, WAKE),
    ("the ask read", {**QUIET_PAUSED, "asks": [_ask(1, "refused x", read=T)]}, IDLE),
    ("paused, nothing open", QUIET_PAUSED, IDLE),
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
    end = watch.lines(found)[-1]
    assert ("say nothing" if reason == WAKE else "no further wake") in end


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
    two.batch(crs=_blocked(), asks=[_ask(1, "blocked CR-1 no key"), _ask(2, "refused x")])
    code, lines, err = chantier("surface", "read")
    assert code == 0, err
    out = "\n".join(lines)
    assert "alpha: batch-01 running" in out and "beta: no batch" in out
    assert 'CR-1 "Import prices" [blocked]: ' in out and "ask A-2 of batch-01: refused x" in out
    assert "ask A-1" not in out and "waits for you" in out
    monkeypatch.chdir(two.root / "projects" / "beta")
    assert chantier("--project", "alpha", "surface", "read")[1] == lines


@pytest.mark.parametrize(
    "flags",
    [("--surface", "--after", "0"), ("--surface", "--once"), ("--start-board",)],
    ids=" ".join,
)
def test_the_surface_watch_takes_no_project_watchers_flag(
    two: Surface2, chantier: Chantier, flags: tuple[str, ...]
) -> None:
    code, _, err = chantier("watch", *flags)
    assert code == EXIT_USAGE and "--surface" in err
