"""The commands that show the planning sync (spec CR-404 C.9, C.10): `sync`, `sync now`,
`status`, `seat`, preflight's P13 and the board's `planning sync` route; read from a prepared
entry."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import pytest
from api_client import call_op
from batch_helpers import FROM_AGENTS_MD, host
from conftest import Chantier, Surface

from chantier.board import key as keys
from chantier.board.context import Context
from chantier.board.projects import Projects
from chantier.board.seats import Seats
from chantier.commands import preflight
from chantier.core import clock
from chantier.core.errors import EXIT_PRECONDITION
from chantier.core.repo import Repo
from chantier.forge import journal, lock, plansync_text, state
from chantier.plansync import lines as plansync_lines

AT = "2026-11-20T10:30:00Z"
HHMM = clock.local_hhmm(AT)
HTTP_OK, HTTP_NO_KEY, HTTP_NOT_FOUND, HTTP_CONFLICT = 200, 401, 404, 409
IN_PROJECT = "sync: in-project planning folder: chantier commits nothing"


def put(surface: Surface, kind: str | None, **more: Any) -> None:
    """The `plansync` entry of this test's process, in this state; none removes it."""
    git_dir = surface.root / ".git"
    if kind is None:
        state.modify(git_dir, lambda data: data.pop(state.PLANSYNC, None))
        return
    entry = {
        "pid": os.getpid(),
        "started": clock.now(),
        "state": kind,
        "ahead": 2,
        "pending": 3,
        **more,
    }
    state.modify(git_dir, lambda data: data.__setitem__(state.PLANSYNC, entry))


NOT_PUBLISHED = (
    "written on this machine, not published; a Chantier Board started later publishes it"
)
NO_WRITER = [
    pytest.param(None, "planning sync: not running: " + NOT_PUBLISHED, id="none"),
    pytest.param("stopped", "planning sync: stopped: disk on fire: " + NOT_PUBLISHED, id="stopped"),
]
HINT = "; an isolated Griller: add `--unpublished` (`help griller-offline`)"
SUMMARY = ("--title", "Offline", "--summary", "Filed offline.", "--unpublished")


@pytest.mark.parametrize(("kind", "said"), NO_WRITER)
def test_with_no_writer_unpublished_writes_the_inbox_and_the_backlog(
    surface: Surface, chantier: Chantier, kind: str | None, said: str
) -> None:
    put(surface, kind, text="disk on fire")
    changes = surface.project / "changes"

    def run(*args: str) -> None:
        code, out, err = chantier(*args)
        assert code == 0 and said in out, (args, out, err)

    run("file", "Offline idea", "--unpublished")
    request = changes / "1-inbox" / "offline-idea" / "intake" / "request.md"
    assert request.read_text(encoding="utf-8") == "# Offline idea\n"
    run("summary", "set", "offline-idea", *SUMMARY)
    run("triage", "offline-idea", "--priority", "P2", "--unpublished")
    folder = changes / "2-backlog" / "P2" / "offline-idea"
    run("summary", "set", "offline-idea", *SUMMARY)
    assert (folder / "summary.json").is_file()
    run("triage", "offline-idea", "--priority", "P1", "--unpublished")
    run("triage", "offline-idea", "--inbox", "--unpublished")
    assert (changes / "1-inbox" / "offline-idea" / "summary.json").is_file()


@pytest.mark.parametrize(
    ("args", "hint"),
    [
        (("file", "No flag"), HINT),
        (("summary", "set", "held", "--title", "T", "--summary", "S"), HINT),
        (("triage", "held", "--ready", "--unpublished"), ""),
        (("triage", "held", "--done", "--note", "why", "--unpublished"), ""),
        (("models", "set", "coder", "opus", "--host", "claude"), ""),
    ],
    ids=["file", "summary-set", "ready", "done", "models-set"],
)
def test_with_no_writer_every_other_write_stays_refused(
    surface: Surface, chantier: Chantier, args: tuple[str, ...], hint: str
) -> None:
    held = surface.project / "changes" / "1-inbox" / "held" / "intake"
    held.mkdir(parents=True)
    (held / "request.md").write_text("# Held\n", encoding="utf-8")
    put(surface, None)

    def files() -> list[str]:
        found = surface.project.rglob("*")
        return sorted(p.as_posix() for p in found if p.is_file() and ".repo" not in p.parts)

    before = [f for f in files() if not f.endswith((".gitignore", ".lifecycle.lock"))]
    code, out, err = chantier(*args)
    assert (code, out) == (EXIT_PRECONDITION, [])
    command = " ".join(args[:2]) if args[0] in ("summary", "models") else args[0]
    assert err.strip() == (
        f"error: {command}: the planning sync is not running: nothing written; "
        f"for the Chief of Staff: {plansync_lines.START}{hint}"
    )
    assert [f for f in files() if not f.endswith((".gitignore", ".lifecycle.lock"))] == before


def test_with_a_live_writer_unpublished_changes_nothing(
    surface: Surface, chantier: Chantier
) -> None:
    code, out, _ = chantier("file", "Online idea", "--unpublished")
    assert code == 0 and not any("not published" in x for x in out), out
    assert out == [
        x.replace("plain-idea", "online-idea") for x in chantier("file", "Plain idea")[1]
    ]


