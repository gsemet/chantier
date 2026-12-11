"""Data written by a newer chantier: one finding for the process's life, the first cause wins.

The readers the surface server already runs note what they meet above this build (a version, a
record's schema, a client's name); the server publishes the finding as `newer` and refuses the
writes (`board/api/ops.py`). Versions are compared as versions, never as text; an equal or lower
one, or one that cannot be read, notes nothing. A restart is the only way out of a finding."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from chantier import __version__
from chantier.core.clock import now

CHECK_EVERY_S = 60.0  # how often the server reads its own build's version again, at most
BUILD = Path(__file__).resolve().parents[1] / "__init__.py"
_NUMBERS = re.compile(r"\d+(?:\.\d+)*")
_CLIENT = re.compile(r"chantier-[a-z]+/(\S+)")
_VERSION_LINE = re.compile(r'^__version__\s*=\s*"([^"]*)"', re.MULTILINE)

_found: dict[str, dict[str, str]] = {}  # at most one entry, `newer`


def found() -> dict[str, str] | None:
    """The finding, `{since, running, cause}`; None while nothing newer was met."""
    entry = _found.get("newer")
    return dict(entry) if entry else None


def reset() -> None:
    """Forget the finding (the tests'; a server forgets it by being restarted)."""
    _found.clear()


def _note(cause: str) -> None:
    _found.setdefault("newer", {"since": now(), "running": __version__, "cause": cause})


def _parts(version: object) -> tuple[int, ...] | None:
    if not isinstance(version, str) or not _NUMBERS.fullmatch(version):
        return None
    return tuple(int(n) for n in version.split("."))


def higher(version: object, than: str = __version__) -> bool:
    """Whether `version` is above `than` (by default the running build's)."""
    left, right = _parts(version), _parts(than)
    if left is None or right is None:
        return False
    width = max(len(left), len(right))
    return left + (0,) * (width - len(left)) > right + (0,) * (width - len(right))


def note_version(version: object, what: str) -> None:
    """Note `version` when it is above this build's; `what` names where it was met."""
    if higher(version):
        _note(f"{what} {version}")


def note_schema(value: object, known: int, name: str, word: str = "schema") -> None:
    """Note a record's schema (or, with `word`, a line's version) above the one this build reads."""
    if type(value) is int and value > known:
        _note(f"{name}: {word} {value}, this build reads {known}")


def note_json_schema(text: str, known: int, name: str) -> None:
    """The same, from the text of a record its model refused; a text that is not JSON notes
    nothing (its reader names it)."""
    try:
        data = json.loads(text)
    except ValueError:
        return
    if isinstance(data, dict):
        note_schema(data.get("schema"), known, name)


def note_client(name: object) -> None:
    """Note a client that names itself `chantier-<word>/<version>` above this build's."""
    match = _CLIENT.fullmatch(name) if isinstance(name, str) else None
    if match and higher(match[1]):
        _note(f"a client runs {name}")


class BuildCheck:
    """The version of the running build's own folder, read again at most every `every` seconds."""

    def __init__(self, path: Path = BUILD, every: float = CHECK_EVERY_S):
        self.path, self.every = path, every
        self.last: float | None = None

    def __call__(self, at: float | None = None) -> None:
        at = time.monotonic() if at is None else at
        if self.last is not None and at - self.last < self.every:
            return
        self.last = at
        try:
            text = self.path.read_text("utf-8")
        except (OSError, UnicodeError):
            return
        line = _VERSION_LINE.search(text)
        if line:
            note_version(line[1], "this board's build on disk is now")
