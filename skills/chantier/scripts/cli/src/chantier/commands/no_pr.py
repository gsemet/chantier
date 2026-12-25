"""`handback <cr> ready <note> --no-pr`: the CR opens no PR. Only uncommitted or untracked files
refuse; the verdict, the branch's own commits, the CRs above that hold them, a recorded PR and
the release cases are warnings, recorded with the head they were read at, for the user to see
before `order accept`. A plain study has no branch: neither its worktree nor its commits are read,
and only a recorded PR warns. A study that asked for a PR has one, read as a CR's but with no
verdict, and is warned that it opens none."""

from __future__ import annotations

from pathlib import Path

from chantier.commands.crs import carry_at, cr_events, dirty_files, last_verdict, short_head
from chantier.core import no_pr, places
from chantier.core.batch import Batch
from chantier.core.ended import ABANDONED
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import default_branch, git, is_ancestor
from chantier.core.heads import after_return, same_head
from chantier.core.no_pr_record import NoPr
from chantier.core.observation import Observation
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.rails import is_held, is_parked
from chantier.stack_apart import leave_stack_starts

_GONE = ("cancelled", ABANDONED)  # a CR that left: it delivers nothing


def hand_back(repo: Repo, b: Batch, c: CrEntry, note: str, reason: str) -> list[str]:
    """The ready hand-back with no PR; `reason` is the block it ends, when the CR was blocked."""
    read = no_pr.opens_pr(c)
    local = read and not places.away(c) and c.worktree and Path(c.worktree).is_dir()
    wt = Path(c.worktree) if local else None
    told = places.seen(c) if read and places.away(c) else None
    if (wt is not None and dirty_files(wt)) or (told is not None and told.changed):
        raise ChantierError(
            f"refused: {c.id}'s worktree has uncommitted changes or untracked files: commit them "
            "(a hand-back with no PR only lists them), or move the findings to the CR's folder",
            EXIT_PRECONDITION,
        )
    seen = _look(repo, b, c, (wt, told), note)
    b.log(
        "handback",
        c.id,
        result="ready",
        note=note,
        no_pr=True,
        **({"verdict": seen.verdict} if seen.verdict else {}),
        head=seen.head,
        **({"from_blocked": reason} if reason else {}),
    )
    if reason:
        c.append("notes", f"ready after blocked: {reason}")
    b.touch(c, status="ready", no_pr=seen, stacked=False)
    if reason:
        b.touch(c, blocked_reason=None)
    c.clear_phase()
    leave_stack_starts(b, c)  # it takes no place: no CR starts on its branch
    return _lines(c, note, reason)


def _lines(c: CrEntry, note: str, reason: str) -> list[str]:
    word = no_pr.findings_words(c)
    verdict = no_pr.verdict_words(c) if no_pr.qualifier(c) == "" else ""
    seen = "each warning" if no_pr.is_study(c) else "the verdict and each warning"
    lines = [
        f"[driver {c.id}→foreman] hand-back {word}: {note}",
        f"{c.id} {word}: it opens no PR; the user's `order accept {c.id}` ends it done",
        *([verdict] if verdict else []),
        *no_pr.warnings_of(c),
        f"show the user {seen} before "
        f'`order accept {c.id} --note "<the user\'s words>"` (`help no-pr-accept`)',
    ]
    if reason:
        lines[1] += f"; it was blocked: {reason}"
    return lines


def _unchecked(c: CrEntry) -> str:
    where = f"{places.worktree_of(c) or '(none)'}{places.tail(c)}"
    return f"no worktree at {where}: its files were not checked"


def _look(
    repo: Repo, b: Batch, c: CrEntry, at: tuple[Path | None, Observation | None], note: str
) -> NoPr:
    """What the hand-back sees, from git and the CR's events, nothing written; `at`: the worktree
    here, or what its machine said of it. Of a plain study, only a recorded PR."""
    if not no_pr.opens_pr(c):
        pr = c.pr or c.merged_pr
        return NoPr(
            head="",
            findings=note,
            verdict="",  # no Verifier by design: no verdict to show, not even `no verdict`
            verified=None,
            commits=[],
            uncounted=False,
            above=[],
            pr=pr,
            warnings=_pr_warning(pr),
        )
    wt, told = at
    cwd = wt or (repo.clone if repo.external else repo.root)
    study = no_pr.is_study(c)  # it asked for a PR: its branch is read, no Verifier is awaited
    made = wt is not None or told is not None
    unmade = study and not made and not _commit(cwd, _ref(c))  # no branch: nothing of its own
    ref = "HEAD" if wt else _ref(c)
    head = told.head if told else git("rev-parse", "--verify", "--quiet", ref, cwd=cwd, check=False)
    verdict, older = ("", None) if study else _verdict(cr_events(repo, b.id, c.id), head)
    found = [] if unmade else _own_commits(repo, b.record, c, (cwd, head))
    commits = [f"{short_head(sha)} {subject}" for sha, subject in found or []]
    above = _above(cwd, b.record, c, [sha for sha, _ in found or []])
    pr = c.pr or c.merged_pr
    warnings = [
        *([no_pr.none_opened(c)] if study else []),
        *([] if made or unmade else [_unchecked(c)]),
        *([] if study else _verdict_warning(verdict, head, older)),
        *_commit_warnings(repo, c, commits, found is None),
        *_above_warning(above),
        *_pr_warning(pr),
        *_release_warnings(c),
    ]
    return NoPr(
        head=head,
        findings=note,
        verdict=verdict,
        verified=older,
        commits=commits,
        uncounted=found is None,
        above=above,
        pr=pr,
        warnings=warnings,
    )


