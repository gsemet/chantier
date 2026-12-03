"""A read-only reader of T3 Code's store: which Claude transcript a T3 thread runs on.

T3 Code records a session as its own thread id (`$T3CODE_THREAD_ID`), and a Driver started by
`delegate_task` as a task id (the id `agents set` records) whose child thread is a thread of its
own. Its store, a SQLite file in its user data folder, ties each thread to the provider's own
thread: for the Claude provider, the Claude Code session uuid, whose transcript the cost code
already prices. This module opens that file read-only (no write, no checkpoint), reads two
tables only, and none of their messages or text. T3's store is T3's own, not a published API:
every table, column and key it uses is checked, and a store that is not as read is said so,
never guessed around.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chantier.core.errors import EXIT_EXTERNAL, ChantierError

STORE_FILE = "statev2.sqlite"
THREADS = "orchestration_v2_projection_provider_threads"  # T3 thread -> provider's thread
TASKS = "orchestration_v2_projection_subagents"  # a delegated task -> its child thread
THREAD_COLUMNS = ("thread_id", "provider", "payload_json")
TASK_COLUMNS = (
    "subagent_id",
    "thread_id",
    "child_thread_id",
    "origin",
    "started_at",
    "payload_json",
)
NATIVE_REF = ("nativeThreadRef", "nativeId")  # the provider's own thread id, in `payload_json`
CLAUDE_PROVIDER = "claudeAgent"
MCP_PREFIX = "mcp:"  # the one prefix a bare recorded thread id is matched with
APP_OWNED = "app_owned"  # a task T3 started (`delegate_task`), a thread of its own
NOT_AS_READ = "T3 Code's store is not as chantier reads it"
LOCK_WAIT = 2.0  # seconds a read waits on T3 Code's own write lock before it says so


def store_dir() -> Path:
    """`CHANTIER_T3CODE_DATA`, else T3 Code's own `~/.t3/userdata`."""
    env = os.environ.get("CHANTIER_T3CODE_DATA")
    return Path(env).expanduser() if env else Path.home() / ".t3" / "userdata"


class StoreError(ChantierError):
    """T3 Code's store cannot be read: its cause on one line, with no path or id in it."""

    def __init__(self, cause: str):
        super().__init__(cause, EXIT_EXTERNAL, cause)
        self.cause = cause


@dataclass(frozen=True)
class Part:
    """One provider's part of a T3 thread (a thread can change provider): the provider and, on
    the Claude provider, the Claude Code session uuid."""

    provider: str
    session: str


@dataclass(frozen=True)
class Task:
    """A task T3 started (`delegate_task`): its id, its child thread, its start and its title."""

    agent: str
    thread: str
    started: str
    title: str


def _native(payload: str) -> str:
    try:
        data: Any = json.loads(payload)
    except ValueError as e:
        raise StoreError(f"{NOT_AS_READ}: a {THREADS} payload is not JSON") from e
    for key in NATIVE_REF:
        data = data.get(key) if isinstance(data, dict) else None
    if not isinstance(data, str) or not data:
        raise StoreError(f"{NOT_AS_READ}: no {'.'.join(NATIVE_REF)} in a {THREADS} payload")
    return data


def _title(payload: str) -> str:
    try:
        data = json.loads(payload)
    except ValueError:
        return ""
    title = data.get("title") if isinstance(data, dict) else None
    return title if isinstance(title, str) else ""


