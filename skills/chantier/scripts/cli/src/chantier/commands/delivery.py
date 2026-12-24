"""The delivery of a CR: `verdict`, `ship` and `stack`."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from chantier.commands.body_check import body_notes, log_drift, stale_body_shas
from chantier.commands.carry import _ancestor, base_keys, base_sha_key, head_base, ship_carry
from chantier.commands.chain_check import check_chain, rebase_messages, refuse_off_chain
from chantier.commands.crs import (
    batch_cr,
    carry_at,
    cr_events,
    cr_worktree,
    short_head,
    work,
)
from chantier.commands.driver import context_line
from chantier.commands.driver_notes import record_own_phase
from chantier.commands.facts import stack_lines
from chantier.commands.forge_base import read_state
from chantier.commands.leases import refuse_hold
from chantier.commands.merge_check import refuse_merge_commit
from chantier.commands.release_rail import cleared_marks, refuse_held_draft, refuse_wrong_side
from chantier.core import leases, no_pr
from chantier.core.batch import read_batch, resolve_batch
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import read_text
from chantier.core.git import git
from chantier.core.heads import gate_passed
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import fix_apart, merged_release
from chantier.core.repo import Repo
from chantier.lifecycle.links import unfenced
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import cr_directory
from chantier.plugin_files import archive_path
from chantier.rails import ENDED, is_held
from chantier.stack_apart import refuse_out_of_stack
from chantier.stacks import chain

VERDICTS = ("VERIFIED", "NOT VERIFIED")
HEADING = re.compile(r" {0,3}(#{1,6})(?:\s+(.*))?$")
# a point to prove: a list item of the specification's evidence section that starts with its id
POINT = re.compile(r"\s*(?:[-*+]|\d+[.)])\s+(?:(?:\*\*|__)C(\d+)(?![0-9A-Za-z])|C(\d+)[:.)](?!\d))")
# the line of `verify.md` that answers one: its id first, after list, heading, table or bold marks
ANSWER = re.compile(r"\s*(?:(?:[-*+]|\d+[.)]|#{1,6})\s+|\|\s*)*(?:\*\*|__)?C(\d+)(?![0-9A-Za-z])")


def verdict(args: argparse.Namespace) -> list[str]:
    """A verdict on the worktree's head, in the log: the last one at a head decides. It knows a
    verdict, not a role; a card says who runs it."""
    repo = Repo.find()
    given = " ".join(" ".join(args.result).split())
    result = given.upper()
    if result not in VERDICTS:
        raise ChantierError(
            f'verdict: "{given}" is not a verdict: '
            'the accepted words are VERIFIED and "NOT VERIFIED"',
            EXIT_USAGE,
        )
    try:
        batch, d, c = batch_cr(repo, args.cr, args.batch)
    except ChantierError as e:
        raise ChantierError(str(e), EXIT_PRECONDITION) from e
    wt = cr_worktree(c)
    if git("status", "--porcelain", "--untracked-files=normal", cwd=wt):
        raise ChantierError(
            f"{c.id}: the worktree has uncommitted work: a verdict binds to a head, commit first",
            EXIT_PRECONDITION,
        )
    head = git("rev-parse", "HEAD", cwd=wt)
    if result == "VERIFIED":
        _refuse_unproved(repo, c, head)
    judged_on = base_keys(head_base(repo, d, c, wt, head))
    with RenderedBatch(repo, batch, actor="driver") as b:
        unit = leases.unit_for(b.record, c.id, args.lease)
        leases.claim(b, unit, args.lease, what=f"verdict {c.id}", required=False)
        b.log("verdict", c.id, result=result, head=head, **judged_on)
    return [f"verdict {c.id} {result} at {short_head(head)}"]


def _refuse_unproved(repo: Repo, c: CrEntry, head: str) -> None:
    """Refuse VERIFIED unless the verify note names `head` and has a line for each point."""
    note = work(repo, c) / "verify.md"
    reason = _verify_note_gap(note, head)
    if reason:
        raise ChantierError(
            f'{c.id}: verdict VERIFIED needs {note.as_posix()} with a line "Head: <full SHA>" '
            f"for the head {short_head(head)} it records: {reason}",
            EXIT_PRECONDITION,
        )
    missing = unanswered_points(cr_directory(repo, c) / c.specification, note)
    if missing:
        raise ChantierError(
            f"{c.id}: verdict VERIFIED needs a line in {note.as_posix()} for each point of "
            f"{c.specification}; none for {', '.join(missing)}: start a line with the id, then "
            'its proof, "carried from <sha7>: <reason>" or "UNVERIFIED: <reason>"',
            EXIT_PRECONDITION,
        )


def _verify_note_gap(note: Path, head: str) -> str | None:
    """Why the verify note does not name `head` (its full SHA on a `Head:` line), or None."""
    if not note.is_file():
        return "no such file"
    values = []
    for line in read_text(note).splitlines():
        rest = line.strip()
        if rest.startswith("Head:"):
            tokens = rest[len("Head:") :].split()
            values.append(tokens[0].strip("`") if tokens else "")
    if not values:
        return "no Head: line"
    if any(v.lower() == head.lower() for v in values):
        return None
    return f"its Head: line names {values[0][:7]}"


def _points(text: str) -> set[int]:
    """The ids of the points under a specification's evidence headings."""
    found: set[int] = set()
    level = 0  # of the evidence heading the line is under, 0 outside one
    for line in unfenced(text):
        if heading := HEADING.match(line):
            if len(heading[1]) <= level:
                level = 0
            if not level and re.search(r"\bevidence\b", heading[2] or "", re.IGNORECASE):
                level = len(heading[1])
        elif level and (point := POINT.match(line)):
            found.add(int(point[1] or point[2]))
    return found


