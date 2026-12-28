"""The in-project planning folder, as a store: plain files under `.agents/changes/`."""

from __future__ import annotations

import contextlib
import errno
import os
import threading
import time
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from chantier.core import files as core_files
from chantier.core.errors import (
    EXIT_CONFLICT,
    EXIT_EXTERNAL,
    EXIT_PRECONDITION,
    EXIT_USAGE,
    ChantierError,
)
from chantier.core.files import (
    ensure_gitignore,
    entry_is_link,
    is_link,
    link_leaves,
    read_text,
    rel_in,
    remove_link,
    retry,
    retry_held,
    try_lock,
    unlock,
    write_bytes,
    write_file,
    write_json,
)
from chantier.store.base import LOCAL_FILES, READ_ONLY, guard, is_published

LOCK_WAIT_S = 30  # how long `lock()` waits for another holder
LOCK_FILE = ".lifecycle.lock"


@contextlib.contextmanager
def file_lock(path: Path) -> Iterator[None]:
    """The lifecycle lock's file, held: what `lock()` takes, with nothing else written."""
    with open(path, "a+") as lock:
        deadline = time.monotonic() + LOCK_WAIT_S
        while not try_lock(lock):
            if time.monotonic() > deadline:
                raise ChantierError("CR lifecycle is locked for over 30 s")
            time.sleep(0.05)
        try:
            yield
        finally:
            unlock(lock)