class T3Store:
    """The open store; `open_store` opens and checks it."""

    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def _rows(self, sql: str, args: tuple[Any, ...]) -> list[Any]:
        try:
            return list(self.db.execute(sql, args))
        except sqlite3.Error as e:
            raise _sql_error(e) from e

    def _has(self, thread: str) -> bool:
        return bool(self._rows(f"SELECT 1 FROM {THREADS} WHERE thread_id = ? LIMIT 1", (thread,)))

    def _by_session(self, ident: str) -> str | None:
        """The T3 thread whose Claude provider's session uuid is `ident`, if any."""
        like = "%" + ident.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        for thread, provider, payload in self._rows(
            f"SELECT thread_id, provider, payload_json FROM {THREADS} "
            "WHERE payload_json LIKE ? ESCAPE '\\'",
            (like,),
        ):
            if provider == CLAUDE_PROVIDER and _native(str(payload)) == ident:
                return str(thread)
        return None

    def _resolve(self, ident: str) -> tuple[str, bool] | None:
        """The T3 thread a recorded id names, and whether it named it by its Claude session uuid.
        In this order, each an exact match: the thread id; a thread's Claude session uuid; the
        thread id `mcp:` + `ident` (a T3 thread id recorded without its prefix), unless `ident`
        already starts with `mcp:`. Nothing else is tried."""
        if self._has(ident):
            return ident, False
        if thread := self._by_session(ident):
            return thread, True
        if not ident.startswith(MCP_PREFIX) and self._has(MCP_PREFIX + ident):
            return MCP_PREFIX + ident, False
        return None

    def parts(self, ident: str) -> list[Part]:
        """The provider parts of a thread named by `ident` (see `_resolve`): all of a thread's
        parts, or, for a thread named by its Claude session uuid (a session recorded by
        `$CLAUDE_CODE_SESSION_ID` inside T3 Code), that session alone; empty when the store holds
        none of them."""
        found = self._resolve(ident)
        if found is None:
            return []
        thread, by_session = found
        if by_session:
            return [Part(CLAUDE_PROVIDER, ident)]
        rows = self._rows(
            f"SELECT provider, payload_json FROM {THREADS} WHERE thread_id = ? ORDER BY rowid",
            (thread,),
        )
        return [Part(str(p), _native(str(pl))) for p, pl in rows]

    def thread_of(self, ident: str) -> str | None:
        """The T3 thread id that `ident` names (see `_resolve`), or None."""
        found = self._resolve(ident)
        return found[0] if found else None

    def task(self, agent: str) -> Task | None:
        """A task by its id (what `agents set` records), or by its child thread's id."""
        for column in ("subagent_id", "child_thread_id"):
            rows = self._rows(
                f"SELECT subagent_id, child_thread_id, started_at, payload_json FROM {TASKS} "
                f"WHERE {column} = ? AND origin = ?",
                (agent, APP_OWNED),
            )
            if rows:
                a, child, started, payload = rows[0]
                return Task(str(a), str(child or ""), str(started or ""), _title(str(payload)))
        return None

    def children(self, thread: str) -> list[Task]:
        """The tasks a thread started through T3 (`delegate_task`), in their order; a subagent of
        the provider itself is in its transcript's own `subagents/` folder instead."""
        return [
            Task(str(a), str(child or ""), str(started or ""), _title(str(payload)))
            for a, child, started, payload in self._rows(
                f"SELECT subagent_id, child_thread_id, started_at, payload_json FROM {TASKS} "
                "WHERE thread_id = ? AND origin = ? ORDER BY started_at, rowid",
                (thread, APP_OWNED),
            )
        ]


def _sql_error(e: sqlite3.Error) -> StoreError:
    text = str(e)
    if "locked" in text or "busy" in text:
        return StoreError("T3 Code's store is locked")
    if "no such" in text:
        return StoreError(f"{NOT_AS_READ}: {text}")
    return StoreError(f"T3 Code's store cannot be read: {type(e).__name__}: {text}")


def _check(db: sqlite3.Connection) -> None:
    """Every table and column read here is there, else the refusal names what is missing."""
    for table, columns in ((THREADS, THREAD_COLUMNS), (TASKS, TASK_COLUMNS)):
        try:
            found = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        except sqlite3.Error as e:
            raise _sql_error(e) from e
        if not found:
            raise StoreError(f"{NOT_AS_READ}: no table {table}")
        missing = [c for c in columns if c not in found]
        if missing:
            raise StoreError(f"{NOT_AS_READ}: no column {', '.join(missing)} in {table}")


@contextmanager
def open_store() -> Iterator[T3Store]:
    """The store, opened read-only and checked; `StoreError` with its cause when it cannot be."""
    path = store_dir() / STORE_FILE
    if not path.is_file():
        raise StoreError(
            "T3 Code's store is not found (T3 Code's user data folder, or CHANTIER_T3CODE_DATA)"
        )
    try:
        db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=LOCK_WAIT)
    except sqlite3.Error as e:
        raise _sql_error(e) from e
    try:
        _check(db)
        yield T3Store(db)
    finally:
        db.close()
