"""What `brief` adds for a CR's inspector and verifier so that a CR is verified once (CR-640): the
delta block of a repeat pass (its previous findings, the heads and bases judged and now, the
read-only command that shows the interdiff), the pass kinds of `brief verifier`, the checks that
are not the verifier's own, and the copies the brief saves in the CR's `work/scratch/` (never
published): the diff under review (`inspector-diff-<n>.patch`) and the checked description
(`pr-body.checked-<n>.md`). It runs no git write: no `add`, no `stash`, no commit."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from chantier.commands.brief_parts import refuse
from chantier.commands.carry import head_base
from chantier.commands.crs import cr_events, cr_worktree, short_head, work
from chantier.core import clock
from chantier.core.batch import read_batch
from chantier.core.errors import ChantierError
from chantier.core.files import read_text, write_file
from chantier.core.git import git
from chantier.core.heads import after_return, same_head
from chantier.core.records import CrEntry, EventRecord
from chantier.core.repo import Repo

PASSES = ("normal", "matrix", "description", "image")
SHOWN = 120
DIFF = "inspector-diff"
BODY = "pr-body.checked"
NOT_OWN = (
    "checks that are not yours, never run: the test suite, the fast gate, lint, types, any check "
    "CI or the Driver owns. Proof: the forge's check list at the head, the Driver's `before "
    "first push at <sha7>` notes. Way out: one single case, when the CR changes what the check "
    "covers; say so in verify.md"
)
_HEAD_LINE = re.compile(r"^\s*Head:\s*`?([0-9a-fA-F]{7,40})", re.M)
_COPY_HEAD = re.compile(r"^# chantier copy: head (\S+) base (\S*)", re.M)
_MARKS = re.compile(r"\b(at|from)\s+`?[0-9a-f]{7,40}\b", re.IGNORECASE)
_COUNT = re.compile(
    r"\b\d[\d,]*\s+(?:new\s+|added\s+|changed\s+|touched\s+)?"
    r"(?:commits?|files?|lines?|insertions?|deletions?|LOC)\b",
    re.IGNORECASE,
)


def scratch(repo: Repo, c: CrEntry) -> Path:
    return work(repo, c) / "scratch"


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


def _numbered(folder: Path, stem: str, suffix: str) -> list[tuple[int, Path]]:
    found = []
    for p in folder.glob(f"{stem}-*{suffix}") if folder.is_dir() else []:
        m = re.fullmatch(rf"{re.escape(stem)}-(\d+){re.escape(suffix)}", p.name)
        if m:
            found.append((int(m[1]), p))
    return sorted(found)


def _save(folder: Path, stem: str, suffix: str, text: str) -> tuple[Path | None, Path]:
    """Save `text` as the next numbered copy unless the latest holds it: `(previous, current)`,
    the previous copy being the latest one that is not the current."""
    copies = _numbered(folder, stem, suffix)
    if copies and read_text(copies[-1][1]) == text:
        current = copies[-1][1]
        return (copies[-2][1] if len(copies) > 1 else None), current
    current = folder / f"{stem}-{(copies[-1][0] if copies else 0) + 1}{suffix}"
    write_file(current, text)
    return (copies[-1][1] if copies else None), current


def diff_under_review(wt: Path, base: str | None) -> str:
    """The worktree against its base, untracked files included, read-only git. The first line
    names the head and the base."""
    head = git("rev-parse", "HEAD", cwd=wt, check=False)
    out = [f"# chantier copy: head {head} base {base or ''}\n"]
    out.append(git("diff", "--no-color", "--no-ext-diff", base or "HEAD", cwd=wt, raw=True))
    names = git("ls-files", "-o", "--exclude-standard", "-z", cwd=wt, check=False, raw=True)
    for name in sorted(n for n in names.split("\0") if n):
        out.append(
            git(
                "diff",
                "--no-color",
                "--no-index",
                "--",
                "/dev/null",
                name,
                cwd=wt,
                check=False,
                raw=True,
            )
        )
    return "".join(out)


def _copy_state(path: Path) -> tuple[str, str]:
    m = _COPY_HEAD.search(read_text(path))
    return (m[1], m[2]) if m else ("", "")


def _interdiff(old: tuple[str, str], new: tuple[str, str]) -> list[str]:
    """The read-only command that shows what a rebase or a round changed, from the heads and
    bases judged and now (a rebase: `range-diff`; a round: the two heads)."""
    (oh, ob), (nh, nb) = old, new
    if oh and nh and oh == nh and ob == nb:
        return ["interdiff: none, the head and the base are the ones judged"]
    if ob and nb and ob != nb and oh and nh:
        return [f"interdiff (rebase): git range-diff {ob}..{oh} {nb}..{nh}"]
    if oh and nh:
        return [f"interdiff (round): git diff {oh} {nh}"]
    return ["interdiff: no head recorded for the previous pass: read the whole"]


def _states(old: tuple[str, str], new: tuple[str, str]) -> list[str]:
    def s(x: tuple[str, str]) -> str:
        return f"head {short_head(x[0]) or '?'} base {short_head(x[1]) or '?'}"

    return [f"judged: {s(old)}; now: {s(new)}"]


def _head_of(note: Path) -> str:
    m = _HEAD_LINE.search(read_text(note))
    return m[1] if m else ""


def _verdict_base(events: list[EventRecord], head: str) -> str:
    for e in reversed(events):
        if e.kind == "verdict" and same_head(e.head, head) and e.base:
            return str(e.base)
    return ""


def _last_findings(folder: Path) -> Path | None:
    """The last `verify.md` or `matrix-r<n>.md`, the later written: a short pass writes its own
    note (`verify-description.md`, `verify-image.md`) and is never read here."""
    names = [p for p in [folder / "verify.md", *folder.glob("matrix-r*.md")] if p.is_file()]
    return max(names, key=lambda p: p.stat().st_mtime) if names else None


def _before_return(repo: Repo, batch: str, c: CrEntry, copy: Path) -> bool:
    """The copy was saved before the CR's last `order return`: the next pass is a whole one."""
    back = [e.t for e in cr_events(repo, batch, c.id) if e.kind == "return"]
    return bool(back) and copy.stat().st_mtime < clock.parse(back[-1]).timestamp()


