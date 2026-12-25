"""The machines that logged in to this Board under a name (`login --environment`):
`chantier/environments.json` in the Board's git folder, under a lock beside it, per project and by
the name's casefolded form. Beside what a machine said at its login: when a command was last heard
from it (`heard`) and for each CR there (`crs`), and how far its clock is from the Board's
(`skew`, in seconds). Never published; it holds no key."""

from __future__ import annotations

import contextlib
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, cast

from chantier.core.clock import now, parse
from chantier.core.errors import ChantierError
from chantier.core.files import LOCK_TIMEOUT_S, read_json, try_lock, unlock, write_json
from chantier.core.repo import Repo

FILE = "environments.json"
LOCK = "environments.lock"
NAME_MAX = 64
SKEW_S = 60  # clocks further apart than this are said
HEARD = ("heard", "crs", "skew")  # the keys a new login keeps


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


def _load(repo: Repo) -> dict[str, dict[str, dict[str, Any]]]:
    path = _path(repo)
    if not path.is_file():
        return {}
    try:
        data = read_json(path)
    except (OSError, ValueError) as e:
        raise _bad(path) from e
    if not isinstance(data, dict):
        raise _bad(path)
    return cast("dict[str, dict[str, dict[str, Any]]]", data)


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
        entries = data.setdefault(project_id(repo), {})
        old = entries.get(env.name.casefold(), {})
        kept = {k: old[k] for k in HEARD if k in old}
        entries[env.name.casefold()] = {**kept, **asdict(env)}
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


def _raw(repo: Repo, name: str) -> dict[str, Any]:
    return _load(repo).get(project_id(repo), {}).get(name.casefold(), {})


def clock_line(name: str, skew: int) -> str | None:
    if abs(skew) <= SKEW_S:
        return None
    side = "ahead of" if skew > 0 else "behind"
    return (
        f"clock: {name} is {round(abs(skew) / 60)} min {side} the Board; lease times are the "
        "Board's"
    )


def heard(repo: Repo, name: str, cr: str | None, said: str) -> str | None:
    """A command from a logged-in machine: keep when it was heard, for it and for the CR it names,
    and how far its clock (`said`, its UTC time) is from this one; the clock line when over a
    minute."""
    try:
        skew = int((parse(said) - parse(now())).total_seconds()) if said else 0
    except ValueError:
        skew = 0
    with _locked(repo):
        data = _load(repo)
        entry = data.get(project_id(repo), {}).get(name.casefold())
        if entry is None:
            return None
        entry["heard"], entry["skew"] = now(), skew
        if cr:
            entry["crs"] = {**entry.get("crs", {}), cr: now()}
        write_json(_path(repo), data)
    return clock_line(str(entry.get("name", name)), skew)


def last_heard(repo: Repo, name: str, cr: str) -> str | None:
    """When a command about the CR was last heard from that machine."""
    found = _raw(repo, name).get("crs", {}).get(cr)
    return None if found is None else str(found)


def clock_lines(repo: Repo, names: set[str]) -> list[str]:
    """The clock line of each of those machines whose last command showed one."""
    lines = []
    for name in sorted(names, key=str.casefold):
        if line := clock_line(name, int(_raw(repo, name).get("skew", 0))):
            lines.append(line)
    return lines
