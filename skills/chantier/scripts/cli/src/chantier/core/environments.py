"""The machines that logged in to this Board under a name (`login --environment`):
`chantier/environments.json` in the Board's git folder, under a lock beside it, per project and by
the name's casefolded form. Never published; it holds no key."""

from __future__ import annotations

import contextlib
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, cast

from chantier.core.errors import ChantierError
from chantier.core.files import LOCK_TIMEOUT_S, read_json, try_lock, unlock, write_json
from chantier.core.repo import Repo

FILE = "environments.json"
LOCK = "environments.lock"
NAME_MAX = 64


@dataclass(frozen=True)
class Environment:
    """What a machine told the Board at its login: its paths are its own, with forward slashes,
    and the Board never opens them."""

    name: str
    clone: str
    worktrees: str
    launch: str
    system: str
    version: str


def name_reason(name: str) -> str | None:
    """Why `name` names no environment, or None."""
    if not name.strip() or name != name.strip():
        return "it is empty or has spaces at an end"
    if len(name) > NAME_MAX or any(ord(c) < ord(" ") for c in name):
        return f"it is over {NAME_MAX} characters or holds a control character"
    return None


def version_warning(mine: str, board: str) -> str | None:
    """The line for a machine whose chantier differs from the Board's, or None."""
    if mine == board:
        return None
    return (
        f"warning: this machine runs chantier {mine}, the Board {board}: update the older one "
        "before a Driver works here"
    )


def project_id(repo: Repo) -> str:
    return (repo.project_dir or repo.root).name


def _path(repo: Repo) -> Path:
    return repo.git_dir / "chantier" / FILE


def _bad(path: Path) -> ChantierError:
    return ChantierError(f"environments: {path}: unreadable: fix or delete it")


def _load(repo: Repo) -> dict[str, dict[str, dict[str, str]]]:
    path = _path(repo)
    if not path.is_file():
        return {}
    try:
        data = read_json(path)
    except (OSError, ValueError) as e:
        raise _bad(path) from e
    if not isinstance(data, dict):
        raise _bad(path)
    return cast("dict[str, dict[str, dict[str, str]]]", data)


def _entry(path: Path, raw: Any) -> Environment:
    known = {f.name for f in fields(Environment)}
    if not isinstance(raw, dict):
        raise _bad(path)
    kept = {k: v for k, v in cast("dict[str, Any]", raw).items() if k in known}
    if set(kept) != known or not all(isinstance(v, str) for v in kept.values()):
        raise _bad(path)
    return Environment(**kept)


def logged_in(repo: Repo) -> list[Environment]:
    """The project's environments, by name."""
    found = _load(repo).get(project_id(repo), {})
    return sorted((_entry(_path(repo), v) for v in found.values()), key=lambda e: e.name.casefold())


def find(repo: Repo, name: str) -> Environment | None:
    """The environment of that name, whatever its case."""
    return next((e for e in logged_in(repo) if e.name.casefold() == name.casefold()), None)


@contextlib.contextmanager
def _locked(repo: Repo) -> Iterator[None]:
    path = repo.git_dir / "chantier" / LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+") as f:
        deadline = time.monotonic() + LOCK_TIMEOUT_S
        while not try_lock(f):
            if time.monotonic() > deadline:
                raise ChantierError(f"the environments are locked for over {LOCK_TIMEOUT_S} s")
            time.sleep(0.05)
        try:
            yield
        finally:
            with contextlib.suppress(Exception):
                unlock(f)


def register(repo: Repo, env: Environment) -> None:
    """Keep the machine's entry, replacing one of the same name."""
    with _locked(repo):
        data = _load(repo)
        data.setdefault(project_id(repo), {})[env.name.casefold()] = asdict(env)
        write_json(_path(repo), data)


def remove(repo: Repo, name: str) -> bool:
    """Drop the machine's entry; False when there was none."""
    with _locked(repo):
        data = _load(repo)
        found = data.get(project_id(repo), {}).pop(name.casefold(), None)
        if found is None:
            return False
        if not data[project_id(repo)]:
            del data[project_id(repo)]
        write_json(_path(repo), data)
    return True
