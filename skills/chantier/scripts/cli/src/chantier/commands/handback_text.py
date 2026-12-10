"""The texts a ready hand-back owes beside its link (`topics/cr-handback.md`): `draft on <base>:
waits for <what>` for a PR left a draft on a base that is not the default branch, and `gaps: …`
when the PR body's Known gaps lists one. Presence only: nothing is compared with the body or the
record, and no forge is read."""

from __future__ import annotations

import re

from chantier.commands.crs import cr_events, work
from chantier.core.batch import Batch
from chantier.core.files import read_text
from chantier.core.records import CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.stack_read import GAPS
from chantier.status.gate import owes_local_run

_DRAFT = re.compile(r"\bdraft on \S+: waits for\s+(?!;|gaps:)\S")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_HEADING = re.compile(r"##\s+known gaps", re.I)
_ITEM = re.compile(r"(?:[-*+]|\d+\.)\s+(.*)")
_BREAK = re.compile(r"([-*_])(?:[ \t]*\1){2,}")  # a thematic break: `* * *` is no list item


def known_gaps(body: str) -> list[str]:
    """The list items of a PR body's `## Known gaps` section that are not "None": the section
    ends at the next `## ` heading or at the fold, and HTML comments are not read."""
    inside, found = False, []
    for line in (x.strip() for x in _COMMENT.sub("", body).splitlines()):
        if line.startswith(("## ", "<details", "</details>")):
            inside = bool(_HEADING.fullmatch(line))
        elif (
            inside
            and not _BREAK.fullmatch(line)
            and (item := _ITEM.fullmatch(line))
            and item[1] not in ("None", "None.")
        ):
            found.append(item[1])
    return found


def body_text(repo: Repo, c: CrEntry) -> str:
    """The CR's `<work folder>/pr-body.md`; empty when there is none."""
    body = work(repo, c) / "pr-body.md"
    return read_text(body, errors="replace") if body.is_file() else ""


def text_missing(repo: Repo, c: CrEntry, text: str) -> list[str]:
    """The refusals for the parts the hand-back `text` lacks: none, one or both."""
    missing = []
    base = c.pr_base  # as the last `ship` read it
    if c.pr_draft and base and base != repo.config["default_branch"] and not _DRAFT.search(text):
        missing.append(
            f"refused: {c.pr} is a draft on {base}: the hand-back text names it: handback "
            f"{c.id} ready {c.pr} draft on {base}: waits for <what>"
        )
    said = GAPS.search(text)
    if c.kind != "release" and not (said and said[1].strip()) and known_gaps(body_text(repo, c)):
        missing.append(
            'refused: work/pr-body.md\'s Known gaps is not "None": the hand-back text ends with '
            "gaps: <gap>; <gap> (each bullet's first sentence, in order)"
        )
    return missing


def local_run_reminder(repo: Repo, b: Batch, c: CrEntry, handed: EventRecord) -> list[str]:
    """The line a `--no-gate` hand-back, `handed`, gets when the CR may still owe the local run."""
    if not owes_local_run(repo, b.record, c, [*cr_events(repo, b.id, c.id), handed]):
        return []
    reason = handed.no_gate
    return [
        f"owed: if the project's rules ask a local run, local gate {c.id} at {str(c.head)[:7]}: "
        f"not run; --no-gate ({reason}) does not stand for it (help local-gate)"
    ]
