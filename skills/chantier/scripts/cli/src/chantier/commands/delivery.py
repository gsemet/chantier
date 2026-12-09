"""The delivery of a CR: `verdict`, `ship` and `stack`."""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

from chantier.commands.carry import _ancestor, base_keys, head_base, ship_carry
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
from chantier.core.releases import merged_release
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch
from chantier.plugin_files import archive_path
from chantier.rails import is_held
from chantier.stack_apart import refuse_out_of_stack
from chantier.stacks import chain

VERDICTS = ("VERIFIED", "NOT VERIFIED")
HISTORY_CHARS = 120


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
        note = work(repo, c) / "verify.md"
        reason = _verify_note_gap(note, head)
        if reason:
            raise ChantierError(
                f'{c.id}: verdict VERIFIED needs {note.as_posix()} with a line "Head: <full SHA>" '
                f"for the head {short_head(head)} it records: {reason}",
                EXIT_PRECONDITION,
            )
    judged_on = base_keys(head_base(repo, d, c, wt, head))
    with RenderedBatch(repo, batch, actor="driver") as b:
        unit = leases.unit_for(b.record, c.id, args.lease)
        leases.claim(b, unit, args.lease, what=f"verdict {c.id}", required=False)
        b.log("verdict", c.id, result=result, head=head, **judged_on)
    return [f"verdict {c.id} {result} at {short_head(head)}"]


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


def _stale_body_shas(repo: Repo, c: CrEntry, wt: Path, head: str) -> list[str]:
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
    foreign: list[CrEntry], c: CrEntry, pr: str, base: str | None, head: str
) -> None:
    """Refuse a PR on the default branch, out of draft, whose head carries other CRs' commits."""
    if foreign:
        raise ChantierError(
            f"{c.id}: {pr} is on {base} and out of draft, but its head {short_head(head)} "
            "carries "
            + ", ".join(f"{o.id} ({o.pr})" for o in foreign)
            + ": merging it would merge them too. First put the PR back to draft and ship "
            "again (it then reads PR in draft); then, if it is to stay on "
            f"{base}, rebase it onto {base} without their commits, push, and ship again. "
            "If " + ", ".join(o.id for o in foreign) + " is already merged on the forge, "
            "ship again once `status` shows it merged",
            EXIT_PRECONDITION,
        )


def _archive_seen(repo: Repo, c: CrEntry, wt: Path, head: str) -> tuple[bool | None, list[str]]:
    """Whether the PR's head holds the CR's archive (None when the project asks for none), and
    what is off when it does not."""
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
    off += _stale_body_shas(repo, c, wt, head)
    base, draft, shown = read_state(args.pr)  # the PR's base and draft on the forge, one read
    if base == repo.config["default_branch"] and draft is False:
        _refuse_foreign(_foreign_crs(repo, d, c, wt, head), c, args.pr, base, head)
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
        b.log("ship", c.id, **found, **extra)
        if carry:
            b.log("carry", c.id, **carry)
        record_own_phase(b, c.id, claimed, "ci", hold=args.hold)
    state = "draft not read" if draft is None else "draft" if draft else "out of draft"
    first = f"recorded {args.pr} ({shown or f'base {base}'}, head {short}, {state})"
    return [first, *carry_lines, *(f"off: {x}" for x in off)]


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
        place = {cr: i for i, cr in enumerate(args.crs, 1)}
        rest = [x.id for x in chain(b.record) if x.id not in place]
        for cr in args.crs:
            _check_place(place, rest, b.cr(cr))
        refuse_wrong_side(b.record, args.crs, rest)
        for i, cr in enumerate(args.crs, 1):
            b.touch(b.cr(cr), order=i, stacked=True)
        for i, cr in enumerate(rest, len(args.crs) + 1):  # not placed: above, in their order
            b.touch(b.cr(cr), order=i)
        b.log("stack-order", None, crs=args.crs)
    return [f"stack order: {' → '.join(args.crs)}", *rebase_messages(repo, b.record, args.crs)]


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