class FolderStore:
    """Writes the files of the planning folder directly, atomically, under the lifecycle lock.
    It publishes nothing and refuses nothing. Building one creates no file."""

    features = frozenset({LOCAL_FILES})

    def __init__(self, changes: Path):
        self.root = changes
        self._real: Path | None = None  # `root.resolve()`, once: the guard runs on each read
        self._scope = threading.local()  # the folders `reading()` of a thread has checked

    @property
    def config_path(self) -> Path | None:
        return None

    def _real_root(self) -> Path:
        if self._real is None:
            self._real = self.root.resolve()
        return self._real

    def _p(self, rel: str, root_ok: bool = False) -> Path:
        return guard(self.root, rel, root_ok, self._real_root())

    @contextlib.contextmanager
    def reading(self) -> Iterator[None]:
        """One read-only pass over the folder (a board state): a folder it has checked for links
        is not checked again until the pass ends. Nothing lasts across passes, and a thread
        outside a pass checks on every read."""
        if getattr(self._scope, "seen", None) is not None:
            yield
            return
        self._scope.seen = set()
        try:
            yield
        finally:
            self._scope.seen = None

    def _r(self, rel: str, root_ok: bool = False, content: bool = False) -> Path | None:
        """`_p` for a read: a `rel` of plain names is checked lexically and by one `lstat` per
        component under the root, the leaf included (a component already checked in the same
        `reading()` pass is skipped); a link on the way (a symlink, a junction) gets the full
        guard (`resolve`), and when the path leaves the folder through it the read answers as
        for an absent path: None, never a refusal. Anything but plain names keeps `_p`'s
        refusal; writes keep `_p`."""
        parts = rel.split("/")
        if any(p in ("", ".", "..") or ":" in p or "\\" in p or "\x00" in p for p in parts):
            return self._p(rel, root_ok)
        seen: set[str] | None = getattr(self._scope, "seen", None)
        base = os.fspath(self.root)
        prefix = ""
        for part in parts:
            prefix = f"{prefix}/{part}" if prefix else part
            if seen is not None and prefix in seen:
                continue
            try:
                st = os.lstat(f"{base}/{prefix}")
            except OSError:
                break  # absent: nothing below it can be a link, the read itself reports it
            if is_link(st):
                try:
                    return self._p(rel, root_ok)
                except (ChantierError, OSError):
                    return None  # plain names through a link that leaves the folder: absent
            if seen is not None:
                seen.add(prefix)
        return self.root / rel

    def _absent(self, rel: str) -> FileNotFoundError:
        """What a direct read of a missing path raises, for a path through a link out."""
        path = os.fspath(self.root / rel)
        return FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)

    def _kept(self, entry: os.DirEntry[str]) -> tuple[bool, bool]:
        """Whether a folder's entry is listed (it is not a link that leaves the folder), and
        whether it is a link. A plain entry costs no call; only a link pays one resolve."""
        if not entry_is_link(entry):
            return True, False
        return not link_leaves(entry.path, self._real_root()), True

    def _names(self, folder: Path) -> list[str]:
        with os.scandir(folder) as found:
            return sorted(e.name for e in found if self._kept(e)[0])

    def read_text(self, rel: str, errors: str = "strict") -> str:
        path = self._r(rel, content=True)
        if path is None:
            raise self._absent(rel)
        return read_text(path, errors)

    def read_bytes(self, rel: str, limit: int | None = None) -> bytes:
        path = self._r(rel, content=True)
        if path is None:
            raise self._absent(rel)
        if limit is None:
            return retry(path.read_bytes)
        return retry(self._head, path, limit)

    @staticmethod
    def _head(path: Path, limit: int) -> bytes:
        with path.open("rb") as f:
            return f.read(limit)

    def exists(self, rel: str) -> bool:
        path = self._r(rel, True)
        return path is not None and path.exists()

    def is_file(self, rel: str) -> bool:
        path = self._r(rel, True)
        return path is not None and path.is_file()

    def is_dir(self, rel: str) -> bool:
        path = self._r(rel, True)
        return path is not None and path.is_dir()

    def listdir(self, rel: str) -> list[str]:
        """The folder's names, but a link that leaves the folder."""
        path = self._r(rel, True)
        if path is None:
            raise self._absent(rel)
        return self._names(path)

    def glob(self, rel: str, pattern: str) -> list[str]:
        """The names directly in the folder `rel` that match `pattern` (one name, `fnmatch`'s
        rules: case-insensitive on Windows, as `Path.glob`), but a link that leaves the folder.
        An absent folder, or one through a link out, gives none, as `Path.glob` gives."""
        path = self._r(rel, True)
        if path is None:
            return []
        try:
            names = self._names(path)
        except OSError:
            return []
        return [n for n in names if fnmatch(n, pattern)]

    def stat(self, rel: str) -> tuple[int, int] | None:
        path = self._r(rel, True)
        if path is None:
            return None
        try:
            st = path.stat()
        except OSError:
            return None
        return st.st_size, st.st_mtime_ns

    def walk(self, rel: str) -> Iterator[tuple[str, list[str], list[str]]]:
        """As `os.walk`, top-down: the folder's rel (`.` for the root), its folder names (edit
        in place to prune) and its file names. A link (a symlink, a junction) that leaves the
        folder is in neither list; one that stays is listed and never entered, so a walk costs
        no tree it does not own. An absent folder, or one through a link out, gives nothing. The
        guard runs once, on `rel`."""
        top = self._r(rel, True)
        if top is None:
            return
        yield from self._walk(rel_in(self.root, top), os.fspath(top))

    def _entries(self, path: str) -> list[tuple[os.DirEntry[str], bool, bool]] | None:
        """A folder's listed entries (not a link that leaves the folder), each with whether it is
        a folder and whether it is a link; None for a folder that cannot be read."""
        try:
            found = os.scandir(path)
        except OSError:
            return None
        listed: list[tuple[os.DirEntry[str], bool, bool]] = []
        with found:
            for entry in found:
                kept, link = self._kept(entry)
                if not kept:
                    continue
                try:
                    folder = entry.is_dir()
                except OSError:
                    folder = False
                listed.append((entry, folder, link))
        return listed

    def _walk(self, here: str, path: str) -> Iterator[tuple[str, list[str], list[str]]]:
        listed = self._entries(path)
        if listed is None:
            return
        dirs = [entry.name for entry, folder, _ in listed if folder]
        files = [entry.name for entry, folder, _ in listed if not folder]
        links = {entry.name for entry, _, link in listed if link}
        yield here, dirs, files
        for name in dirs:
            if name not in links:
                sub = name if here == "." else f"{here}/{name}"
                yield from self._walk(sub, os.path.join(path, name))

    def scan(
        self, rel: str, *, folder_stats: bool = False
    ) -> Iterator[tuple[str, list[str], dict[str, tuple[int, int] | None]]]:
        """As `walk`, each listed name with its size and modification time: the folder's rel, its
        folder names (edit in place to prune) and `{name: (size, mtime_ns)}` of all it lists. A
        file's come from the folder's listing, with no check of its path: on Windows those of a
        file a program still holds open may be old until it is closed. A link gives what it points
        to; None for what cannot be read. A plain folder gives None, but with `folder_stats` what
        a `stat` of it says (on Windows the listing's time of a folder does not move with what is
        added in it)."""
        top = self._r(rel, True)
        if top is None:
            return
        yield from self._scan(rel_in(self.root, top), os.fspath(top), folder_stats)

    def _scan(
        self, here: str, path: str, folder_stats: bool
    ) -> Iterator[tuple[str, list[str], dict[str, tuple[int, int] | None]]]:
        listed = self._entries(path)
        if listed is None:
            return
        dirs = [entry.name for entry, folder, _ in listed if folder]
        links = {entry.name for entry, _, link in listed if link}
        found: dict[str, tuple[int, int] | None] = {}
        for entry, folder, link in listed:
            found[entry.name] = None
            if folder and not link and not folder_stats:
                continue
            with contextlib.suppress(OSError):
                st = os.stat(entry.path) if folder or link else entry.stat()
                found[entry.name] = st.st_size, st.st_mtime_ns
        yield here, dirs, found
        for name in dirs:
            if name not in links:
                sub = name if here == "." else f"{here}/{name}"
                yield from self._scan(sub, os.path.join(path, name), folder_stats)

    def links(self, rel: str) -> list[str]:
        """Every link (a symlink, a junction) under the folder `rel`, at any depth, as sorted
        rels, whether it leaves the folder or not; no link is entered. An absent folder has
        none. `rel` itself gets the write guard: the scan is the start of a write."""
        top = self._p(rel)
        found: list[str] = []
        todo = [(rel_in(self.root, top), os.fspath(top))]
        while todo:
            here, path = todo.pop()
            try:
                with os.scandir(path) as listed:
                    entries = list(listed)
            except OSError:
                continue
            for entry in entries:
                name = f"{here}/{entry.name}"
                if entry_is_link(entry):
                    found.append(name)
                elif entry.is_dir(follow_symlinks=False):
                    todo.append((name, entry.path))
        return sorted(found)

    def remove_link(self, rel: str) -> None:
        """The link at `rel` itself, never its target: its folder must stay in the planning folder
        (the write guard) and the entry must be a link; a file or a folder is refused, untouched.
        An `OSError` of the removal (a held junction) is the caller's."""
        parent, _, name = rel.rpartition("/")
        if not parent or name in ("", ".", "..") or any(c in name for c in ":\\\x00"):
            raise ChantierError(f"remove_link names a link in a folder: {rel}", EXIT_USAGE)
        path = self._p(parent) / name
        if not is_link(os.lstat(path)):
            raise ChantierError(f"not a link, not removed: {rel}", EXIT_USAGE)
        remove_link(path)

    def write_text(self, rel: str, text: str) -> None:
        write_file(self._p(rel), text)

    def write_json(self, rel: str, data: Any, *, ensure_ascii: bool = True) -> None:
        write_json(self._p(rel), data, ensure_ascii=ensure_ascii)

    def write_bytes(self, rel: str, data: bytes) -> None:
        write_bytes(self._p(rel), data)

    def make_folder(self, rel: str, exist_ok: bool) -> None:
        self._p(rel).mkdir(parents=True, exist_ok=exist_ok)

    def write_config(self, data: bytes) -> None:
        raise ChantierError(READ_ONLY, EXIT_PRECONDITION)

    def move(self, rel_src: str, rel_dst: str) -> None:
        source, destination = self._p(rel_src), self._p(rel_dst)
        if not source.exists():
            raise ChantierError(f"CR folder not found: {source}", EXIT_USAGE)
        if destination.exists() or destination.is_symlink():
            raise ChantierError(f"refusing to overwrite CR folder: {destination}", EXIT_CONFLICT)
        if source == destination or source in destination.parents:
            raise ChantierError(f"invalid CR move: {source} to {destination}", EXIT_USAGE)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            retry_held(source.rename, destination)
        except OSError as e:
            if isinstance(e, PermissionError) and core_files.on_windows():
                wait = f"{core_files.HELD_WAIT_S:.3f}".rstrip("0").rstrip(".")
                raise ChantierError(
                    f"cannot move CR folder {source} to {destination}: refused for {wait} s, "
                    "the folder is likely held; nothing moved. On Windows a folder cannot move "
                    "while a process holds it: a shell or a program whose working directory is "
                    "inside it, or a file of it open in an editor or a viewer. Leave it (cd "
                    "elsewhere, close the file) and run the command again; the board need not "
                    f"stop. ({e})",
                    EXIT_EXTERNAL,
                ) from e
            raise ChantierError(
                f"cannot move CR folder {source} to {destination}: {e}", EXIT_EXTERNAL
            ) from e

    def remove(self, rel: str) -> None:
        path = self._p(rel)
        retry(path.rmdir if path.is_dir() and not path.is_symlink() else path.unlink)

    @contextlib.contextmanager
    def lock(self) -> Iterator[None]:
        self.root.mkdir(parents=True, exist_ok=True)
        self.ensure_gitignore()
        with file_lock(self.root / LOCK_FILE):
            yield

    def ensure_gitignore(self) -> None:
        """The planning folder's own `.gitignore`: written here, never refused."""
        ensure_gitignore(self.root)

    def published(self, rel: str) -> bool:
        self._p(rel, True)
        return is_published(rel)

    def check_publish(
        self, rels: list[str], *, config: bool = False, command: str | None = None
    ) -> None:
        """Returns: no backend refuses yet. The paths are checked to stay in the folder."""
        for rel in rels:
            self._p(rel, True)

    def take_unpublished(self, asked: bool) -> None:
        """Nothing is published here, so `--unpublished` changes nothing."""

    def take_init(self, rels: list[str]) -> None:
        """Nothing is published here, so `init` needs no permission."""
