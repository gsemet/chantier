"""The names of CR-637: files and entries of an older build are read as the new ones, the older
locks guard both ways, the older journal sources and the older commands and topics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes
from conftest import Chantier
from test_board_running import _prepare_board

from chantier import roles_data
from chantier.board import claim, command
from chantier.board.projects import open_projects
from chantier.cli import main
from chantier.core.repo import Repo
from chantier.forge import journal, lock, state
from chantier.forge.watch_reads import once


def _chantier(tmp_path: Path) -> Path:
    git = tmp_path / "git"
    (git / "chantier").mkdir(parents=True)
    return git


def test_an_older_state_file_is_read_with_its_entries_renamed(tmp_path: Path) -> None:
    git = _chantier(tmp_path)
    old = {"server": {"pid": 7}, "hub": {"pid": 8}, "writer": {"pid": 9}, "key": "k"}
    (git / "chantier" / "server.json").write_text(json.dumps(old), encoding="utf-8")
    assert {k: v for k, v in state.read(git).items() if k != "key"} == {
        "board": {"pid": 7},
        "forge": {"pid": 8},
        "plansync": {"pid": 9},
    }
    state.migrate(git)
    new = json.loads((git / "chantier" / "board.json").read_text(encoding="utf-8"))
    assert new["board"] == {"pid": 7} and new["key"] == "k"
    assert (git / "chantier" / "server.json").exists()  # the guard of an older build's reader


def test_the_older_wake_and_state_lock_files_are_migrated(tmp_path: Path) -> None:
    git = _chantier(tmp_path)
    here = git / "chantier"
    (here / "writer.wake").write_text("", encoding="utf-8")
    (here / "server.json.lock").write_text("", encoding="utf-8")
    lock.migrate_files(git)
    assert (here / "board-sync.wake").exists()
    assert not (here / "writer.wake").exists() and not (here / "server.json.lock").exists()


@pytest.mark.parametrize("older", [lock.OLD_LOCK, lock.OLD_SYNC_LOCK])
def test_the_board_and_an_older_build_exclude_each_other(tmp_path: Path, older: str) -> None:
    git = _chantier(tmp_path)
    held = lock._FileLock(git / "chantier" / older)
    assert held.acquire()
    mine = lock.ForgeLock(git)
    assert not mine.acquire()  # an older build's lock held: the new start does not win
    held.release()
    assert mine.acquire()
    for name in (lock.OLD_LOCK, lock.OLD_SYNC_LOCK):  # and it holds them for its life
        assert not lock._FileLock(git / "chantier" / name).acquire()
    mine.release()


OLD_LINES = [
    {
        "v": 2, "seq": 1, "t": "2026-01-01T00:00:00Z", "type": "merged@1", "source": "hub",
        "audience": ["project"], "batch": "b", "cr": "CR-1", "pr": "P", "into": "main",
        "into_cr": None, "merged_at": "2026-01-01T00:00:00Z",
    },
    {
        "v": 2, "seq": 2, "t": "2026-01-01T00:00:01Z", "type": "sync-conflict@1",
        "source": "writer", "audience": ["project"], "upstream": "a" * 40, "local": "b" * 40,
        "files": ["projects/demo/a.md"], "projects": ["demo"],
    },
]  # fmt: skip


def test_the_old_journal_sources_are_read_told_and_not_written(
    repo: Path, chantier: Chantier
) -> None:
    assert "hub" not in journal.SOURCES and "writer" not in journal.SOURCES
    folder = changes(repo)
    folder.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(x) + "\n" for x in OLD_LINES)
    (folder / journal.FILE).write_text(text, encoding="utf-8")
    found = Repo.find()
    entries, bad, later, unknown = journal.read(found.store, found.changes)
    assert [e["source"] for e in entries] == ["forge", "plansync"]  # read as the new values
    assert (bad, later, unknown) == ([], [], [])
    told = "\n".join(once(found, 0, []))  # what a watcher tells of the old lines
    assert "forge saw merged: CR-1 P" in told
    assert "planning sync saw a conflict with the remote on projects/demo/a.md" in told
    shown = chantier("status")[1]
    assert not any("unreadable" in x or "unknown" in x for x in shown)
    skip = {"v", "seq", "t", "source", "audience"}
    conflict = {k: v for k, v in OLD_LINES[1].items() if k not in skip}
    merged = {k: v for k, v in OLD_LINES[0].items() if k not in skip}
    journal.append(found, [{**conflict, "files": ["projects/demo/b.md"]}], "plansync")
    journal.append(found, [{**merged, "cr": "CR-2"}], "forge")
    on_disk = (folder / journal.FILE).read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["source"] for x in on_disk] == ["hub", "writer", "plansync", "forge"]
    assert on_disk[:2] == [json.dumps(x) for x in OLD_LINES]  # the old lines are not rewritten


@pytest.mark.parametrize("old", ["serve", "webui", "board serve"])
def test_the_older_commands_are_refused(old: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(old.split())
    assert stop.value.code


def test_the_planning_sync_topic_replaces_the_writer_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["help", "writer"]) != 0
    assert main(["help", "planning-sync"]) == 0


def test_the_roles_data_says_the_board_starts_the_griller() -> None:
    griller = next(r for r in roles_data.load_roles() if r.name == "board-griller")
    assert "board" in griller.started_by and "serve" not in griller.started_by


def test_a_board_start_on_the_older_files_ends_with_the_five_new_names(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _prepare_board(repo, chantier, monkeypatch, (False, None, None))
    git = open_projects().home.git_dir
    here = git / "chantier"
    for old in ("hub.lock", "writer.lock", "writer.wake", "server.json.lock"):
        (here / old).write_text("", encoding="utf-8")
    older = {"key": "k", "created": "2026-01-01T00:00:00Z", "hub": {"pid": 8}, "writer": {"pid": 9}}
    (here / "board.json").unlink(missing_ok=True)
    (here / "server.json").write_text(json.dumps(older), encoding="utf-8")
    seen: list[tuple[bool, bool]] = []

    def serve(_ctx: Any, sock: Any, files: Any, _args: Any) -> None:
        # an older build's election reads the older files only: both are held by this Board
        elder = (lock._FileLock(here / lock.OLD_LOCK), lock._FileLock(here / lock.OLD_SYNC_LOCK))
        seen.append((elder[0].acquire(), elder[1].acquire()))
        files.stop()
        sock.close()

    monkeypatch.setattr(command, "_run", serve)
    code, _, err = chantier("board", "--port", "0")
    assert code == 0, err
    assert seen == [(False, False)]  # an older start finds a Board running, so no planning sync
    for new in ("board.json", "board.json.lock", "board-forge.lock", "board-sync.wake"):
        assert (here / new).exists(), new
    assert not (here / "writer.wake").exists() and not (here / "server.json.lock").exists()
    data = json.loads((here / "board.json").read_text(encoding="utf-8"))
    assert {"board", "forge", "plansync"} <= set(data) and not {"server", "hub", "writer"} & set(
        data
    )
    assert (here / "server.json").exists()  # kept for an older build's reader
    plan = lock.PlanSyncLock(git)  # the planning sync's own lock is the new name
    assert plan.acquire() and (here / "board-sync.lock").exists()
    plan.release()


@pytest.mark.parametrize("older", [lock.OLD_LOCK, lock.OLD_SYNC_LOCK])
def test_a_start_finds_an_older_boards_lock_held_and_starts_no_planning_sync(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, older: str
) -> None:
    _prepare_board(repo, chantier, monkeypatch, (False, None, None))
    here = open_projects().home.git_dir / "chantier"
    monkeypatch.setattr(claim, "WAIT_S", 0.2)
    monkeypatch.setattr(claim, "STEP_S", 0.05)
    held = lock._FileLock(here / older)
    assert held.acquire()  # an older build's Board is serving
    started: list[bool] = []
    monkeypatch.setattr(command, "_run", lambda *_a, **_k: started.append(True))
    try:
        code, out, err = chantier("board", "--port", "0")
    finally:
        held.release()
    assert not started and out == []  # no planning sync, no serving
    assert code != 0 and claim.HELD in err  # the silent-board text, as for any Board running
    assert not (here / "board-sync.lock").exists()


def test_the_board_command_lists_the_servers_options(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        main(["board", "--help"])
    shown = capsys.readouterr().out
    for option in ("--host", "--port", "--seat", "--ui", "--new-key", "--stop-idle", "--seatless",
                   "--forge-always", "--restart"):  # fmt: skip
        assert option in shown
