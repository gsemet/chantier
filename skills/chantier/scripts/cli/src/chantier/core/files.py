"""Reading and writing files: atomic writes, the OS locks, the planning folder's .gitignore."""

from __future__ import annotations

import json
import os
import re
import stat
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any, TypeVar

from chantier.core.errors import EXIT_USAGE, ChantierError

if TYPE_CHECKING:
    from chantier.store import PlanStore

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl


_T = TypeVar("_T")
LOCK_TIMEOUT_S = 30
HELD_WAIT_S = 10.0  # how long a CR folder move waits for a held folder on Windows
FRONTMATTER = re.compile(r"\A\ufeff?---[ \t]*\n(?:.*?\n)?---[ \t]*(?:\n|\Z)", re.S)
HEADING_LINE = re.compile(r"#{1,6} (.*)")
LEAD = re.compile(r"^\ufeff?[#\s]*(?:change\s+specification\s*:\s*)?", re.I)


def markdown_title(text: str) -> str:
    """A document's title: its first heading after a leading front matter, else its first
    non-blank line without its `#`s, else an empty string."""
    lines = FRONTMATTER.sub("", text.replace("\r\n", "\n"), count=1).split("\n")
    for line in lines:
        found = HEADING_LINE.match(line)
        if found:
            return found[1].strip()
    return next((ln.lstrip("# ").strip() for ln in lines if ln.strip()), "")


def heading_of(text: str) -> str | None:
    """A document's first `#` heading after a leading front matter, or None when it has none."""
    lines = FRONTMATTER.sub("", text.replace("\r\n", "\n"), count=1).split("\n")
    return next((m[1].strip() for m in map(HEADING_LINE.match, lines) if m), None)


def subject(title: str) -> str:
    """A title without its byte-order mark, its `#` and its "Change Specification:" lead,
    in any case."""
    return LEAD.sub("", title or "").strip()


TITLE_FILES = ("03-change-spec.md", "01-intent.md", "intake/request.md")


def title_source(store: PlanStore, folder: Path) -> tuple[str, str | None]:
    """A CR folder's own title and the file it is read from (None when it is the folder's name):
    the first heading of its specification, intent or request, else that file's first line."""
    for name in TITLE_FILES:
        rel = rel_in(store.root, folder / name)
        if store.is_file(rel):
            title = subject(markdown_title(store.read_text(rel, "replace")))
            if title:
                return title, name
    return folder.name, None


def try_lock(f: IO[str]) -> bool:
    """Take the exclusive lock on an open lock file without waiting; False if another holds it."""
    if sys.platform == "win32":
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    else:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True


def unlock(f: IO[str]) -> None:
    if sys.platform == "win32":
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(f, fcntl.LOCK_UN)


def retry(op: Callable[..., _T], *args: Any) -> _T:
    """Windows refuses to open a file while another process renames over it, and to rename over
    one another process has open: both are brief, so try again for up to a second."""
    for _ in range(100):
        try:
            return op(*args)
        except PermissionError:
            if sys.platform != "win32":
                raise
            time.sleep(0.01)
    return op(*args)


def on_windows() -> bool:
    return sys.platform == "win32"


def retry_held(op: Callable[..., _T], *args: Any) -> _T:
    """`retry` for a folder move: on Windows a folder cannot move while a process holds it (its
    working directory, an open file), so try again for up to `HELD_WAIT_S`, with a growing pause
    (0.05 s to 0.5 s), then raise the last `PermissionError`. On POSIX, one call."""
    if not on_windows():
        return op(*args)
    deadline = time.monotonic() + HELD_WAIT_S
    pause = 0.05
    while True:
        try:
            return op(*args)
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(pause)
            pause = min(pause * 2, 0.5)


def read_text(path: Path, errors: str = "strict") -> str:
    """A planning folder's file. Windows PowerShell 5.1 (`Set-Content -Encoding utf8`,
    `Out-File`) starts what an agent writes with a byte-order mark: read through it. Writes
    stay plain UTF-8."""
    return retry(path.read_text, "utf-8-sig", errors)


def read_json(path: Path) -> Any:
    return json.loads(read_text(path))


def write_file(path: Path, text: str) -> None:
    """Write by atomic rename, so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:  # `\n` on Windows too
        f.write(text)
    retry(os.replace, tmp, path)


def write_bytes(path: Path, data: bytes) -> None:
    """Write bytes as they are by atomic rename: a text's line endings stay the caller's."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    retry(os.replace, tmp, path)


def write_json(path: Path, data: Any, *, ensure_ascii: bool = True) -> None:
    write_file(path, json.dumps(data, indent=2, ensure_ascii=ensure_ascii) + "\n")


