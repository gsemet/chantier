"""What `ship` reads of the posted PR body (`work/pr-body.md`): the lines that name a commit the new
head lacks, the lines that hold a count, and the description edited after its check."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from chantier.commands.brief_once import body_drift, count_lines
from chantier.commands.crs import short_head, work
from chantier.core.files import read_text
from chantier.core.git import git
from chantier.core.records import CrEntry
from chantier.core.repo import Repo

HISTORY_CHARS = 120


def log_drift(b: Any, cr: str, head: str | None, drift: str | None) -> None:
    """Log, when the description changed after its check, that it did and at which head."""
    if drift:
        b.log("body-drift", cr, head=head)


def body_notes(repo: Repo, c: CrEntry) -> tuple[list[str], str | None]:
    """The advice lines on counts and the note on a description edited after its check, and that
    drift's words (None when there is none)."""
    drift = body_drift(repo, c)
    return [*count_lines(repo, c), *([f"note: {drift}"] if drift else [])], drift


def stale_body_shas(repo: Repo, c: CrEntry, wt: Path, head: str) -> list[str]:
    """The lines of the posted PR body (`work/pr-body.md`) that name a commit of the worktree
    which is not in the new head's history (a restack made it stale). Per line, the images first,
    on every line (`STALE` and `carried from` lines included): the target of a Markdown image
    (up to the first space or `)`) or the `src` of an HTML `<img>` that holds such a commit gives
    one "shows an image from" line, and no other for that line. Then the text, the image URLs
    removed: a line holding `STALE` is left out (the template's own mark), and the SHA right
    after `carried from` (spaces, at most one backtick) is exempt by position, being the SHA the
    proof came from; the same SHA elsewhere on the line is still checked. Read-only git."""
    body = work(repo, c) / "pr-body.md"
    if not body.is_file():
        return []
    found = []
    for n, line in enumerate(read_text(body).splitlines(), 1):
        text = line.strip()
        if len(text) > HISTORY_CHARS:
            text = text[: HISTORY_CHARS - 3] + "..."
        urls = _IMAGE_MD.findall(line) + _IMAGE_HTML.findall(line)
        tok = _stale_token(" ".join(urls), wt, head) if urls else None
        if tok:
            found.append(
                f"pr-body.md line {n} shows an image from {tok[:7]}, not in "
                f"{short_head(head)}'s history: attach it with the forge's CLI: {text}"
            )
            continue
        if "STALE" in line:
            continue
        stripped = line
        for url in urls:
            stripped = stripped.replace(url, " ")
        stripped = _CARRIED_FROM.sub("carried from ", stripped)
        tok = _stale_token(stripped, wt, head)
        if tok:
            found.append(
                f"pr-body.md line {n} names {tok[:7]}, not in {short_head(head)}'s history: {text}"
            )
    return found


_IMAGE_MD = re.compile(r"!\[[^\]]*\]\(\s*<?([^\s)]+)")
_IMAGE_HTML = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"']([^\"']+)", re.IGNORECASE)
_CARRIED_FROM = re.compile(r"carried from[ \t]*`?[0-9a-f]{7,40}\b")


def _stale_token(line: str, wt: Path, head: str) -> str | None:
    """The first commit the text names that exists in the worktree and is not in the head. A token
    of digits only (a PR number, a date) is not read as a commit."""
    for tok in dict.fromkeys(re.findall(r"\b(?=[0-9a-f]{0,39}[a-f])[0-9a-f]{7,40}\b", line)):
        if not git("rev-parse", "--verify", "--quiet", f"{tok}^{{commit}}", cwd=wt, check=False):
            continue
        ancestor = subprocess.run(
            ["git", "merge-base", "--is-ancestor", tok, head],
            cwd=wt,
            capture_output=True,
            check=False,
        )
        if ancestor.returncode != 0:
            return str(tok)
    return None