def test_sync_prints_the_state_line_and_each_conflicted_file(
    surface: Surface, chantier: Chantier
) -> None:
    put(surface, "synced", last_push={"at": AT})
    assert chantier("sync")[1] == [f"planning sync: synced, pushed {HHMM}"]
    put(surface, "conflict", conflict={"files": ["projects/demo/a.md", "projects/demo/b.md"]})
    out = chantier("sync")[1]
    assert out[0].startswith("planning sync: conflict with the remote on projects/demo/a.md")
    assert out[1:] == ["conflict: projects/demo/a.md", "conflict: projects/demo/b.md"]


def test_sync_in_a_project_folder_says_chantier_commits_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(repo)
    assert chantier("sync") == (0, [IN_PROJECT], "")
    assert chantier("sync", "now") == (0, [IN_PROJECT], "")


def test_sync_now_with_no_writer_is_refused_and_asks_for_nothing(
    surface: Surface, chantier: Chantier
) -> None:
    put(surface, None)
    code, out, err = chantier("sync", "now")
    assert code == EXIT_PRECONDITION and out == []
    assert "sync now: the planning sync is not running: nothing written" in err
    assert not lock.wake_path(surface.root / ".git").exists()


def test_sync_now_wakes_the_writer_and_waits_for_the_next_cycle_end(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    put(surface, "pending", last_cycle="2000-01-01T00:00:00Z")
    waits: list[float] = []

    def cycle_ends(seconds: float) -> None:
        waits.append(seconds)
        assert lock.wake_path(surface.root / ".git").is_file()  # touched before the wait
        put(surface, "synced", last_cycle=clock.now(), last_push={"at": AT})

    monkeypatch.setattr(time, "sleep", cycle_ends)
    code, out, _ = chantier("sync", "now")
    assert (code, out) == (0, [f"planning sync: synced, pushed {HHMM}"]) and len(waits) == 1


def test_sync_now_gives_up_after_ten_seconds_and_prints_the_state(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    put(surface, "pending", last_cycle="2000-01-01T00:00:00Z")
    ticks = iter(range(0, 1000, 4))
    monkeypatch.setattr(time, "monotonic", lambda: float(next(ticks)))
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    code, out, _ = chantier("sync", "now")
    assert code == 0 and out[0].startswith("planning sync: pending, 3 paths changed since")


def test_seat_carries_the_writer_line_in_a_surface_only(
    surface: Surface, chantier: Chantier, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    put(surface, "synced")
    line = "planning sync: synced, never pushed"
    assert chantier("seat")[1] == ["seat none", line]
    assert chantier("seat", "take", "s1")[1][-1] == line
    assert chantier("seat")[1][-1] == line
    put(surface, None)
    assert any(x.startswith("planning sync: not running") for x in chantier("seat")[1])
    monkeypatch.chdir(repo)
    assert chantier("seat")[1] == ["seat none"]


@pytest.mark.parametrize(
    "case",
    # the planning sync's state, a recorded server, the seat's session, whether the line is printed
    [
        (None, False, None, True),
        (None, False, "s-other", True),
        ("stopped", False, None, False),
        (None, True, None, False),  # an older board, with no planning sync
        ("synced", True, None, False),
        (None, False, "s-me", False),
    ],
    ids=["no-seat", "another-s-seat", "stopped", "older-board", "live-writer", "seat-holder"],
)
def test_seat_names_the_seatless_watcher_only_where_one_helps(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str | None, bool, str | None, bool],
) -> None:
    plansync, server, seat, offered = case
    host(monkeypatch)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", seat or "s-me")
    if seat:
        assert chantier("seat", "take", seat)[0] == 0
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s-me")
    if server:
        state.write_board(surface.root / ".git", "127.0.0.1", 1, "0.0.0", "x")
    put(surface, plansync)
    out = chantier("seat")[1]
    named = [x for x in out if x.startswith("watch (no seat): ")]
    assert bool(named) == offered
    if offered:
        assert " watch --no-seat --after 0 --stream" in named[0]
        assert out[out.index(named[0]) - 1].startswith("planning sync: not running")


def test_seat_take_tells_an_untold_arrival_once_and_does_not_wait_on_the_lock(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    assert chantier("file", "Arrives before the seat")[0] == 0  # no seat: an `arrived@1` line
    code, out, _ = chantier("seat", "take", "s1")
    assert code == 0
    assert any("another session wrote" in x for x in out)
    assert not any("another session wrote" in x for x in chantier("seat", "get")[1])


def test_status_has_the_writer_line_and_tells_an_episode_only_while_it_lasts(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    assert chantier("open", *FROM_AGENTS_MD, "--mode", "stack")[0] == 0
    folder = surface.project / "changes"
    folder.mkdir(exist_ok=True)
    line = {
        "v": 2, "seq": 1, "t": AT, "source": "plansync", "audience": ["demo"],
        "type": "sync-conflict@1", "upstream": "a" * 40, "local": "b" * 40,
        "files": ["projects/demo/a.md"], "projects": ["demo"],
    }  # fmt: skip
    (folder / journal.FILE).write_text(json.dumps(line) + "\n", encoding="utf-8")
    put(surface, "conflict", conflict={"files": ["projects/demo/a.md"]})
    shown = chantier("status")[1]
    assert shown[2].startswith("planning sync: conflict")  # right after the two batch lines
    assert any(x.startswith("planning sync: conflict with the remote") for x in shown)
    assert any(
        "planning sync saw a conflict with the remote on projects/demo/a.md" in x for x in shown
    )
    put(surface, "synced")
    shown = chantier("status")[1]
    assert "planning sync: synced, never pushed" in shown
    assert not any("planning sync saw a conflict" in x for x in shown)


def test_sync_status_and_seat_print_a_failing_writer_since_when(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    text = "x is not inside a git repository (the surface)"
    failure = {"step": 1, "text": text, "cycles": 38, "since": AT}
    put(surface, "blocked", reason="git-error", text=text, failure=failure)
    line = f"planning sync: blocked (git-error) since {HHMM}, 38 cycles: {text}; for the Chief "
    "of Staff: "
    assert chantier("sync")[1][0].startswith(line)
    assert any(x.startswith(line) for x in chantier("seat")[1])
    host(monkeypatch)
    assert chantier("open", *FROM_AGENTS_MD, "--mode", "stack")[0] == 0
    assert chantier("status")[1][2].startswith(line)  # right after the two batch lines


@pytest.mark.parametrize(
    ("kind", "reason", "word"),
    [
        ("synced", "", "ok"), ("pending", "", "ok"), ("syncing", "", "ok"),
        *[("blocked", reason, "FAIL") for reason in plansync_text.WAY_OUT],
        ("stopped", "plansync-stopped", "FAIL"),
        ("offline", "", "warn"), ("conflict", "", "warn"), (None, "", "warn"),
    ],
)  # fmt: skip
def test_p13_fails_the_report_while_the_writer_fails_and_warns_otherwise(
    surface: Surface, chantier: Chantier, kind: str | None, reason: str, word: str
) -> None:
    put(surface, kind, reason=reason, text="x.md")
    out = chantier("preflight", "--direct")[1]
    p13 = [x for x in out if x.startswith("P13")]
    assert len(p13) == 1
    if word == "ok":
        assert p13[0].startswith("P13 ok   the planning sync runs: ")
    else:
        assert p13[0].startswith(f"P13 {word} planning sync: ")
    report = preflight._Report()  # the test's host fails P1 itself: P13's part, alone
    preflight._check_plansync(report, Repo.find(project="demo", readonly=True))
    assert report.ok == (word != "FAIL")


def test_p13_warns_on_a_surface_rule_that_names_the_old_tool_or_a_hand_push(
    surface: Surface, chantier: Chantier
) -> None:
    put(surface, "synced")
    rules = surface.root / "AGENTS.md"

    def p13() -> list[str]:
        return [x for x in chantier("preflight", "--direct")[1] if x.startswith("P13")]

    rules.write_text("Commit, `git pull --rebase`, `git push`.\n", encoding="utf-8")
    assert p13()[1:] == [
        "P13 warn the surface's rules name a hand pull or push: "
        "chantier's planning sync pushes every "
        "commit of the surface while it runs, nobody pulls or pushes it by hand; remove it from "
        "the surface's AGENTS.md"
    ]
    rules.write_text("See .agents/guidelines/autosync.guidelines.md.\n", encoding="utf-8")
    assert p13()[1:] == [
        "P13 warn the surface's rules name its autosync tool: "
        "chantier's planning sync replaces it; "
        "remove the mention from the surface's AGENTS.md"
    ]
    rules.write_text("Nothing about it.\n", encoding="utf-8")
    assert len(p13()) == 1


def test_the_board_serves_the_writer_entry_and_its_sync_op_wakes_it(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = Repo.find(project="demo", readonly=True)
    projects = Projects(found, found.surface, [])
    secret = keys.load_or_create(found)
    ctx = Context(
        projects, keys.KeyFile(keys.key_path(found)), Seats(projects), "t", lambda: None, None
    )

    def call(op: str, key: bool = True) -> tuple[int, Any]:
        return call_op(ctx, secret if key else None, op)

    put(surface, "pending")
    status, body = call("board.get")
    assert status == HTTP_OK and body["plansync"]["state"] == "pending" and "autosync" not in body
    assert call("plansync.sync", key=False)[0] == HTTP_NO_KEY
    assert not lock.wake_path(surface.root / ".git").exists()
    status, body = call("plansync.sync")
    assert status == HTTP_OK and body["plansync"]["state"] == "pending"
    assert lock.wake_path(surface.root / ".git").is_file()
    put(surface, None)
    assert call("board.get")[1]["plansync"] == {"state": "off"}
    status, body = call("plansync.sync")
    assert status == HTTP_CONFLICT and "the planning sync is not running" in body["error"]
    assert call("autosync")[0] == HTTP_NOT_FOUND