def inspector_lines(repo: Repo, batch: str, c: CrEntry, base: str | None) -> list[str]:
    """The inspector's delta block, and the copy of the diff it reviews saved first. Nothing when
    the worktree is not there yet, or no earlier copy exists."""
    try:
        wt = cr_worktree(c)
    except ChantierError:  # no worktree yet: nothing to review, nothing to save
        return []
    previous, current = _save(scratch(repo, c), DIFF, ".patch", diff_under_review(wt, base))
    if previous is None or _before_return(repo, batch, c, previous):
        return [f"diff under review saved: {current.as_posix()} (the first pass: a whole one)"]
    replies = sorted(
        (p for p in work(repo, c).glob("inspector-r*.json") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
    )
    old, new = _copy_state(previous), _copy_state(current)
    kept = replies[-1].as_posix() if replies else "none kept (work/inspector-r<n>.json)"
    return [
        "delta (a repeat pass): judge what the interdiff touches and each finding left open; "
        "carry every other claim as `carried from <sha7>: <reason>`; read only the parts of "
        "the specification the delta touches",
        f"previous reply: {kept}",
        f"previous copy: {previous.as_posix()}",
        f"current copy: {current.as_posix()}",
        f"compare: git diff --no-index {previous.as_posix()} {current.as_posix()}",
        *_states(old, new),
        *(_interdiff(old, new)[:1] if old[1] != new[1] else []),
    ]


def verifier_lines(repo: Repo, batch: str, c: CrEntry, args: argparse.Namespace) -> list[str]:
    """The verifier's lines for its pass kind: the checks that are not its own and the delta
    block (normal pass), the description or the images (the short passes)."""
    kind = getattr(args, "pass_kind", None) or "normal"
    folder = work(repo, c)
    if kind == "matrix":
        return ["pass: matrix probe (it gets the matrix; no delta block)"]
    if kind == "image":
        images = [Path(p).as_posix() for p in args.image]
        return [
            "pass: image, the images below only; open each once, a later pass opens only a "
            "new or changed one",
            *(f"image: {p}" for p in images),
            f"write the result of the look in {(folder / 'verify-image.md').as_posix()}, not "
            "in verify.md",
        ]
    if kind == "description":
        return _description_lines(repo, c)
    lines = [f"pass: normal; {NOT_OWN}"]
    found = _last_findings(folder)
    try:
        wt = cr_worktree(c)
    except ChantierError:  # no worktree: no head to compare
        return lines
    events = after_return(cr_events(repo, batch, c.id))
    judged = not events or events[0].kind != "return" or any(e.kind == "verdict" for e in events)
    if found is None or not judged:  # nothing judged since a return: a whole pass
        return lines
    head = git("rev-parse", "HEAD", cwd=wt, check=False)
    base = head_base(repo, read_batch(repo, batch), c, wt, head)
    old_head = _head_of(found)
    old = (old_head, _verdict_base(events, old_head) if old_head else "")
    new = (head, base.sha if base else "")
    return [
        *lines,
        "delta (a repeat pass): judge what the interdiff touches and each finding left open; "
        "carry every other claim as `carried from <sha7>: <reason>`; read only the parts of "
        "the specification the delta touches",
        f"previous findings: {found.as_posix()}",
        *_states(old, new),
        *_interdiff(old, new),
    ]


def _description_lines(repo: Repo, c: CrEntry) -> list[str]:
    folder, body = work(repo, c), work(repo, c) / "pr-body.md"
    note = (folder / "verify-description.md").as_posix()
    if not body.is_file():
        return [f"pass: description; no {body.as_posix()} yet"]
    previous, current = _save(scratch(repo, c), BODY, ".md", read_text(body))
    lines = [
        f"pass: description, the posted text {body.as_posix()} only (copy kept: "
        f"{current.as_posix()}); write the result in {note}, not in verify.md"
    ]
    if previous is not None:
        lines += [
            f"not the first: judge the items {note} failed, or what changed since the copy of "
            "the last check, and what a new round makes the text owe",
            f"changed: git diff --no-index {previous.as_posix()} {body.as_posix()}",
        ]
    return lines


def _plain(text: str) -> str:
    return _MARKS.sub(r"\1 <sha>", text.replace("\r\n", "\n")).strip()


def body_drift(repo: Repo, c: CrEntry) -> str | None:
    """The words of a description that changed after its check, SHA marks apart, or None: no
    copy, no body or no change."""
    body = work(repo, c) / "pr-body.md"
    copies = _numbered(scratch(repo, c), BODY, ".md")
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
