"""The move of a planning folder's content into another, maybe on another drive: everything that
moves is copied over nothing, then the source is deleted, each entry only while it is still what the
target holds, or what the survey saw of it. No link is followed."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
from dataclasses import dataclass, field
from pathlib import Path

from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.core.files import is_link, remove_link, retry
from chantier.lifecycle.plan_survey import Survey


@dataclass
class Left:
    """What stays in the source after the move, by path."""

    changed: list[str] = field(default_factory=list)  # changed or new since the copy
    held: list[str] = field(default_factory=list)  # could not be deleted

    def __len__(self) -> int:
        return len(self.changed) + len(self.held)


def copy(source: Path, target: Path, found: Survey) -> None:
    """Everything that moves, byte for byte with its modification time. Each folder and file is
    created exclusively: two names the target's drive takes for one fail the copy. On a failure,
    what this run made is removed and the source is whole."""
    made: list[Path] = []
    try:
        there = {rel for rel in found.folders if (target / rel).is_dir()}
        new = [rel for rel in found.folders if rel not in there]
        for rel in new:
            (target / rel).mkdir()
            made.append(target / rel)
        for rel in found.files:
            with open(source / rel, "rb") as read, open(target / rel, "xb") as write:
                made.append(target / rel)  # ours from here: a half-written file goes too
                shutil.copyfileobj(read, write)
            shutil.copystat(source / rel, target / rel)
        for rel in reversed(new):
            shutil.copystat(source / rel, target / rel)
    except BaseException as e:
        remains = _remove([p for p in reversed(made) if os.path.lexists(p)])
        if not isinstance(e, Exception):
            raise
        by_hand = f"; remove by hand: {', '.join(remains)}" if remains else ""
        raise ChantierError(
            f"migrate: the copy failed ({e}): the source is whole and what this run copied was "
            f"removed{by_hand}; fix the cause, then run migrate again",
            EXIT_EXTERNAL,
        ) from e


def marks(source: Path, found: Survey) -> dict[str, str]:
    """What is deleted without a copy, as it is before the copy: each folder, each link and each
    file of this machine's state, by its mark."""
    seen = dict.fromkeys(found.folders, "folder")
    todo = [*found.links, *(name.rstrip("/") for name in found.state)]
    while todo:
        rel = todo.pop()
        if (mark := _mark(source / rel)) is None:
            continue
        if mark == "folder":
            try:
                todo += [f"{rel}/{name}" for name in os.listdir(source / rel)]
            except OSError:
                continue
        seen[rel] = mark
    return seen


def delete(source: Path, target: Path, found: Survey, seen: dict[str, str], keep: Path) -> Left:
    """Delete what the source holds but `keep`: a copied file only while the target holds its very
    bytes, anything else only while it is as `seen`."""
    left = Left()
    copied = set(found.files)

    def empty(folder: Path, prefix: str) -> None:
        try:
            with os.scandir(folder) as listed:
                entries = list(listed)
        except OSError:
            left.held.append(folder.as_posix())
            return
        for entry in entries:
            path, rel = Path(entry.path), prefix + entry.name
            if path == keep:
                continue
            if rel in copied:
                unchanged = _same(path, target / rel)
            else:
                unchanged = rel in seen and seen[rel] == _mark(path)
            if not unchanged:
                left.changed.append(path.as_posix())
            elif seen.get(rel) == "folder":
                before = len(left)
                empty(path, f"{rel}/")
                if len(left) == before:
                    _drop(path, left)
            else:
                left.held += _remove([path])

    empty(source, "")
    return left


def delete_root(source: Path, lock: Path, left: Left) -> None:
    """The released lock, then the source's folder itself once nothing else stays."""
    left.held += _remove([lock])
    if not left:
        _drop(source, left)


def _drop(folder: Path, left: Left) -> None:
    """Remove an emptied folder; one that holds something again stays as changed."""
    try:
        _unlink(folder)
    except OSError:
        try:
            filled = any(folder.iterdir())
        except OSError:
            filled = False
        (left.changed if filled else left.held).append(folder.as_posix())


def _same(path: Path, copied: Path) -> bool:
    """The target holds the very bytes of this file, in a file of its own."""
    try:
        if is_link(os.lstat(path)) or os.path.samefile(path, copied):
            return False
        return path.read_bytes() == copied.read_bytes()
    except OSError:
        return False


def _mark(path: Path) -> str | None:
    """What an entry is: a link's target, a folder, a file's digest; None when it cannot be read."""
    try:
        st = os.lstat(path)
        if is_link(st):
            return f"link to {os.readlink(path)}"
        if stat.S_ISDIR(st.st_mode):
            return "folder"
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _unlink(path: Path) -> None:
    """Remove one file, empty folder or link (never its target); a read-only one (git's objects,
    on Windows) is made writable first."""
    st = os.lstat(path)
    if is_link(st):
        remove_link(path)
        return
    if not st.st_mode & stat.S_IWUSR:
        os.chmod(path, st.st_mode | stat.S_IWUSR)
    retry(path.rmdir if stat.S_ISDIR(st.st_mode) else path.unlink)


def _remove(paths: list[Path]) -> list[str]:
    """Remove each path, in order; those that could not be."""
    remains = []
    for path in paths:
        try:
            _unlink(path)
        except OSError:
            remains.append(path.as_posix())
    return remains