def rel_in(root: Path, path: Path) -> str:
    """`path`'s place under `root` as a forward-slash rel (`.` for the root itself), by its text
    alone: no resolve, no disk. Only a path not lexically under `root` is resolved, and refused,
    as the store's guard refuses it, when it still leaves `root`."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        pass
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise ChantierError(
            f"path must be inside the planning folder: {path}", EXIT_USAGE
        ) from None


_REPARSE = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT
_DIRECTORY = 0x10  # FILE_ATTRIBUTE_DIRECTORY
_NAME_SURROGATE = 0x20000000  # a reparse tag that names another path: a symlink, a junction


def is_link(st: os.stat_result) -> bool:
    """An `lstat`'s entry is a link: a symlink (file or folder), or on Windows a junction or any
    reparse point that names another path. A reparse point that names none (a cloud or dedup
    file) is the file it holds."""
    if stat.S_ISLNK(st.st_mode):
        return True
    if not getattr(st, "st_file_attributes", 0) & _REPARSE:
        return False
    tag = getattr(st, "st_reparse_tag", 0)
    return not tag or bool(tag & _NAME_SURROGATE)


def entry_is_link(entry: os.DirEntry[str]) -> bool:
    """`is_link` for a folder's entry, at no extra call: POSIX reads the entry's type, Windows its
    cached attributes."""
    if entry.is_symlink():
        return True
    if not on_windows():
        return False
    try:
        return is_link(entry.stat(follow_symlinks=False))
    except OSError:
        return False


def link_leaves(path: str | Path, real_root: Path) -> bool:
    """A link's resolved target is not inside `real_root` (already resolved): a dangling link's
    target is where it points, so a dangling link out leaves too."""
    try:
        target = Path(os.path.realpath(path))
    except (OSError, ValueError):
        return True
    return not target.is_relative_to(real_root)


def remove_link(path: Path) -> None:
    """The link entry itself, never its target: a junction or a folder symlink by `rmdir` on
    Windows, anything else by `unlink` (POSIX unlinks a folder symlink). An entry that is not a
    link raises `ValueError`, untouched."""
    st = os.lstat(path)
    if not is_link(st):
        raise ValueError(f"not a link: {path}")
    if on_windows() and getattr(st, "st_file_attributes", 0) & _DIRECTORY:
        os.rmdir(path)
    else:
        os.unlink(path)


def is_lock(name: str) -> bool:
    """The locks of a running batch: `.lock`, `.lifecycle.lock`, `.long-gate.*`."""
    return name in {".lock", ".lifecycle.lock"} or name.startswith(".long-gate.")


def inside(root: Path, rel: str) -> Path | None:
    """The path in the planning folder, or None when it leaves it, does not exist, or is a
    lock: no absolute path, no drive, no NUL, nothing through a link that leaves it (the board's
    file endpoint answers `404`)."""
    if (
        "\x00" in rel
        or rel.startswith(("/", "\\"))
        or re.match(r"^[A-Za-z]:", rel)
        or Path(rel).is_absolute()
        or any(is_lock(part) for part in re.split(r"[\\/]", rel))
    ):
        return None
    try:
        target = (root / rel).resolve()
    except (OSError, ValueError):
        return None
    return target if target.is_relative_to(root) and target.exists() else None


# The files that stay on the steering machine, never published by the surface's git: a running
# batch's own files, the locks, the seat, the detailed logs.
IGNORED = (
    "STATUS.md",
    "STATUS.json",
    ".lock",
    ".lifecycle.lock",
    ".long-gate.lock",
    ".long-gate.run",
    ".long-gate.stop",
    ".long-gate.*.lock",
    ".long-gate.*.run",
    ".long-gate.*.stop",
    ".long-gate.queue/",
    ".lease-hold.*.run",
    ".batch-number",
    ".closing-*",
    "seat.json",
    "board-journal.jsonl",
    "board-seen.jsonl",
    "forge-journal.jsonl",
    "/issues.json",
    "arrivals-told.json",
    "/4-batch/batch.json",
    "/4-batch/events.jsonl",
    "/4-batch/brief.md",
    "**/work/gates/",
    "**/work/scratch/",
    "**/work/**/artifacts-*/",
    "*.log",
    "*.tmp",
)


_IGNORE_HEAD = "# chantier: local files of a running batch and detailed logs, never published"


_ignored_done: set[str] = set()


def ensure_gitignore(changes: Path) -> None:
    """Write or complete the planning folder's own `.gitignore`, before any local file exists."""
    key = str(changes)
    if key in _ignored_done or not changes.is_dir():
        return
    path = changes / ".gitignore"
    have = read_text(path).splitlines() if path.is_file() else []
    missing = [e for e in IGNORED if e not in have]
    if missing:
        add = ([] if _IGNORE_HEAD in have else [_IGNORE_HEAD]) + missing
        write_file(path, "\n".join([*have, *add]) + "\n")
    _ignored_done.add(key)
