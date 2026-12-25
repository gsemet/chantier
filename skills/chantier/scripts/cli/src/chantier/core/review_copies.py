"""The lines a brief adds for a CR's inspector and verifier, from a worktree, a work folder and
what the record says (`data`), with no record read here: the Board computes them for a CR of its
machine, a Driver's machine computes them for its own (`clients/held.py`). They save the copies of
`work/scratch/`: the diff under review (`inspector-diff-<n>.patch`) and the checked description
(`pr-body.checked-<n>.md`). No git write: no `add`, no `stash`, no commit."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from chantier.core import clock
from chantier.core.files import read_text, write_file
from chantier.core.git import git
from chantier.core.heads import same_head

MARK = "{review lines}"  # where a brief given to another machine takes them
DIFF = "inspector-diff"
BODY = "pr-body.checked"
NOT_OWN = (
    "checks that are not yours, never run: the test suite, the fast gate, lint, types, any check "
    "CI or the Driver owns. Proof: the forge's check list at the head, the Driver's `before "
    "first push at <sha7>` notes. Way out: one single case, when the CR changes what the check "
    "covers; say so in verify.md"
)
DELTA = (
    "delta (a repeat pass): judge what the interdiff touches and each finding left open; "
    "carry every other claim as `carried from <sha7>: <reason>`; read only the parts of "
    "the specification the delta touches"
)
_HEAD_LINE = re.compile(r"^\s*Head:\s*`?([0-9a-fA-F]{7,40})", re.M)
_COPY_HEAD = re.compile(r"^# chantier copy: head (\S+) base (\S*)", re.M)


def numbered(folder: Path, stem: str, suffix: str) -> list[tuple[int, Path]]:
    found = []
    for p in folder.glob(f"{stem}-*{suffix}") if folder.is_dir() else []:
        m = re.fullmatch(rf"{re.escape(stem)}-(\d+){re.escape(suffix)}", p.name)
        if m:
            found.append((int(m[1]), p))
    return sorted(found)


def _save(folder: Path, stem: str, suffix: str, text: str) -> tuple[Path | None, Path]:
    """Save `text` as the next numbered copy unless the latest holds it: `(previous, current)`,
    the previous copy being the latest one that is not the current."""
    copies = numbered(folder, stem, suffix)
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
        return f"head {x[0][:7] or '?'} base {x[1][:7] or '?'}"

    return [f"judged: {s(old)}; now: {s(new)}"]


def _inspector(data: dict[str, Any], wt: Path | None, folder: Path) -> list[str]:
    """The inspector's delta block, and the copy of the diff it reviews saved first. Nothing when
    the worktree is not there yet; no delta with no earlier copy, or one from before the CR's last
    `order return` (`returned`)."""
    if wt is None:
        return []
    diff = diff_under_review(wt, data["base"] or None)
    previous, current = _save(folder / "scratch", DIFF, ".patch", diff)
    returned = data["returned"]
    stale = (
        previous is not None
        and returned
        and previous.stat().st_mtime < clock.parse(returned).timestamp()
    )
    if previous is None or stale:
        return [f"diff under review saved: {current.as_posix()} (the first pass: a whole one)"]
    replies = sorted(
        (p for p in folder.glob("inspector-r*.json") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
    )
    old, new = _copy_state(previous), _copy_state(current)
    kept = replies[-1].as_posix() if replies else "none kept (work/inspector-r<n>.json)"
    return [
        DELTA,
        f"previous reply: {kept}",
        f"previous copy: {previous.as_posix()}",
        f"current copy: {current.as_posix()}",
        f"compare: git diff --no-index {previous.as_posix()} {current.as_posix()}",
        *_states(old, new),
        *(_interdiff(old, new)[:1] if old[1] != new[1] else []),
    ]


def _last_findings(folder: Path) -> Path | None:
    """The last `verify.md` or `matrix-r<n>.md`, the later written: a short pass writes its own
    note (`verify-description.md`, `verify-image.md`) and is never read here."""
    names = [p for p in [folder / "verify.md", *folder.glob("matrix-r*.md")] if p.is_file()]
    return max(names, key=lambda p: p.stat().st_mtime) if names else None


def _normal(data: dict[str, Any], wt: Path | None, folder: Path) -> list[str]:
    lines = [f"pass: normal; {NOT_OWN}"]
    found = _last_findings(folder)
    # nothing judged since a return: a whole pass
    if wt is None or found is None or not data["judged"]:
        return lines
    head = git("rev-parse", "HEAD", cwd=wt, check=False)
    judged = _HEAD_LINE.search(read_text(found))
    old_head = judged[1] if judged else ""
    old_base = next(
        (b for h, b in reversed(data["verdicts"]) if old_head and same_head(h, old_head) and b), ""
    )
    old, new = (old_head, old_base), (head, data["base"])
    return [
        *lines,
        DELTA,
        f"previous findings: {found.as_posix()}",
        *_states(old, new),
        *_interdiff(old, new),
    ]


def _description(folder: Path) -> list[str]:
    body = folder / "pr-body.md"
    note = (folder / "verify-description.md").as_posix()
    if not body.is_file():
        return [f"pass: description; no {body.as_posix()} yet"]
    previous, current = _save(folder / "scratch", BODY, ".md", read_text(body))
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


def _image(data: dict[str, Any], folder: Path) -> list[str]:
    return [
        "pass: image, the images below only; open each once, a later pass opens only a "
        "new or changed one",
        *(f"image: {p}" for p in data["images"]),
        f"write the result of the look in {(folder / 'verify-image.md').as_posix()}, not "
        "in verify.md",
    ]


def lines(data: dict[str, Any], wt: Path | None, folder: Path) -> list[str]:
    """The lines for `data` (`role`, `pass`, and what the record says), from the worktree `wt`
    (None: not there yet) and the CR's work folder."""
    if data["role"] == "inspector":
        return _inspector(data, wt, folder)
    kind = data["pass"]
    if kind == "matrix":
        return ["pass: matrix probe (it gets the matrix; no delta block)"]
    if kind == "image":
        return _image(data, folder)
    if kind == "description":
        return _description(folder)
    return _normal(data, wt, folder)
