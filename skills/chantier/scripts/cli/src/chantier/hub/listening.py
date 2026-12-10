"""`issues.json`, at the planning folder's root: whether the project listens to the owner's
`/chantier` comments, since when (`on_at`) and the start of the last successful read
(`read_at`). `chantier issues on|off` writes it, the forge hub moves `read_at` only; the file is
local, never published. Absent or unreadable is off."""

from __future__ import annotations

import json
from typing import Any, NamedTuple

from chantier.core.files import rel_in
from chantier.core.repo import Repo
from chantier.lifecycle.stages import changes_lock

FILE = "issues.json"
SCHEMA = 1


class Listening(NamedTuple):
    listening: bool
    on_at: str
    read_at: str


def _rel(repo: Repo) -> str:
    return rel_in(repo.store.root, repo.changes / FILE)


def read(repo: Repo) -> tuple[Listening | None, str | None]:
    """The record (None when absent or unreadable) and why it is unreadable, if it is."""
    store, rel = repo.store, _rel(repo)
    if not store.is_file(rel):
        return None, None
    try:
        data: Any = json.loads(store.read_text(rel))
    except (OSError, ValueError) as e:
        return None, f"{FILE} unreadable: {e}"
    if (
        not isinstance(data, dict)
        or data.get("schema") != SCHEMA
        or not isinstance(data.get("listening"), bool)
        or not all(isinstance(data.get(k), str) for k in ("on_at", "read_at"))
    ):
        return None, f"{FILE} unreadable: not a schema {SCHEMA} record"
    return Listening(data["listening"], data["on_at"], data["read_at"]), None


def listening(repo: Repo) -> bool:
    record, _ = read(repo)
    return record is not None and record.listening


def write(repo: Repo, record: Listening) -> None:
    repo.store.write_json(_rel(repo), {"schema": SCHEMA, **record._asdict()})


def advance(repo: Repo, on_at: str, read_at: str) -> None:
    """Move `read_at` to the start of a successful read, unless the listening was turned off or
    on again since that read began."""
    with changes_lock(repo):
        record, _ = read(repo)
        if record is not None and record.listening and record.on_at == on_at:
            write(repo, record._replace(read_at=read_at))
