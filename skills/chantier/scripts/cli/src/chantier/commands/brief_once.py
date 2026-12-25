"""What `brief` adds for a CR's inspector and verifier so that a CR is verified once (CR-640): the
delta block of a repeat pass (its previous findings, the heads and bases judged and now, the
read-only command that shows the interdiff), the pass kinds of `brief verifier`, the checks that
are not the verifier's own, and the copies saved in the CR's `work/scratch/` (never published).
`core/review_copies.py` writes the lines and the copies; here is what the record says of the CR,
and, for a CR held elsewhere, the hand-over of it to the Driver's machine, which has the worktree
and `work/`. It runs no git write."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

from chantier.commands.brief_parts import refuse
from chantier.commands.carry import head_base
from chantier.commands.crs import cr_events, cr_worktree, work
from chantier.commands.holder import holder_of
from chantier.commands.place import base_told
from chantier.core import observation, places, review_copies
from chantier.core.errors import ChantierError
from chantier.core.files import read_text
from chantier.core.git import git
from chantier.core.heads import after_return
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo

PASSES = ("normal", "matrix", "description", "image")
SHOWN = 120
_MARKS = re.compile(r"\b(at|from)\s+`?[0-9a-f]{7,40}\b", re.IGNORECASE)
_COUNT = re.compile(
    r"\b\d[\d,]*\s+(?:new\s+|added\s+|changed\s+|touched\s+)?"
    r"(?:commits?|files?|lines?|insertions?|deletions?|LOC)\b",
    re.IGNORECASE,
)


def check_pass_args(role: str, args: argparse.Namespace) -> None:
    """`--pass` and `--image` are the verifier's; an image pass needs an image."""
    kind = getattr(args, "pass_kind", None)
    images = getattr(args, "image", None) or []
    if (kind or images) and role != "verifier":
        raise refuse(f"--pass and --image are for the verifier only, not {role}")
    if images and kind != "image":
        raise refuse("--image goes with --pass image")
    if kind == "image" and not images:
        raise refuse("--pass image needs --image <path> (repeatable)")


def _worktree(c: CrEntry) -> Path | None:
    """The CR's worktree on this machine, None when its Driver has not created it."""
    try:
        return cr_worktree(c)
    except ChantierError:
        return None


def _base(repo: Repo, d: BatchRecord, c: CrEntry) -> str:
    """The base the worktree's head sits on, "" when there is no worktree or no base found."""
    if places.away(c):
        seen = places.seen(c)
        return base_told(repo, d, c, seen) if seen else ""
    if (wt := _worktree(c)) is None:
        return ""
    found = head_base(repo, d, c, wt, git("rev-parse", "HEAD", cwd=wt, check=False))
    return found.sha if found else ""


def _said(repo: Repo, batch: str, d: BatchRecord, c: CrEntry, args: Any) -> dict[str, Any]:
    """What the record says, for `review_copies.lines`."""
    events = cr_events(repo, batch, c.id)
    returns = [e.t for e in events if e.kind == "return"]
    since = after_return(events)
    verdicts = [e for e in since if e.kind == "verdict"]
    return {
        "role": args.role,
        "pass": getattr(args, "pass_kind", None) or "normal",
        "images": [Path(p).as_posix() for p in getattr(args, "image", None) or []],
        "base": _base(repo, d, c),
        "returned": returns[-1] if returns else "",
        "judged": not since or since[0].kind != "return" or bool(verdicts),
        "verdicts": [[e.head, e.base] for e in verdicts],
    }


def review_lines(
    repo: Repo, batch: str, d: BatchRecord, c: CrEntry, args: argparse.Namespace
) -> list[str]:
    """The inspector's or the verifier's own lines. For a CR held elsewhere, the mark the
    Driver's machine fills, and nothing when another machine asks."""
    if args.role not in ("inspector", "verifier"):
        return []
    if holder_of(repo, c) is None:
        said = _said(repo, batch, d, c, args)
        return review_copies.lines(said, _worktree(c), work(repo, c))
    if not places.served_to(c):
        return []
    observation.give("review", _said(repo, batch, d, c, args))
    return [review_copies.MARK]


def _plain(text: str) -> str:
    return _MARKS.sub(r"\1 <sha>", text.replace("\r\n", "\n")).strip()


def body_drift(repo: Repo, c: CrEntry) -> str | None:
    """The words of a description that changed after its check, SHA marks apart, or None: no
    copy, no body or no change."""
    body = work(repo, c) / "pr-body.md"
    copies = review_copies.numbered(work(repo, c) / "scratch", review_copies.BODY, ".md")
    if not copies or not body.is_file():
        return None
    if _plain(read_text(body)) == _plain(read_text(copies[-1][1])):
        return None
    return (
        "the description changed after its check: pr-body.md differs from "
        f"{copies[-1][1].as_posix()}; no new pass is started, the hand-back is not refused"
    )


def count_lines(repo: Repo, c: CrEntry) -> list[str]:
    """The lines of `work/pr-body.md` that hold a count of commits, files or lines, with the way
    out; advice only."""
    body = work(repo, c) / "pr-body.md"
    if not body.is_file():
        return []
    found = []
    for n, line in enumerate(read_text(body).splitlines(), 1):
        if _COUNT.search(line) and "STALE" not in line:
            text = " ".join(line.split())
            text = text if len(text) <= SHOWN else text[: SHOWN - 3] + "..."
            found.append(
                f"advice: pr-body.md line {n} holds a count of commits, files or lines, which "
                f"drifts with the base: remove it, or use a figure a command printed: {text}"
            )
    return found
