"""The place of a commit's blocks on a new base: the second half of a clean move."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import NamedTuple

from chantier.core.errors import ChantierError


def _short(sha: str) -> str:
    return sha[:7]


_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class _Hunk(NamedTuple):
    file: str
    old_at: int
    old_n: int
    new_n: int

    def span(self) -> tuple[float, float]:
        """The lines of the old side it covers; an insertion covers the gap after `old_at`."""
        if self.old_n:
            return float(self.old_at), float(self.old_at + self.old_n - 1)
        return self.old_at + 0.5, self.old_at + 0.5


def _hunks(wt: Path, older: str, newer: str) -> list[_Hunk]:
    """The `-U0` hunks of `git diff older newer`, no rename detection. A file name git quotes,
    or a failing git call, raises a ChantierError: the place is then not proved."""
    p = subprocess.run(
        [
            "git",
            "-c",
            "core.quotepath=off",
            "diff",
            "-U0",
            "--no-renames",
            "--no-color",
            older,
            newer,
        ],
        cwd=wt,
        capture_output=True,
        check=False,
    )
    if p.returncode:
        raise ChantierError(f"git could not diff {_short(older)}..{_short(newer)}")
    found: list[_Hunk] = []
    name = ""
    in_body = False  # file headers end at the file's first `@@`: after it `-- x` is a line
    for ln in p.stdout.decode("utf-8", "replace").splitlines():
        if ln.startswith("diff --git "):
            in_body = False
        elif not in_body and ln.startswith(("--- ", "+++ ")):
            if ln[4:].startswith('"'):
                raise ChantierError("a file name git quotes: its place is not proved")
            side = ln[4:].split("\t")[0]
            if side != "/dev/null":
                name = side[2:]
        elif m := _HUNK.match(ln):
            in_body = True
            found.append(
                _Hunk(
                    name,
                    int(m[1]),
                    int(m[2] or 1) if m[2] != "0" else 0,
                    int(m[4] or 1) if m[4] != "0" else 0,
                )
            )
    return found


def kept_place(wt: Path, old: str, new: str) -> bool:
    """Whether the place is proved kept; a diff git cannot give or a file name it quotes: no."""
    try:
        return _kept(wt, old, new)
    except ChantierError:
        return False


def _kept(wt: Path, old: str, new: str) -> bool:
    """Whether each block `new` changes sits where `old`'s block sat, shifted only by the lines
    the base added or removed above it in that file (the diff of the two parents). A block the
    base touched, a renamed or rewritten file: not kept."""
    mine, theirs = _hunks(wt, f"{old}^", old), _hunks(wt, f"{new}^", new)
    if len(mine) != len(theirs):
        return False
    base = _hunks(wt, f"{old}^", f"{new}^")
    for a, b in zip(mine, theirs, strict=True):
        if a.file != b.file:
            return False
        shift = 0
        lo, hi = a.span()
        for h in (x for x in base if x.file == a.file):
            blo, bhi = h.span()
            if bhi < lo:
                shift += h.new_n - h.old_n
            elif blo <= hi:
                return False
        if a.old_at + shift != b.old_at:
            return False
    return True
