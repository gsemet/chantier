"""The fingerprint of a project's record and the per-project cache of its state: a walk of the
folders' listings, no read, so an unchanged project answers `304` without opening a file."""

from __future__ import annotations

import hashlib
import itertools
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chantier.core.files import is_lock, rel_in

if TYPE_CHECKING:
    from chantier.store import PlanStore

# The stage folders the state reads whole; the archives and the trash are read for their last
# folders only, so a shallow walk of them is enough (a folder added or removed moves its parent).
DEEP = ("1-inbox", "2-backlog", "3-ready", "4-batch")
SHALLOW = ("5-archives", "6-trash", "5-archives/batches")
# the batch's own files are in `4-batch`
SINGLE = ("seat.json", "next-batch.json", "board-journal.jsonl", "forge-journal.jsonl")
SCRATCH = ("work", "scratch")  # a CR's throwaway files: the board does not follow them
GATES = ("work", "gates")  # the gates' logs and the workers' outputs: followed by name only


def _holds(parts: list[str], pair: tuple[str, str]) -> bool:
    """`parts` is the folder `pair` names, or is under it."""
    names = [os.path.normcase(p) for p in parts]  # as the watch's paths are on Windows
    return pair in itertools.pairwise(names)


def is_scratch(rel: str) -> bool:
    """A CR's `work/scratch/` or what is in it (`rel` with forward slashes)."""
    return _holds(rel.split("/"), SCRATCH)


def counts_for(rel: str, *, modified: bool = False) -> bool:
    """A change at `rel` (under the planning folder, forward slashes) moves what `fingerprint`
    reads: one of the single files, anything under a stage folder, or
    an entry of the archives and the trash (or what is in it: its time moves). Locks and a CR's
    `work/scratch/` never. `modified`: what was there changed, nothing appeared or went; under
    `work/gates/` (a growing log) that moves nothing."""
    parts = rel.split("/")
    if rel in ("", ".") or any(is_lock(p) for p in parts) or _holds(parts, SCRATCH):
        return False
    if modified and _holds(parts, GATES):
        return False
    if len(parts) == 1 and parts[0] in SINGLE:
        return True
    if parts[0] in DEEP:
        return True
    return any(
        parts[: len(top)] == top and len(parts) <= len(top) + 2
        for top in (s.split("/") for s in SHALLOW)
    )


def _join(base: str, name: str) -> str:
    return name if base == "." else f"{base}/{name}"


def _line(rel: str, info: tuple[int, int] | None) -> str:
    return f"{rel}:-" if info is None else f"{rel}:{info[0]}:{info[1]}"


def _deep(store: PlanStore, rel: str) -> list[str]:
    """Every entry under a folder, in order: a file's size and time (its name alone under
    `work/gates/`), a folder's name; locks and `work/scratch/` left out. A folder that cannot be
    read gives its own `-` line."""
    if not store.is_dir(rel):
        return [f"{rel}:-"]
    found: list[str] = []
    for here, dirs, listed in store.scan(rel):
        parts = here.split("/")
        names = {n for n in listed if not is_lock(n) and not _holds([parts[-1], n], SCRATCH)}
        folders = set(dirs)
        dirs[:] = sorted(folders & names)
        gates = _holds(parts, GATES)
        for name in sorted(names):
            path, info = _join(here, name), listed[name]
            if name in folders and info is None:  # a plain folder: what is in it is listed
                found.append(f"{path}:d")
            else:
                found.append(f"{path}:f" if gates else _line(path, info))
    return found


def _shallow(store: PlanStore, rel: str) -> list[str]:
    """The entries of a folder alone, a folder's time included: it moves with what is in it."""
    for here, _, listed in store.scan(rel, folder_stats=True):
        return [_line(_join(here, n), listed[n]) for n in sorted(listed) if not is_lock(n)]
    return [f"{rel}:-"]


def fingerprint(store: PlanStore, changes: Path, extra: str = "") -> str:
    """A hash of the size and modification time of what the state reads, and of `extra` (the
    live cost's marks)."""
    base = rel_in(store.root, changes)
    lines = [_line(rel, store.stat(rel)) for rel in (_join(base, name) for name in SINGLE)]
    for name in DEEP:
        lines += _deep(store, _join(base, name))
    for name in SHALLOW:
        lines += _shallow(store, _join(base, name))
    lines.append(extra)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


class StateCache:
    """The last state of each project with its fingerprint."""

    def __init__(self) -> None:
        self._last: dict[str, tuple[str, dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def peek(self, project_id: str) -> dict[str, Any] | None:
        found = self._last.get(project_id)
        return found[1] if found else None

    def get(
        self, project_id: str, print_: str, build: Callable[[], dict[str, Any]]
    ) -> dict[str, Any]:
        """The state of this fingerprint: the kept one, or the one `build` reads now."""
        with self._lock:
            found = self._last.get(project_id)
            if found and found[0] == print_:
                return found[1]
            state = build()
            self._last[project_id] = (print_, state)
            return state
