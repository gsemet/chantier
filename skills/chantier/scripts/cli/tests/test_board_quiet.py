"""What an idle Board leaves alone: a write under a CR's `work/scratch/` and a gate log that grows
open no walk and leave the fingerprint as it was, what the Board shows still moves it, the walk
checks no path per entry, and a CR's file count leaves the scratch files out. Calls are counted,
no time limit."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from link_world import link_folder
from test_file_watch import ADDED, _ctx, _until, _walks

from chantier.board import fingerprint
from chantier.board.backlog import count_files
from chantier.board.watch_files import MODIFIED, NOTIFY, QUIET_S, FileWatchThread

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")
DELETED = 3
CR = "4-batch/2-actives/cr-x"
SCRATCH_FILES = (f"{CR}/work/scratch/a.txt", f"{CR}/work/scratch/deep/b.txt")
SHOWN_FILES = (f"{CR}/01-intent.md", f"{CR}/work/verify.md", f"{CR}/work/gates/scenario.log")


def _write(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(text)


def _surface() -> tuple[Any, Any, Path]:
    """A board over one running CR: its context, its project and the planning folder."""
    ctx = _ctx()
    project = ctx.projects.all()[0]
    root: Path = project.repo.changes
    for rel in (*SHOWN_FILES, *SCRATCH_FILES, "4-batch/batch.json", "4-batch/events.jsonl"):
        _write(root / rel)
    return ctx, project, root


def test_scratch_writes_and_a_growing_gate_log_open_no_walk_and_leave_the_fingerprint(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, project, root = _surface()

    def printed() -> str:
        return fingerprint.fingerprint(project.repo.store, root)

    before = printed()
    walks = _walks(monkeypatch)
    watch = FileWatchThread(ctx)
    _write(root / f"{CR}/work/scratch/new.txt")
    _write(root / SCRATCH_FILES[1], "longer\n" * 100)
    (root / SCRATCH_FILES[0]).unlink()
    _write(root / f"{CR}/work/gates/scenario.log", "a line\n" * 100)
    quiet = [
        (ADDED, f"{CR}/work/scratch/new.txt"),
        (MODIFIED, SCRATCH_FILES[1]),
        (MODIFIED, f"{CR}/work/scratch"),
        (DELETED, SCRATCH_FILES[0]),
        (MODIFIED, f"{CR}/work/gates/scenario.log"),
        (MODIFIED, f"{CR}/work/gates"),  # what Windows reports for a log held open
    ]
    watch.feed([(kind, str(root / rel)) for kind, rel in quiet], 0.0)
    assert watch.tick(100.0) == [] and walks == []
    assert printed() == before

    moves: list[tuple[int, str, Callable[[Path], object]]] = [
        (MODIFIED, f"{CR}/01-intent.md", _write),
        (MODIFIED, "4-batch/batch.json", _write),
        (MODIFIED, "4-batch/events.jsonl", _write),
        (ADDED, "4-batch/.lease-hold.CR-1.run", _write),
        (ADDED, f"{CR}/work/gates/unit.log", _write),
        (DELETED, f"{CR}/work/gates/scenario.log", Path.unlink),
    ]
    for at, (kind, rel, change) in enumerate(moves, 1):
        last = printed()
        change(root / rel)
        watch.feed([(kind, str(root / rel))], 200.0 * at)
        assert watch.tick(200.0 * at + QUIET_S) == [project.id], rel
        assert printed() != last, rel


def test_a_file_held_open_then_closed_moves_the_fingerprint(repo: Path) -> None:
    ctx, project, root = _surface()
    before = ctx.settle(project)
    watch = FileWatchThread(ctx)
    try:
        assert watch.start() == NOTIFY
        with (root / f"{CR}/01-intent.md").open("a", encoding="utf-8") as held:
            held.write("more\n" * 100)
            held.flush()
            threading.Event().wait(QUIET_S + 0.5)  # a settle passes while it is held
        assert _until(lambda: ctx.revs[project.id] != before)
    finally:
        watch.stop()


def test_the_walk_checks_no_path_per_entry_and_leaves_out_a_link_that_leaves(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, project, root = _surface()
    store = project.repo.store
    calls: Counter[str] = Counter()

    def count(name: str) -> None:
        real = getattr(store, name)

        def counted(*args: Any, **kw: Any) -> Any:
            calls[name] += 1
            return real(*args, **kw)

        monkeypatch.setattr(store, name, counted)

    for name in ("_r", "stat", "exists", "is_file", "is_dir", "listdir"):
        count(name)

    def walked() -> tuple[str, dict[str, int]]:
        calls.clear()
        return fingerprint.fingerprint(store, root), dict(calls)

    _, few = walked()
    for n in range(20):
        _write(root / f"{CR}/notes/{n}/{n}.md")
        _write(root / f"5-archives/batch-{n}/{n}.md")
    before, many = walked()
    assert many == few

    outside = tmp_path / "outside"
    _write(outside / "in.md")
    link_folder(root / f"{CR}/notes/out", outside)
    assert walked()[0] == before
    _write(outside / "more.md")
    assert walked()[0] == before


@pytest.mark.skipif(NODE is None, reason="no Node on this machine")
def test_the_file_count_leaves_out_scratch_on_the_card_and_in_the_panel_head(repo: Path) -> None:
    assert NODE is not None
    _, project, root = _surface()
    assert count_files(project.repo.store, root / CR) == len(SHOWN_FILES)
    done = subprocess.run(
        [NODE, str(HERE / "web_panel_count.mjs"), str(WEB)],
        input=json.dumps({"folder": CR, "files": [*SHOWN_FILES, *SCRATCH_FILES]}),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    path = re.search(r'<div class="path">(.*?)</div>', done.stdout)
    assert path and path[1].endswith(f"· {len(SHOWN_FILES)} files"), done.stdout
    for name in ("scratch/a.txt", "scratch/deep/b.txt"):  # still listed
        assert f">{name}</span>" in done.stdout