def unanswered_points(spec: Path, note: Path) -> list[str]:
    """The ids of the specification's points that no line of the verify note starts with, in
    number order; none when there is no specification."""
    if not spec.is_file():
        return []
    matches = map(ANSWER.match, unfenced(read_text(note)))
    answered = {int(m[1]) for m in matches if m}
    return [f"C{n}" for n in sorted(_points(read_text(spec, "replace")) - answered)]


def _off_worktree(repo: Repo, c: CrEntry, wt: Path, head: str) -> list[str]:
    """What is off in the worktree: uncommitted changes, a head not pushed."""
    off = []
    dirty = git("status", "--porcelain", "--untracked-files=normal", cwd=wt)
    if dirty:
        what = (
            "untracked files"
            if all(ln.startswith("??") for ln in dirty.splitlines())
            else "uncommitted changes"
        )
        off.append(
            f"{what} in the worktree, not in the PR: "
            f"{' '.join(ln.split(maxsplit=1)[-1] for ln in dirty.splitlines()[:5])}"
        )
    ref = f"{repo.config['remote']}/{c.branch}"
    pushed = git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False)
    if pushed != head:
        where_ = "not pushed" if not pushed else "at " + pushed[:7]
        off.append(
            f"{ref} is {where_}, not this head: push it with chantier push {c.id} --lease <n>, "
            "then ship again"
        )
    return off


