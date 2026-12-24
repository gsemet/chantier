"""A CR that ends with no PR (`handback ready --no-pr`, then `order accept`): what its record
says, and its words. One definition, for every reader."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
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
# The kind of a CR whose result is a report. No batch runs one now (`study_join_refusal`): the
# readers below serve the studies an earlier version recorded.
STUDY = "study"
STUDY_OUT = (  # the way out of a specification marked a study, by its folder
    "a batch runs no study: run it in a Researcher session (/chantier:researcher {folder}), or "
    "remove the line if it is a change"
)
STUDY_REPORT = "04-study-report.md"  # a study's report, in its CR's folder
STUDY_LINE = re.compile(r"^kind:[ \t]*study[ \t\r]*$", re.MULTILINE)
PRUNING = "pruning"  # the kind of a CR that runs a pruning campaign on a project's test suite
PRUNING_REPORT = "04-pruning-report.md"  # a pruning campaign's report, in its CR's folder
PRUNING_LINE = re.compile(r"^kind:[ \t]*pruning[ \t\r]*$", re.MULTILINE)
PR_LINE = re.compile(r"^pr:[ \t]*yes[ \t\r]*$", re.MULTILINE)
DELIVERED = re.compile(r"^##[ \t]+Delivered by the PR[ \t\r]*$", re.MULTILINE)


def _header(text: str) -> str:
    """What stands under a specification's title, before its first section."""
    return re.split(r"^##\s", text, maxsplit=1, flags=re.MULTILINE)[0]


def says_study(text: str) -> bool:
    """A specification marked a study: its `kind: study` line, under the title, before the first
    section."""
    return STUDY_LINE.search(_header(text)) is not None


def says_pruning(text: str) -> bool:
    """A specification marked a pruning campaign: its `kind: pruning` line, under the title,
    before the first section."""
    return PRUNING_LINE.search(_header(text)) is not None


def says_pr(text: str) -> bool:
    """A `pr: yes` line under the title. It has no effect on any CR."""
    return PR_LINE.search(_header(text)) is not None


def marked_kind(text: str) -> str:
    """The kind a specification marks: `study`, else `pruning`, else none."""
    return STUDY if says_study(text) else PRUNING if says_pruning(text) else ""


def delivered_by_pr(text: str) -> list[str]:
    """The paths a study's `## Delivered by the PR` section lists: of each bullet, its first
    backticked word, else the text before a colon."""
    found = DELIVERED.search(text)
    if found is None:
        return []
    section = re.split(r"^##\s", text[found.end() :], maxsplit=1, flags=re.MULTILINE)[0]
    paths = []
    for line in section.splitlines():
        if bullet := re.match(r"^[-*][ \t]+(.+)$", line.rstrip()):
            quoted = re.search(r"`([^`]+)`", bullet[1])
            paths.append(quoted[1] if quoted else bullet[1].partition(":")[0].strip())
    return paths


def study_join_refusal(folder: str) -> ChantierError:
    """No batch takes a study: `open`, `order add` and a release's fix file."""
    return ChantierError(
        f"refused: {folder} is a study (kind: study in its specification); "
        + STUDY_OUT.format(folder=folder),
        EXIT_PRECONDITION,
    )


def is_study(c: CrEntry) -> bool:
    return c.kind == STUDY


def is_pruning(c: CrEntry) -> bool:
    return c.kind == PRUNING


def in_no_chain(c: CrEntry) -> bool:
    """A study or a pruning CR that the stack driver has not placed (`stacked`, with a PR): it
    stands in no stack's or series' chain, its base is the default branch and no CR stands on it."""
    return (is_study(c) or is_pruning(c)) and not (c.stacked and c.pr)


def opens_pr(c: CrEntry) -> bool:
    """Every CR but a plain study: it has a branch and a worktree, and ends with a PR."""
    return not is_study(c) or c.study_pr


def none_opened(c: CrEntry) -> str:
    """The warning of a study that asked for a PR and was handed back with none."""
    return f'{c.id}\'s specification asks for a PR ("pr: yes"); handed back with none'


def study_way_out(c: CrEntry) -> str:
    """The way out of a study an earlier version recorded in a batch, which nothing starts or
    advances: handed back ready, its merge or its acceptance; else its drop."""
    why = f"{c.id} is a study, and a batch runs no study: "
    if findings_ready(c):
        return f"{why}handed back with no PR, it ends with the user's `order accept {c.id}`"
    if c.status == "ready":
        return (
            f"{why}handed back with its PR {c.shown_pr() or '-'}, it ends with the user's merge "
            f"(`judge {c.id}`, then `order merged {c.id}`)"
        )
    folder = PurePosixPath(c.path or c.id).name
    return (
        f"{why}`order drop {c.id} --note P1..P4` on the "
        f"user's word, then run it in a Researcher session (/chantier:researcher {folder})"
    )


def recorded_study(c: CrEntry) -> bool:
    """A study an earlier version recorded, neither over nor handed back ready: its way out is its
    drop. A ready one keeps a ready CR's words: its merge, or its `order accept` with no PR."""
    return is_study(c) and c.status not in ENDED and c.status != "ready"


def refuse_recorded_study(c: CrEntry) -> None:
    """Refuse a step that starts or advances a study."""
    if is_study(c) and c.status not in ENDED:
        raise ChantierError(f"refused: {study_way_out(c)}", EXIT_PRECONDITION)


def refuse_study(c: CrEntry) -> None:
    """Refuse a step that ships a PR: a study with no `pr: yes` opens none."""
    if not opens_pr(c):
        raise ChantierError(
            f'refused: {c.id} is a study with no PR (no "pr: yes" in its specification): its '
            f"Driver hands back with handback {c.id} ready <report> --no-pr",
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
        parts += [none_opened(c)] if c.study_pr else []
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
