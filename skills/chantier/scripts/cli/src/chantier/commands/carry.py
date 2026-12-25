"""The base a head sits on, and the carry `ship` records over a rebase."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, NamedTuple

from chantier.commands.crs import (
    Across,
    Judged,
    carry_at,
    carry_check,
    conflict_cut,
    dirty_files,
    judged_gate,
    judged_verdict,
    last_verdict,
    short_head,
)
from chantier.commands.tree import read_folder
from chantier.core import places
from chantier.core.ended import ENDED
from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.core.git import git, run
from chantier.core.heads import gate_passed
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.stack_parts import owes_run, parts
from chantier.stacks import chain, stack_base


class Base(NamedTuple):
    """The branch a head sits on and its remote tip's full SHA."""

    branch: str
    sha: str


def _ancestor(wt: Path, older: str, newer: str) -> bool:
    p = subprocess.run(
        ["git", "merge-base", "--is-ancestor", older, newer],
        cwd=wt,
        capture_output=True,
        check=False,
    )
    return p.returncode == 0


def base_refs(repo: Repo, d: BatchRecord, c: CrEntry) -> list[tuple[str, str]]:
    """The candidates of `head_base`, in order: each branch name and the ref that holds its tip."""
    remote = repo.config["remote"]
    names = [
        stack_base(d, c, repo),
        c.pr_base or "",
        stack_base(d, c, repo, planned=True),
        repo.config["default_branch"] or "",
    ]
    refs = [(n, f"{remote}/{n}") for n in names if n]
    for o in d.crs:
        if o.id != c.id and o.status != "cancelled" and o.branch:
            refs += [(o.branch, f"{remote}/{o.branch}"), (o.branch, f"refs/heads/{o.branch}")]
    return list(dict.fromkeys(refs))


def head_base(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> Base | None:
    """The base a head actually sits on: the nearest to the head, among the candidates' tips that
    are its ancestors. The candidates: the start base, the PR's base as `ship` last read it, the
    planned place and the default branch (each by its remote tip), then every other CR of the
    batch that is not cancelled (its branch's remote tip and its local tip). A tie goes to the
    first in that order; `Base.branch` is the branch name. None when none is an ancestor. For a
    CR held elsewhere, the tips its machine said below the head count too: this clone's refs may
    be older than that machine's. Read only."""
    seen = places.seen(c) if places.away(c) else None
    told = {t.ref: t.sha for t in seen.tips} if seen else {}
    found: dict[str, Base] = {}
    for name, ref in base_refs(repo, d, c):
        for at in filter(None, (ref, told.get(ref))):
            tip = git("rev-parse", "--verify", "--quiet", f"{at}^{{commit}}", cwd=wt, check=False)
            if tip and _ancestor(wt, tip, head):
                found.setdefault(tip, Base(name, tip))
    if not found:
        return None
    # the nearest: the one fewest commits below the head (every other tip is its ancestor)
    return min(
        found.values(), key=lambda b: int(git("rev-list", "--count", f"{b.sha}..{head}", cwd=wt))
    )


def base_keys(base: Base | None) -> dict[str, str]:
    """The `base` key a `gate` or `verdict` event records: none when no base was found."""
    return {"base": base.sha} if base else {}


def carry_reason(wt: Path, j: Judged, head: str, base: Base | None, what: str) -> str | None:
    """Why the pass or verdict judged at `j` does not carry to `head` on `base`, or None. A ref
    git cannot read gives the reason `<ref> cannot be read`."""
    try:
        return carry_check(wt, j, head, base.sha if base else None, what)
    except ChantierError as e:
        return str(e)


def _below(wt: Path, older: str, newer: str) -> bool:
    """Whether `older` is an ancestor of `newer`; a ChantierError in git's words when git cannot
    tell."""
    code, _, err = run("merge-base", "--is-ancestor", older, newer, cwd=wt)
    if code not in (0, 1):
        said = " ".join(err.split()) or f"git merge-base exited {code}"
        raise ChantierError(said, EXIT_EXTERNAL)
    return code == 0


def _tip(wt: Path, ref: str) -> str:
    return git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=wt, check=False)