def _foreign_crs(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> list[CrEntry]:
    """The other CRs whose commits the head carries: not merged (a release: its PR), a PR recorded
    and not handed back with no PR, their recorded head or remote tip an ancestor of the head and
    not of the remote default branch. Read-only git."""
    remote = repo.config["remote"]
    main = git(
        "rev-parse", "--verify", "--quiet", f"{remote}/{repo.config['default_branch']}",
        cwd=wt, check=False,
    )  # fmt: skip
    found = []
    for o in (x for x in d.crs if not no_pr.holds_no_place(x)):  # its hand-back named who holds it
        if o.id == c.id or o.status == "merged" or merged_release(o) or not o.pr:
            continue
        refs = [o.head] if o.head else []
        tip = git("rev-parse", "--verify", "--quiet", f"{remote}/{o.branch}", cwd=wt, check=False)
        if tip:
            refs.append(tip)
        if any(_ancestor(wt, r, head) and not (main and _ancestor(wt, r, main)) for r in refs):
            found.append(o)
    return found


def _refuse_foreign(
    d: BatchRecord, foreign: list[CrEntry], c: CrEntry, on: tuple[str, str | None], head: str
) -> None:
    """Refuse a PR on the default branch, out of draft, whose head carries other CRs' commits.
    When the stack driver placed the CR and all of them sit below it in the stack, the message
    gives the stack's way out."""
    if not foreign:
        return
    pr, base = on  # the PR shipped and its base on the forge
    order = chain(d)
    ids = [x.id for x in order]
    under = order[: ids.index(c.id)] if c.stacked and c.id in ids else []
    if all(o.id in [x.id for x in under] for o in foreign):
        way = (
            f"They are below {c.id} in the stack: first put the PR back to draft on the forge, "
            f"`stack --draft {c.id}`, and ship again; then `forge-stack rebuild` (`create` when "
            f"no stack stands) puts it on {under[-1].id}'s branch ({under[-1].branch})"
        )
    else:
        way = (
            "First put the PR back to draft and ship again (it then reads PR in draft); then, "
            f"if it is to stay on {base}, rebase it onto {base} without their commits, push, "
            "and ship again"
        )
    raise ChantierError(
        f"{c.id}: {pr} is on {base} and out of draft, but its head {short_head(head)} carries "
        + ", ".join(f"{o.id} ({o.pr})" for o in foreign)
        + f": merging it would merge them too. {way}. If "
        + ", ".join(o.id for o in foreign)
        + " is already merged on the forge, ship again once `status` shows it merged",
        EXIT_PRECONDITION,
    )


def _archive_seen(repo: Repo, c: CrEntry, wt: Path, head: str) -> tuple[bool | None, list[str]]:
    """Whether the head holds the CR's archive (None when none is asked), and what is off if not."""
    where = archive_path(repo, c)
    if not where:
        return None, []
    seen = bool(git("ls-tree", "-d", "--name-only", head, where.rstrip("/"), cwd=wt, check=False))
    missing = (
        f"archive missing from the PR at {where}: commit it there (`archive rule:` of "
        f"`handoff {c.id}`); a project that ignores `.agents/changes/`: `note` it, no "
        "`git add -f`"
    )
    return seen, [] if seen else [missing]


def ship(args: argparse.Namespace) -> list[str]:
    """Record the PR the Driver pushed at the worktree's head and say what is off (uncommitted
    change, head not pushed, no long gate). Refuse, recording nothing: an out-of-draft PR on the
    default branch carrying another CR's commits (draft it first); a head that lacks the recorded
    head of the CR below (`chain_check.py`), holds its own merge commit (`merge_check.py`) or a
    left or abandoned release's changes (`release_rail.py`). No flag skips any."""
    repo = Repo.find()
    batch, d, c = batch_cr(repo, args.cr, args.batch)
    no_pr.refuse_study(c)
    what = f"ship {c.id}"
    refuse_hold(c.id, what, args.lease, args.hold)
    leases.require(repo, d, c.id, args.lease, what, ended_ok=True)
    wt = cr_worktree(c)
    if "://" not in args.pr:
        raise ChantierError("ship <cr> <pr link>", EXIT_USAGE)
    head = git("rev-parse", "HEAD", cwd=wt)
    off = _off_worktree(repo, c, wt, head)
    refuse_merge_commit(repo, d, c, wt, head)
    short = short_head(head)  # display only: the CR and the event keep the full SHA
    seen, missing = _archive_seen(repo, c, wt, head)
    off += missing
    events = cr_events(repo, batch, c.id)
    carry, carry_lines = ({}, []) if args.conflict else ship_carry(repo, d, c, head, events)
    if not (
        gate_passed(events, head) or carry_at(events, head, "gate_from") or "gate_from" in carry
    ):
        off.append(f"no long gate passed at {short} (`chantier gate`)")
    off += stale_body_shas(repo, c, wt, head)
    said, drift = body_notes(repo, c)
    base, draft, shown = read_state(args.pr)  # the PR's base and draft on the forge, one read
    if base == repo.config["default_branch"] and draft is False:
        _refuse_foreign(d, _foreign_crs(repo, d, c, wt, head), c, (args.pr, base), head)
    refuse_off_chain(repo, d, c, wt, head)
    extra: dict[str, object] = {"conflict": True} if args.conflict else {}
    if cleared := cleared_marks(repo, d, c, wt, head):
        extra["cleared"] = cleared
    with RenderedBatch(repo, batch, actor="driver") as b:
        claimed = leases.claim(b, c.id, args.lease, what=what, required=True, ended_ok=True)
        b.touch(b.cr(c.id), pr=args.pr, pr_base=base, pr_draft=draft, head=head, archive_seen=seen)
        if cleared:
            b.cr(c.id).unset("carries")
        found = {"pr": args.pr, "base": base or "", "head": head, "draft": draft, "off": off}
        b.log("ship", c.id, **found, **extra, **base_sha_key(repo, d, c, wt, head))
        if carry:
            b.log("carry", c.id, **carry)
        log_drift(b, c.id, head, drift)
        record_own_phase(b, c.id, claimed, "ci", hold=args.hold)
    state = "draft not read" if draft is None else "draft" if draft else "out of draft"
    first = f"recorded {args.pr} ({shown or f'base {base}'}, head {short}, {state})"
    return [first, *carry_lines, *(f"off: {x}" for x in off), *said]


def stack(args: argparse.Namespace) -> list[str]:
    """The stack's order, as its driver set it; each PR's base follows from it."""
    repo = Repo.find()
    batch = resolve_batch(repo, args.batch)
    if args.out_of_draft or args.draft:
        return _record_drafts(repo, batch, args)
    if not args.crs:  # read only: no lock, no event, no epoch
        d = read_batch(repo, batch)
        if d.mode != "stack":
            raise ChantierError(f"batch {batch} is not a stack")
        return [*stack_lines(repo, batch, d), context_line(repo, d, d.stack_agent)]
    with RenderedBatch(repo, batch, actor="stack") as b:
        if b.record.mode != "stack":
            raise ChantierError(f"batch {batch} is not a stack")
        leases.claim(b, "stack", args.lease, what="stack <crs>", required=True, ended_ok=True)
        for cr in args.crs:
            if is_held(b.cr(cr)):
                raise ChantierError(
                    f"{cr} is held out of the stack (order {b.cr(cr).held}): "
                    f"`order unhold {cr}` first",
                    EXIT_PRECONDITION,
                )
            refuse_out_of_stack(b.record, b.cr(cr))
        crs = [b.cr(x) for x in args.crs]
        out = [(x.id, why) for x in crs if (why := _no_place_why(b.record, x))]
        named = [x.id for x in crs if x.id not in dict(out)]
        place = {cr: i for i, cr in enumerate(named, 1)}
        rest = [x.id for x in chain(b.record) if x.id not in place]
        for cr in named:
            _check_place(place, rest, b.cr(cr))
        refuse_wrong_side(b.record, named, rest)
        for i, cr in enumerate(named, 1):
            b.touch(b.cr(cr), order=i, stacked=True)
        for i, cr in enumerate(rest, len(named) + 1):  # not placed: above, in their order
            b.touch(b.cr(cr), order=i)
        b.log("stack-order", None, crs=named)
    order = [x.id for x in chain(b.record) if x.id in place]  # the chain's own, as recorded
    return [
        f"stack order: {' → '.join(order)}",
        *(f"not in the chain: {cr} ({why})" for cr, why in out),
        *rebase_messages(repo, b.record, named),
    ]


def _no_place_why(d: BatchRecord, c: CrEntry) -> str | None:
    """Why a CR `stack` names takes no place in the chain, else None."""
    if c.status in ENDED:
        return f"ended: {c.status}"
    if fix_apart(d.crs, c):
        return "a release's fix"
    if merged_release(c):
        return "its release PR is merged"
    if (no_pr.is_study(c) or no_pr.is_pruning(c)) and not c.pr:
        return f"{c.kind} with no PR"
    return None


def _record_drafts(repo: Repo, batch: str, args: argparse.Namespace) -> list[str]:
    """`stack --out-of-draft <cr>…` / `stack --draft <cr>…`: the PRs the stack driver turned
    ready or back to a draft on the forge, as the record holds them. A CR leaves draft only
    when it was handed back ready and every CR under it in the stack is out of draft, and its
    recorded head holds the recorded head of the CR below it (`_check_out_of_draft`)."""
    if args.out_of_draft and args.draft:
        raise ChantierError("stack takes --out-of-draft or --draft, not both", EXIT_USAGE)
    if not args.crs:
        raise ChantierError("stack --out-of-draft|--draft <cr>…", EXIT_USAGE)
    out = bool(args.out_of_draft)
    with RenderedBatch(repo, batch, actor="stack") as b:
        if b.record.mode != "stack":
            raise ChantierError(f"batch {batch} is not a stack")
        flag = "--out-of-draft" if out else "--draft"
        leases.claim(b, "stack", args.lease, what=f"stack {flag}", required=True, ended_ok=True)
        crs = [b.cr(x) for x in args.crs]
        if out:
            _check_out_of_draft(b.record, crs, repo)
        for c in crs:
            b.touch(c, pr_draft=not out)
            b.log("pr-draft", c.id, draft=not out)
    word = "ready to merge" if out else "PR in draft"
    return [f"{c.id} {word}" for c in crs]


def _check_out_of_draft(d: BatchRecord, crs: list[CrEntry], repo: Repo) -> None:
    """Refuse (nothing written) a CR not handed back ready, one with a draft under it (the CRs
    named before it count as out of draft), and, after those, the first CR (bottom up) whose
    recorded head does not hold its CR below's recorded head (`branch not based on`: put the
    PRs back to draft, restack, ship, stack --out-of-draft again)."""
    named = {c.id for c in crs}
    place = chain(d)
    ids = [x.id for x in place]
    for c in crs:
        if is_held(c):
            raise ChantierError(
                f"{c.id} is held out of the stack (order {c.held}): unhold it first "
                f"(`order unhold {c.id}`)",
                EXIT_PRECONDITION,
            )
        refuse_out_of_stack(d, c)
        if c.status != "ready" or not c.pr:
            raise ChantierError(
                f"{c.id}: only a CR handed back ready leaves draft", EXIT_PRECONDITION
            )
        refuse_held_draft(d, c)
        under = place[: ids.index(c.id)] if c.id in ids else []
        drafts = [x.id for x in under if x.pr_draft is not False and x.id not in named]
        if drafts:
            raise ChantierError(f"{c.id}: under it is a draft: {drafts[-1]}", EXIT_PRECONDITION)
    check_chain(repo, d, crs)


def _check_place(place: dict[str, int], rest: list[str], c: CrEntry) -> None:
    """Refuse a CR placed below a dependency, or a dependency left out of the order. A release's
    waits are its sides, which `refuse_wrong_side` holds."""
    if c.kind == "release":
        return
    cr, after = c.id, c.after
    below = [a for a in after if place.get(a, 0) > place[cr]]
    if below:
        raise ChantierError(
            f"{cr} depends on {', '.join(below)}: it cannot sit below "
            f"{'it' if len(below) == 1 else 'them'}"
        )
    left = [a for a in after if a in rest]
    if left:
        raise ChantierError(
            f"{cr} depends on {', '.join(left)}, which "
            f"{'is' if len(left) == 1 else 'are'} not named: it cannot sit below "
            f"{'it' if len(left) == 1 else 'them'}"
        )
