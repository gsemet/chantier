"""A batch recorded on T3 Code: T3 Code's store (a made-up SQLite file of the two tables the
reader reads) and the Claude transcripts it names, every id made up."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import Chantier
from cost_world import msg, slug

from chantier.costs.t3code import (
    NATIVE_REF,
    STORE_FILE,
    TASK_COLUMNS,
    TASKS,
    THREAD_COLUMNS,
    THREADS,
)

LATER = "2999-01-01T00:00:00Z"  # a task started inside the steering's open window
STEER, CHIEF = "thread-steer", "thread-chief"
STEER_CALLS, TIED_CALLS, UNTIED_CALLS = 5, 3, 2


def write_store(
    folder: Path,
    threads: list[tuple[str, str, str]],
    tasks: list[tuple[str, str, str, str]],
    drop: str | None = None,
) -> None:
    """The store: `threads` as (thread, provider, native id), `tasks` as (task id, parent thread,
    child thread, title); `drop` leaves a column of the threads table out."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / STORE_FILE
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    cols = [c for c in THREAD_COLUMNS if c != drop]
    db.execute(f"CREATE TABLE {THREADS} ({', '.join(cols)})")
    db.execute(f"CREATE TABLE {TASKS} ({', '.join(TASK_COLUMNS)})")
    for thread, provider, native in threads:
        values = {
            "thread_id": thread,
            "provider": provider,
            "payload_json": json.dumps({NATIVE_REF[0]: {NATIVE_REF[1]: native}}),
        }
        row = [values[c] for c in cols]
        db.execute(f"INSERT INTO {THREADS} VALUES ({', '.join('?' * len(cols))})", row)
    for agent, parent, child, title in tasks:
        payload = json.dumps({"title": title})
        db.execute(
            f"INSERT INTO {TASKS} VALUES (?, ?, ?, ?, ?, ?)",
            (agent, parent, child, "app_owned", LATER, payload),
        )
    db.commit()
    db.close()


@dataclass
class T3World:
    repo: Path
    chantier: Chantier
    projects: Path
    data: Path
    ids: list[str]
    threads: list[tuple[str, str, str]] = field(default_factory=list[tuple[str, str, str]])
    tasks: list[tuple[str, str, str, str]] = field(default_factory=list[tuple[str, str, str, str]])

    def transcript(self, session: str, calls: int, model: str = "claude-sonnet-5-5") -> None:
        folder = self.projects / slug(self.repo)
        folder.mkdir(parents=True, exist_ok=True)
        text = "".join(msg(f"{session}-{i}", 300, model=model) for i in range(calls))
        (folder / f"{session}.jsonl").write_text(text, encoding="utf-8")

    def store(self, drop: str | None = None) -> None:
        write_store(self.data, self.threads, self.tasks, drop)

    def run(self, *args: str) -> tuple[int, list[str], str]:
        return self.chantier(*args, "--batch", str(record(self.repo)["id"]))


def t3_world(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> T3World:
    """Two CRs: the first's Driver is a task `agents set` ties to it; the second's Driver is a
    task the Foreman's thread started that the record ties to nothing. The steering thread, the
    tied Driver and the Chief of Staff run on the Claude provider; the store is written."""
    projects, data = tmp_path / "claude-projects", tmp_path / "t3"
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(projects))
    monkeypatch.setenv("CHANTIER_T3CODE_DATA", str(data))
    ids = open_batch(repo, chantier, monkeypatch, "T3 one", "T3 two")
    assert chantier("foreman", "transcript", STEER, "--epoch", 1)[0] == 0
    for cr in ids:
        assert chantier("take", cr, "--epoch", 1)[0] == 0
    assert chantier("agents", "set", ids[0], "task-tied", "--epoch", 1)[0] == 0
    write_record(repo, {**record(repo), "host": "t3code", "chief_transcripts": [CHIEF]})
    w = T3World(repo, chantier, projects, data, ids)
    w.threads = [
        (STEER, "claudeAgent", "uuid-steer"),
        (CHIEF, "claudeAgent", "uuid-chief"),
        ("thread-tied", "claudeAgent", "uuid-tied"),
        ("thread-untied", "claudeAgent", "uuid-untied"),
    ]
    w.tasks = [
        ("task-tied", STEER, "thread-tied", "Drive T3 one"),
        ("task-untied", STEER, "thread-untied", "Drive T3 two"),
    ]
    w.transcript("uuid-steer", STEER_CALLS)
    w.transcript("uuid-chief", 1)
    w.transcript("uuid-tied", TIED_CALLS)
    w.transcript("uuid-untied", UNTIED_CALLS)
    w.store()
    return w
