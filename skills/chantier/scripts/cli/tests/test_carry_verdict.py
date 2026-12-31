"""What a clean move is for the verdict and the inspections (`-U0` patch-ids and the place of each
block) against the long gate's exact patch-ids, on small real git repositories."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import sh
from test_gate_carry import git_at

from chantier.commands.crs import carry_check
from chantier.core.heads import Judged

LINES = [f"line {i}" for i in range(1, 31)]
BLOCKS = ["head", *[x for _ in range(4) for x in ("a", "b", "c", "")]]


def text(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def put(wt: Path, name: str, lines: list[str], message: str) -> str:
    (wt / name).write_text(text(lines), encoding="utf-8", newline="\n")
    sh("git", "add", name, cwd=wt)
    git_at(wt, "commit", "-qm", message)
    return sh("git", "rev-parse", "HEAD", cwd=wt)


def edit(lines: list[str], at: int, new: list[str], drop: int = 1) -> list[str]:
    """`lines` with `drop` lines from the 1-based `at` replaced by `new`."""
    return [*lines[: at - 1], *new, *lines[at - 1 + drop :]]


class World:
    """A repository on `main` (f.txt and blocks.txt), a CR commit on it, and a new base."""

    def __init__(self, wt: Path) -> None:
        self.wt = wt
        sh("git", "init", "-q", "-b", "main", str(wt))
        put(wt, "f.txt", LINES, "f")
        self.main = put(wt, "blocks.txt", BLOCKS, "blocks")
        sh("git", "checkout", "-q", "-b", "cr", cwd=wt)

    def cr(self, name: str, lines: list[str]) -> str:
        return put(self.wt, name, lines, "cr")

    def base(self, name: str, lines: list[str]) -> str:
        """A new base: main plus one commit; `cr` is then rebased onto it."""
        sh("git", "checkout", "-q", "-b", "newbase", self.main, cwd=self.wt)
        return put(self.wt, name, lines, "base")

    def rebase(self, onto: str) -> str:
        sh("git", "checkout", "-q", "cr", cwd=self.wt)
        git_at(self.wt, "rebase", "-q", "--onto", onto, self.main)
        return sh("git", "rev-parse", "HEAD", cwd=self.wt)

    def hand(self, onto: str, name: str, lines: list[str], message: str = "cr") -> str:
        """The CR's commit made again by hand on `onto`, as a rebase that moved or changed it."""
        sh("git", "checkout", "-q", "-B", "cr", onto, cwd=self.wt)
        return put(self.wt, name, lines, message)


def _moved(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    base = w.base("f.txt", edit(LINES, 1, ["new top a", "new top b", "line 1"]))
    return old, base, w.rebase(base)


def _context(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    base = w.base("f.txt", edit(LINES, 18, ["BASE eighteen"]))
    return old, base, w.rebase(base)


def _context_insert(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["line 20", "CR inserted"]))
    base = w.base("f.txt", edit(LINES, 18, ["BASE eighteen"]))
    return old, base, w.rebase(base)


def _elsewhere(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 10, ["line 10", "CR added"]))
    base = w.base("g.txt", ["unrelated"])
    return old, base, w.hand(base, "f.txt", edit(LINES, 25, ["line 25", "CR added"]))


def _block_kept(w: World) -> tuple[str, str, str]:
    old = w.cr("blocks.txt", edit(BLOCKS, 7, ["b", "CR added"]))
    base = w.base("blocks.txt", ["top", *BLOCKS])
    return old, base, w.rebase(base)


def _other_block(w: World) -> tuple[str, str, str]:
    old = w.cr("blocks.txt", edit(BLOCKS, 7, ["b", "CR added"]))
    base = w.base("g.txt", ["unrelated"])
    return old, base, w.hand(base, "blocks.txt", edit(BLOCKS, 11, ["b", "CR added"]))