def carried_across(  # noqa: PLR0913, PLR0917 - the CR, its worktree and the two heads
    repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, origin: str, head: str
) -> Across:
    """What a pass at `origin`, carried to `head`, came across: the other CRs of the batch, not
    ended, whose branch's remote tip is below `head` and was not below `origin`, bottom of the
    stack first. A head or a tip git cannot read says why instead. A CR with no remote tip and no
    PR pushed nothing. Read only."""
    ordered = [x.id for x in chain(d)]
    others = sorted(
        (x for x in d.crs if x.id != c.id and x.status not in ENDED and x.branch),
        key=lambda x: ordered.index(x.id) if x.id in ordered else len(ordered),
    )
    found: list[str] = []
    try:
        if not _tip(wt, origin):
            return Across(unread=f"{short_head(origin)} cannot be read")
        for o in others:
            ref = f"{repo.config['remote']}/{o.branch}"
            tip = _tip(wt, ref)
            if not tip and o.pr:
                return Across(unread=f"{ref} cannot be read")
            if tip and _below(wt, tip, head) and not _below(wt, tip, origin):
                found.append(o.id)
    except ChantierError as e:
        return Across(unread=" ".join(str(e).split()))
    return Across(tuple(found))


def across_tail(d: BatchRecord, c: CrEntry, head: str, origin: str, across: Across) -> str:
    """The end of the `carried:` and hand-back lines: what the carried pass came across, and the
    run that is owed over it. Empty when it came across nothing."""
    if not across:
        return ""
    since = f"{', '.join(across.crs)} below since {short_head(origin)}"
    said = f"what it crossed could not be read: {across.unread}" if across.unread else since
    if owes_run(d, c):
        owed = f"run owed at {short_head(head)}"
        return f"; {said}; {owed}" if across.unread else f"; {owed}: {said}"
    top = next((p[-1] for p in parts(d) if any(x.id == c.id for x in p)), None)
    covered = f" ({top.id}'s run covers it)" if top is not None and top.id != c.id else ""
    return f"; {said}{covered}"


def handback_words(  # noqa: PLR0913, PLR0917 - the CR, the line so far and what was carried
    repo: Repo, d: BatchRecord, c: CrEntry, gate: str, passed: tuple[str, str], across: Across
) -> str:
    """The long gate's and the verdict's words of a ready hand-back line: `gate` (empty, exempt or
    waived) as it stands, then replaced or followed by what `passed`, the heads of the carried
    pass and verdict, carried over a clean rebase, and by what the pass came across."""
    carried, verdict = passed
    if not (carried or verdict):
        return gate
    head = str(c.head)
    onto = head_base(repo, d, c, read_folder(repo, c), head)
    how = f"(clean rebase onto {onto.branch if onto else stack_base(d, c, repo)})"
    tail = across_tail(d, c, head, carried, across)  # empty when it came across nothing
    if carried and carried == verdict:
        return f", long gate and verdict carried from {short_head(carried)} {how}{tail}"
    if carried:
        gate = f", long gate carried from {short_head(carried)} {how}"
    if verdict:
        gate += f", verdict carried from {short_head(verdict)} {how}"
    return gate + tail


def move_state(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path) -> dict[str, str]:
    """The head and the base's SHA a `phase <cr> rebase` or a `ship` records, for the next move to
    be compared with: empty when the worktree holds uncommitted work or no base is found. Read
    only."""
    try:
        if dirty_files(wt):
            return {}
        head = git("rev-parse", "HEAD", cwd=wt)
        base = head_base(repo, d, c, wt, head)
    except ChantierError:
        return {}
    return {"head": head, "base_sha": base.sha} if base else {}