def _ref(c: CrEntry) -> str:
    return f"refs/heads/{c.branch}"


def _verdict(events: list[EventRecord], head: str) -> tuple[str, str | None]:
    """The last verdict at the head (a carried one counts), and with none the head of the latest
    older `VERIFIED`."""
    last = last_verdict(events, head)
    if last:
        return (no_pr.VERIFIED if last == no_pr.VERIFIED else no_pr.NOT_VERIFIED), None
    if carry_at(events, head, "verdict_from"):
        return no_pr.VERIFIED, None
    older = next(
        (
            e.head
            for e in reversed(after_return(events))
            if e.kind == "verdict" and e.result == no_pr.VERIFIED and not same_head(e.head, head)
        ),
        None,
    )
    return no_pr.NO_VERDICT, older


def _default_ref(repo: Repo, cwd: Path) -> str:
    remote = repo.config["remote"]
    branch = repo.config["default_branch"] or default_branch(cwd, remote)
    return f"{remote}/{branch}"


def _commit(cwd: Path, ref: str) -> str:
    """The commit a ref or a SHA names, or "" when git cannot read it."""
    return git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=cwd, check=False)


def _refs(cwd: Path, x: CrEntry) -> list[str]:
    """The commits a CR stands at: its recorded head and its local branch."""
    refs = [x.head or "", _ref(x) if x.branch else ""]
    return [sha for ref in refs if ref and (sha := _commit(cwd, ref))]


def _below(d: BatchRecord, c: CrEntry) -> list[CrEntry]:
    """The CRs under this one: the CRs it depends on, through theirs, and in a stack or a series
    the CRs before it that hold a place."""
    by_id = {x.id: x for x in d.crs}
    ids: set[str] = set()
    todo = list(c.after)
    while todo:
        x = by_id.get(todo.pop())
        if x is not None and x.id not in ids:
            ids.add(x.id)
            todo.extend(x.after)
    if d.mode in {"stack", "series"}:
        ids |= {
            x.id
            for x in d.crs
            if x.order < c.order
            and x.status not in _GONE
            and not (is_held(x) or is_parked(x) or no_pr.holds_no_place(x))
        }
    return [by_id[i] for i in ids if i != c.id]


def _own_commits(
    repo: Repo, d: BatchRecord, c: CrEntry, at: tuple[Path, str]
) -> list[tuple[str, str]] | None:
    """The commits at the head contained neither in the remote default branch nor in a CR below,
    oldest first; None when they cannot be counted."""
    cwd, head = at
    default = _commit(cwd, _default_ref(repo, cwd))
    if not head or not default or not _commit(cwd, head):
        return None
    under = [sha for x in _below(d, c) for sha in _refs(cwd, x)]
    out = git("log", "--reverse", "--format=%H%x09%s", head, "--not", default, *under, cwd=cwd)
    return [(sha, subject) for sha, _, subject in (row.partition("\t") for row in out.splitlines())]


def _above(cwd: Path, d: BatchRecord, c: CrEntry, shas: list[str]) -> list[str]:
    """The other CRs, not below, whose head or branch holds one of the own commits."""
    if not shas:
        return []
    skip = {c.id, *(x.id for x in _below(d, c))}
    return [
        x.id
        for x in sorted(d.crs, key=lambda x: x.order)
        if x.id not in skip
        and x.status not in _GONE
        and any(is_ancestor(sha, ref, cwd=cwd) for ref in _refs(cwd, x) for sha in shas)
    ]


def _verdict_warning(verdict: str, head: str, older: str | None) -> list[str]:
    if verdict == no_pr.VERIFIED:
        return []
    at = f" at {short_head(head)}" if head else ""
    was = f" (VERIFIED at {short_head(older)}, an older head)" if older else ""
    return [f"{verdict}{at}{was}: the findings are not verified; the user decides"]


def _commit_warnings(repo: Repo, c: CrEntry, commits: list[str], uncounted: bool) -> list[str]:
    if uncounted:
        remote = repo.config["remote"]
        ref = f"{remote}/{repo.config['default_branch'] or '<default branch>'}"
        return [
            f"own commits not counted: {c.branch} or {ref} cannot be read; the branch and "
            "worktree will be kept"
        ]
    if not commits:
        return []
    n = len(commits)
    return [
        f"{n} commit{'' if n == 1 else 's'} of its own on {c.branch}: {'; '.join(commits)}. "
        "None is shipped by this hand-back; the branch and worktree will be kept; if this code "
        "should ship, take the CR back and have it open a PR"
    ]


def _above_warning(above: list[str]) -> list[str]:
    if not above:
        return []
    return [
        f"{', '.join(above)} holds these commits: its PR would deliver them; check that this is "
        "wanted, else rebase it without them"
    ]


def _pr_warning(pr: str | None) -> list[str]:
    if not pr:
        return []
    return [
        f"a PR is recorded: {pr}; chantier does not read its state and never closes it: check it "
        "on the forge, and close or merge it there as wanted"
    ]


def _release_warnings(c: CrEntry) -> list[str]:
    lines = []
    if c.kind == "release":
        lines.append(
            f"a release that published ends with `handback {c.id} ready <release link or tag>`, "
            "without --no-pr: check which one is meant"
        )
    if c.fix_for:
        lines.append(
            f"it fixes {c.fix_for}: once accepted, {c.fix_for} no longer waits for this fix, and "
            "no code was fixed by it: check that the defect is handled"
        )
    return lines
