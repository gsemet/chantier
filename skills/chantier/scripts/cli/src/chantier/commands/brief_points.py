"""The points file of `chantier brief retro-critic --points <file>`: its refusals, its path, its
form and the numbered points of the brief's `=== points` section. A point starts at a line
beginning `- ` in the first column; the indented lines after it belong to it. One with no text at
all, on its first line or after, is no point and takes no number. Blank lines, `#` headings and
one-line comments are skipped; any other line is refused, so that nothing is dropped in silence."""

from __future__ import annotations

import re
from pathlib import Path

from chantier.core.errors import EXIT_PRECONDITION, ChantierError

CRITIC = "retro-critic"
MARK = "- "
HEADING = re.compile(r"#{1,6}(\s|$)")
NO_CRITIC = "start no critic: help retro-critic"


def _refuse(text: str) -> ChantierError:
    return ChantierError(f"brief: {text}", EXIT_PRECONDITION)


def check_points_word(role: str, points: str | None) -> None:
    """The refusals that need no state: `--points` is the retro critic's, and it needs one."""
    if role != CRITIC:
        if points is not None:
            raise _refuse(f"--points is for {CRITIC} only, not {role}")
    elif points is None:
        raise _refuse(f"{CRITIC}: no point to judge (no --points <file>); {NO_CRITIC}")


def _find(given: str, planning: Path) -> Path:
    """A relative path is looked for in the planning folder first, then in the working folder."""
    path = Path(given)
    in_planning = planning / path
    return in_planning if not path.is_absolute() and in_planning.is_file() else path


def _read(path: Path) -> list[str]:
    """The file's lines: UTF-8, a leading byte-order mark and CRLF accepted. Split on LF alone,
    so every other character of a point is kept as written."""
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except OSError as e:
        raise _refuse(f"cannot read {path.as_posix()}: {e.strerror or e}") from e
    except UnicodeDecodeError as e:
        raise _refuse(f"cannot read {path.as_posix()}: not UTF-8 ({e.reason})") from e
    return text.replace("\r\n", "\n").split("\n")


def _comment(line: str) -> bool:
    """A comment that opens in the first column and closes on its line, with nothing after it."""
    bare = line.rstrip()
    return bare.startswith("<!--") and bare.endswith("-->") and bare.count("-->") == 1


def _parse(path: Path, lines: list[str]) -> list[list[str]]:
    """Each point's lines, its leading `- ` removed. A heading ends the current point; a blank
    line or a comment does not."""
    points: list[list[str]] = []
    open_point = False
    for number, line in enumerate(lines, 1):
        if line.startswith(MARK):
            points.append([line.removeprefix(MARK)])
            open_point = True
        elif HEADING.match(line):
            open_point = False
        elif not line.strip() or _comment(line):
            continue
        elif open_point and line[0] in " \t":
            points[-1].append(line)
        else:
            raise _refuse(
                f"{CRITIC}: {path.as_posix()} line {number} is not a point: a point is a "
                f'"{MARK}" item, its further lines indented'
            )
    return points


def points_section(given: str, planning: Path) -> str:
    """The brief's `=== points` section: the file's points numbered in order."""
    path = _find(given, planning)
    points = [p for p in _parse(path, _read(path)) if any(line.strip() for line in p)]
    if not points:
        raise _refuse(f"{CRITIC}: {path.as_posix()} holds no point to judge; {NO_CRITIC}")
    numbered = (f"{n}. " + "\n".join(point) for n, point in enumerate(points, 1))
    return "\n".join(["=== points", *numbered])
