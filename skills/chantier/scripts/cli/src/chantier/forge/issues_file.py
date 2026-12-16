"""`issues.json`, at the planning folder's root, local and never published: whether the project
listens to the owner's `/chantier` comments (`listening`, `on_at`, `read_at`) and, by issue
number (`issues`), what an issue Griller and the state comment need to know of an issue. Every
read and write goes through here: `update` reads, changes and writes it under one OS lock in
the git folder (`chantier/issues.lock`), by atomic replace, so the forge reader and the commands
never lose each other's writes."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from chantier.core import newer_data
from chantier.core.errors import ChantierError
from chantier.core.files import LOCK_TIMEOUT_S, rel_in
from chantier.core.repo import Repo
from chantier.forge.lock import IssuesLock

FILE = "issues.json"
SCHEMA = 1


def _rel(repo: Repo) -> str:
    return rel_in(repo.store.root, repo.changes / FILE)


def _valid(data: Any) -> bool:
    return (
        isinstance(data, dict)
        and data.get("schema") == SCHEMA
        and isinstance(data.get("listening"), bool)
        and all(isinstance(data.get(k), str) for k in ("on_at", "read_at"))
        and isinstance(data.get("issues", {}), dict)
        and all(isinstance(e, dict) for e in data.get("issues", {}).values())
    )


def read(repo: Repo) -> tuple[dict[str, Any] | None, str | None]:
    """The record (None when absent or unreadable) and why it is unreadable, if it is."""
    store, rel = repo.store, _rel(repo)
    if not store.is_file(rel):
        return None, None
    try:
        data: Any = json.loads(store.read_text(rel))
    except (OSError, ValueError) as e:
        return None, f"{FILE} unreadable: {e}"
    if isinstance(data, dict):
        newer_data.note_schema(data.get("schema"), SCHEMA, FILE)
    if not _valid(data):
        return None, f"{FILE} unreadable: not a schema {SCHEMA} record"
    return data, None


@contextmanager
def _locked(repo: Repo) -> Iterator[None]:
    lock = IssuesLock(repo.git_dir)
    deadline = time.monotonic() + LOCK_TIMEOUT_S
    while not lock.acquire():
        if time.monotonic() > deadline:
            raise ChantierError(f"{FILE} is locked for over {LOCK_TIMEOUT_S} s")
        time.sleep(0.05)
    try:
        yield
    finally:
        lock.release()


def update(repo: Repo, change: Callable[[dict[str, Any] | None], dict[str, Any] | None]) -> None:
    """Read, change, write. `change` is given the record (None when absent or unreadable) and
    returns the one to write, whole, or None to write nothing; what it raises writes nothing."""
    with _locked(repo):
        record, _ = read(repo)
        new = change(record)
        if new is not None:
            repo.changes.mkdir(parents=True, exist_ok=True)
            repo.ensure_gitignore()  # before any local file exists
            repo.store.write_json(_rel(repo), {**new, "schema": SCHEMA})