def base_sha_key(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> dict[str, str]:
    """The `base_sha` key a `ship` event records: the base's SHA, for the next move's
    comparison; empty when no base is found."""
    base = head_base(repo, d, c, wt, head)
    return {"base_sha": base.sha} if base else {}


def recorded_move(events: list[EventRecord], head: str) -> Judged | None:
    """The latest state recorded before this move (a `phase` of `rebase` or a `ship`, after the
    last `ship --conflict`) at a head other than `head`, as a Judged; None when there is none."""
    for e in reversed(events[conflict_cut(events) + 1 :]):
        if e.kind in {"phase", "ship"} and e.head and e.base_sha:
            if e.kind == "phase" and e.phase != "rebase":
                continue
            if e.head == head:
                return None  # the head stands where it was recorded: no move
            return Judged(str(e.head), str(e.base_sha), str(e.head))
    return None


def _inspector_line(  # noqa: PLR0913, PLR0917 - the CR, its worktree, the head and what was recorded
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord], head: str, base: Base | None
) -> str | None:
    """What this move owes the inspector when no verdict is on record: a line, or None when the
    head did not move from the recorded state."""
    after = events[conflict_cut(events) + 1 :]  # a `ship --conflict` voids what came before
    seen = next(
        (e for e in reversed(after) if e.kind in {"phase", "ship"} and e.head and e.base_sha),
        None,
    )
    if seen is not None and seen.head == head:
        return None
    moved = recorded_move(events, head)
    if moved is None:
        return (
            "off: no state was recorded before this move (`phase <cr> rebase`): it is not "
            "proved clean; a delta inspection is owed"
        )
    why = carry_reason(read_folder(repo, c), moved, head, base, "verdict")
    if why is None:
        return "no new inspector is owed (clean move); the first verifier still is"
    return f"off: {why}; a delta inspection is owed"


def _no_verdict_line(  # noqa: PLR0913, PLR0917 - the CR, its worktree, the head and what was recorded
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord], head: str, base: Base | None
) -> list[str]:
    if c.kind == "release" or judged_verdict(events) is not None:
        return []
    said = _inspector_line(repo, d, c, events, head, base)
    return [said] if said else []


def ship_carry(
    repo: Repo, d: BatchRecord, c: CrEntry, head: str, events: list[EventRecord]
) -> tuple[dict[str, Any], list[str]]:
    """What `ship` (without `--conflict`) records of a pass and a verdict that carry to the head
    it ships: the `carry` event's keys (empty when nothing carried) and the lines to print
    (`carried:` and `off:`). A head with its own judgment or a carry already needs nothing. A
    carried pass also records what it came across."""
    wt = read_folder(repo, c)
    base = head_base(repo, d, c, wt, head)
    wanted = [("gate_from", "pass", judged_gate(events), gate_passed(events, head))]
    if c.kind != "release":
        own = last_verdict(events, head) == "VERIFIED"
        wanted.append(("verdict_from", "verdict", judged_verdict(events), own))
    keys: dict[str, Any] = {}
    off: list[str] = []
    says = _no_verdict_line(repo, d, c, events, head, base)
    for key, what, j, own in wanted:
        if own or j is None or carry_at(events, head, key):
            continue
        why = carry_reason(wt, j, head, base, what)
        if why is None:
            keys[key] = j.origin
        else:
            noun = "pass" if what == "pass" else "verdict VERIFIED"
            off.append(f"the {noun} at {short_head(j.head)} does not carry: {why}")
            if what == "verdict":
                says.append("off: a delta inspection and a delta verifier pass are owed")
    tail = ""
    if origin := keys.get("gate_from"):
        across = carried_across(repo, d, c, wt, origin, head)
        keys.update(across.keys())
        tail = across_tail(d, c, head, origin, across)
    if keys:
        keys = {"head": head, "base": base.sha if base else "", **keys}
    if keys.get("verdict_from"):
        says.append("no new inspector and no new verifier is owed (clean move)")
    return keys, [*_lines(keys, base, off, tail), *says]


def _lines(keys: dict[str, Any], base: Base | None, off: list[str], tail: str) -> list[str]:
    gate, verdict = keys.get("gate_from"), keys.get("verdict_from")
    onto = f"(clean rebase onto {base.branch if base else '?'})"
    if gate and verdict and gate == verdict:
        said = f"long gate and verdict from {short_head(gate)}"
    elif gate or verdict:
        said = " and ".join(
            f"{word} from {short_head(sha)}"
            for word, sha in (("long gate", gate), ("verdict", verdict))
            if sha
        )
    else:
        return [f"off: {x}" for x in off]
    return [f"carried: {said} {onto}{tail}", *[f"off: {x}" for x in off]]