def _renamed(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    base = w.base("f2.txt", LINES)
    sh("git", "rm", "-q", "f.txt", cwd=w.wt)
    git_at(w.wt, "commit", "-qm", "rename")
    base = sh("git", "rev-parse", "HEAD", cwd=w.wt)
    return old, base, w.hand(base, "f2.txt", edit(LINES, 20, ["CR twenty"]))


def _rewritten_spot(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    base = w.base("f.txt", edit(LINES, 20, ["BASE twenty"]))
    return (
        old,
        base,
        w.hand(base, "f.txt", edit(edit(LINES, 20, ["BASE twenty"]), 20, ["CR twenty"])),
    )


def _changed_line(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    base = w.base("g.txt", ["unrelated"])
    return old, base, w.hand(base, "f.txt", edit(LINES, 20, ["CR twenty-one"]))


def _added(w: World) -> tuple[str, str, str]:
    old = w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    base = w.base("g.txt", ["unrelated"])
    w.rebase(base)
    return old, base, put(w.wt, "h.txt", ["more"], "one more")


def _dropped(w: World) -> tuple[str, str, str]:
    w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    old = w.cr("h.txt", ["second"])
    base = w.base("g.txt", ["unrelated"])
    w.rebase(base)
    sh("git", "reset", "-q", "--hard", "HEAD~1", cwd=w.wt)
    return old, base, sh("git", "rev-parse", "HEAD", cwd=w.wt)


def _dashes(w: World) -> tuple[str, str, str]:
    """An added line `++ x` reads `+++ x` in the diff: a line of a hunk, not a file header."""
    old = w.cr("f.txt", edit(edit(LINES, 5, ["++ x"]), 25, ["CR twenty-five"]))
    base = w.base("f.txt", edit(LINES, 1, ["new top a", "new top b", "line 1"]))
    return old, base, w.rebase(base)


def _folded(w: World) -> tuple[str, str, str]:
    w.cr("f.txt", edit(LINES, 20, ["CR twenty"]))
    old = w.cr("h.txt", ["second"])
    base = w.base("g.txt", ["unrelated"])
    w.rebase(base)
    sh("git", "reset", "-q", "--soft", "HEAD~2", cwd=w.wt)
    git_at(w.wt, "commit", "-qm", "folded")
    return old, base, sh("git", "rev-parse", "HEAD", cwd=w.wt)


# case -> (build, the verdict carries, the long gate carries)
CASES: dict[str, tuple[Callable[[World], tuple[str, str, str]], bool, bool]] = {
    "the base moves the CR's lines only": (_moved, True, True),
    "the base changes a context line, the CR replaces a line": (_context, True, False),
    "the base changes a context line, the CR inserts a line": (_context_insert, True, False),
    "the same added line lands elsewhere in the file": (_elsewhere, False, False),
    "the line stays in its block of several identical ones": (_block_kept, True, True),
    "the line lands in another identical block": (_other_block, False, True),
    "the base renames the file": (_renamed, False, False),
    "the base rewrote the very spot": (_rewritten_spot, False, False),
    "an added line of the CR changes": (_changed_line, False, False),
    "a commit is added": (_added, False, False),
    "a commit is dropped": (_dropped, False, False),
    "a commit is folded": (_folded, False, False),
    "a line of a hunk reads like a file header": (_dashes, True, True),
}


@pytest.mark.parametrize("case", list(CASES))
def test_the_verdict_and_the_gate_do_not_use_the_same_test(tmp_path: Path, case: str) -> None:
    build, verdict, gate = CASES[case]
    w = World(tmp_path / "w")
    old, base, head = build(w)
    judged = Judged(old, w.main, old)
    for what, expected in (("verdict", verdict), ("pass", gate)):
        got = carry_check(w.wt, judged, head, base, what)
        assert (got is None) is expected, (what, got)


def test_a_changed_commit_is_named_for_the_verdict(tmp_path: Path) -> None:
    w = World(tmp_path / "w")
    old, base, head = _changed_line(w)
    got = carry_check(w.wt, Judged(old, w.main, old), head, base, "verdict")
    assert got is not None and f"the commit is {head[:7]}" in got, got
    w = World(tmp_path / "x")
    old, base, head = _elsewhere(w)
    got = carry_check(w.wt, Judged(old, w.main, old), head, base, "verdict")
    assert got is not None and head[:7] in got and "out of its place" in got, got
