"""A CR that ends with no PR (`handback ready --no-pr`, then `order accept`): what its record
says, and its words. One definition, for every reader."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from chantier.core.ended import DONE, ENDED
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.files import rel_in
from chantier.core.records import CrEntry

if TYPE_CHECKING:
    from pathlib import Path

    from chantier.store.base import PlanStore

VERIFIED = "VERIFIED"
NOT_VERIFIED = "NOT VERIFIED"
NO_VERDICT = "no verdict"
FINDINGS_READY = "findings ready"  # a CR handed back ready with no PR, in every ready CR's place
WARNING = "warning: "
STUDY = "study"  # the kind of a CR whose result is a report, never a PR
STUDY_REPORT = "04-study-report.md"  # a study's report, in its CR's folder
STUDY_LINE = re.compile(r"^kind:[ \t]*study[ \t\r]*$", re.MULTILINE)


def says_study(text: str) -> bool:
    """A specification marked a study: its `kind: study` line, under the title, before the first
    section."""
    header = re.split(r"^##\s", text, maxsplit=1, flags=re.MULTILINE)[0]
    return STUDY_LINE.search(header) is not None


def is_study(c: CrEntry) -> bool:
    return c.kind == STUDY


def refuse_study(c: CrEntry) -> None:
    """Refuse a step that ships a PR: a study opens none."""
    if is_study(c):
        raise ChantierError(
            f"refused: {c.id} is a study: it opens no PR; its Driver hands back with "
            f"handback {c.id} ready <report> --no-pr",
            EXIT_PRECONDITION,
        )


def findings_ready(c: CrEntry) -> bool:
    """Handed back ready with no PR: it waits for the user's `order accept`."""
    return c.status == "ready" and c.no_pr is not None


def holds_no_place(c: CrEntry) -> bool:
    """A CR that takes no place in a stack or a series: findings ready, or done. Its recorded
    branch and PR, if any, are in no chain."""
    return c.status in ("ready", DONE) and c.no_pr is not None


def out_of_place(c: CrEntry, landed: frozenset[str] = frozenset()) -> bool:
    """Ended (merged, done, cancelled or abandoned), seen merged (`landed`), or holding no place
    (`holds_no_place`): no CR stands on it in a stack or a series."""
    return c.status in ENDED or holds_no_place(c) or c.id in landed


def qualifier(c: CrEntry) -> str:
    """`, NOT VERIFIED` or `, no verdict` after the word, when that is so. A study has no Verifier
    by design: it has none."""
    if is_study(c):
        return ""
    verdict = c.no_pr.verdict if c.no_pr is not None else VERIFIED
    return "" if verdict == VERIFIED else f", {verdict}"


def findings_words(c: CrEntry) -> str:
    return FINDINGS_READY + qualifier(c)


def verdict_words(c: CrEntry) -> str:
    """The verdict as the hand-back saw it, with the head it was read at; none for a study."""
    seen = c.no_pr
    if seen is None or is_study(c):
        return ""
    at = f" at {seen.head[:7]}" if seen.head else ""
    older = f" (VERIFIED at {seen.verified[:7]}, an older head)" if seen.verified else ""
    return f"verdict: {seen.verdict}{at}{older}"


def summary(c: CrEntry) -> str:
    """The hand-back's findings on one line: the verdict, the own commits, the CRs above that
    hold them and the PR. For `handed back:` and `status`."""
    seen = c.no_pr
    if seen is None:
        return ""
    n = len(seen.commits)
    commits = f"{n} commit{'' if n == 1 else 's'} of its own"
    parts = [verdict_words(c), "own commits not counted" if seen.uncounted else commits]
    if is_study(c):
        parts = ["a study: its report is its result"]
    if seen.above:
        parts.append(f"held above by {', '.join(seen.above)}")
    if seen.pr:
        parts.append(f"PR {seen.pr}")
    return "; ".join(parts)


def warnings_of(c: CrEntry) -> list[str]:
    """Each warning the hand-back recorded, as a line."""
    return [] if c.no_pr is None else [f"{WARNING}{w}" for w in c.no_pr.warnings]


def warning_lines(c: CrEntry) -> list[str]:
    """The verdict and each warning the hand-back recorded, as lines to show the user."""
    verdict = verdict_words(c)
    return [*([verdict] if verdict else []), *warnings_of(c)]


DONE_RESULT = "- Result: done without a PR"  # the line of `delivery.md` that says a CR ended done


def delivery_text(ended_at: str, words: str, pr: str | None, trace: list[str]) -> str:
    """`delivery.md` of a CR that ended done (`order accept`, `triage --done`): no archive copy in
    the code repository, whatever the project says; `trace` keeps what was warned about."""
    shown = f"{pr} (recorded, not delivered by this CR)" if pr else "none"
    lines = [
        "# Delivery",
        "",
        DONE_RESULT,
        f"- Ended: {ended_at}",
        f"- PR: {shown}",
        "- Archive in the PR: no (no PR)",
        *(f"- {t}" for t in trace),
        "",
        "## The user's words",
        "",
        words.strip(),
        "",
    ]
    return "\n".join(lines)


def accepted_trace(c: CrEntry) -> list[str]:
    """What `order accept`'s `delivery.md` keeps of the hand-back: the verdict, the kept branch
    with its head, the listed commits and the CRs above that held them."""
    seen = c.no_pr
    if seen is None:
        return []
    kept = seen.commits or seen.uncounted
    return [
        *([f"Findings: {seen.findings}"] if seen.findings else []),
        *([] if is_study(c) else [f"Verdict: {verdict_words(c).removeprefix('verdict: ')}"]),
        *([f"Branch kept: {c.branch} at {seen.head[:7] or '?'}"] if kept and c.branch else []),
        *(f"Own commit: {x}" for x in seen.commits),
        *(["Own commits: not counted"] if seen.uncounted else []),
        *([f"Held above by: {', '.join(seen.above)}"] if seen.above else []),
    ]


def is_done_delivery(text: str) -> bool:
    """A `delivery.md` that says the CR ended done."""
    return any(line.strip() == DONE_RESULT for line in text.splitlines())


def archived_done(store: PlanStore, folder: Path) -> dict[str, str]:
    """The state of an archived folder with no `STATUS.json` (`triage --done`): `done` when its
    `delivery.md` says so, else nothing."""
    try:
        text = store.read_text(rel_in(store.root, folder / "delivery.md"))
    except (OSError, ValueError):
        return {}
    return {"state": DONE} if is_done_delivery(text) else {}
