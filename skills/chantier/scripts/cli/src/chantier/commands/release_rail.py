"""What `ship` and `stack` refuse because of a release, or of a CR that left. A CR marked as
carrying the changes of a CR that left the batch or a release that was abandoned
(`core/release_records.Carry`) is shipped only once its head holds none of them (read-only git).
The stack's order keeps each CR on its side of each release, and a PR held from its merge stays
a draft."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from chantier.commands.carries import ORDERED
from chantier.commands.chain_check import landed_of
from chantier.commands.crs import short_head
from chantier.core.ended import ABANDONED, ENDED
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git, run
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.release_records import Carry
from chantier.core.releases import find, is_leaving, marked
from chantier.core.repo import Repo
from chantier.stack_words import held_reason, held_words
from chantier.stacks import chain, under_without


def cleared_marks(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> list[str]:
    """The CRs that left whose mark the head clears: all the CR's marks, once it holds none of
    their unmerged commits and no copy of one, each mark checked on its own. Refuse (nothing
    recorded) the first it still holds. The recorded head of a CR under it excuses a leaving CR's
    commit only when that CR does not carry the same mark too: marked CRs are cleared bottom up.
    A commit of another mark's CR, under this one's, is that mark's, not this one's."""
    if not marked(c):
        return []
    landed = landed_of(repo, d)
    ref = f"{repo.config['remote']}/{repo.config['default_branch']}"
    default = git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False) or None
    for mark in c.carries:
        below = _below(d, c, mark.release, landed)
        on = next((x for x in below if x.pr), None)
        base = on.branch if on is not None else str(repo.config["default_branch"])
        under = next((x.head for x in below if x.head and mark.release not in marked(x)), None)
        refs = _gone_refs(repo, d, wt, mark)
        others = _marks_under(wt, c, mark, refs)
        held = _holds(wt, head, refs, (default, under), others)
        if held is None:
            raise ChantierError(
                f"{c.id}: git cannot read {mark.release}'s commits against the head "
                f"{short_head(head)}: fetch, then ship again; nothing recorded",
                EXIT_PRECONDITION,
            )
        if held:
            gone = find(d.crs, mark.release)
            why = "was abandoned" if gone and gone.status == ABANDONED else "left the batch"
            way = (
                f"{on.id} under it carries them too and ships without them first; then rebase "
                f"this CR onto {base}, its own commits only"
                if on is not None and mark.release in marked(on)
                else f"rebase it onto {base} without them (`git rebase --onto {base} <the last "
                f"commit of {mark.release}>`)"
            )
            raise ChantierError(
                f"{c.id}: its head {short_head(head)} still holds changes of {mark.release}, which "
                f"{why} unmerged ({short_head(held)}): {way}, push, ship again; nothing recorded",
                EXIT_PRECONDITION,
            )
    return [x.release for x in c.carries]


def _below(d: BatchRecord, c: CrEntry, gone_id: str, landed: frozenset[str]) -> list[CrEntry]:
    """The CRs under the marked CR `c` for the mark of `gone_id`, nearest first. In a stack or a
    series, the order's, without the CRs whose mark `c` carries. A parallel batch has no order:
    `c`'s other open `after` CRs, then the leaving CR's own open `after` CRs that do not carry its
    mark."""
    if d.mode in ORDERED:
        return under_without(d, c, marked(c), landed)
    gone = find(d.crs, gone_id)
    ids = [x for x in c.after if x != gone_id]
    ids += [x for x in (gone.after if gone else []) if x not in ids and x != c.id]
    found = [find(d.crs, x) for x in ids]
    return [
        x
        for x in found
        if x is not None
        and x.status not in ENDED
        and x.id not in landed
        and not is_leaving(x)
        and (x.id in c.after or gone_id not in marked(x))
    ]


def _marks_under(wt: Path, c: CrEntry, mark: Carry, refs: list[str]) -> list[str]:
    """The recorded heads of `c`'s other marks that the leaving CR of `mark` stands on: their
    commits are theirs, each refused under its own mark."""
    heads = [h for x in c.carries if x.release != mark.release for h in x.heads]
    return [
        h
        for h in heads
        if any(run("merge-base", "--is-ancestor", h, r, cwd=wt)[0] == 0 for r in refs)
    ]


def _gone_refs(repo: Repo, d: BatchRecord, wt: Path, mark: Carry) -> list[str]:
    """The leaving CR's recorded heads, and the tip of its remote branch while there is one."""
    gone = find(d.crs, mark.release)
    if gone is None:
        return list(mark.heads)
    ref = f"{repo.config['remote']}/{gone.branch}"
    tip = git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False)
    return list(dict.fromkeys([*mark.heads, *([tip] if tip else [])]))


def _holds(
    wt: Path,
    head: str,
    refs: list[str],
    bases: tuple[str | None, str | None],
    others: list[str],
) -> str | None:
    """The first commit of the head that is one of the leaving CR's, or a copy of its patch; ""
    when the head holds none, None when git cannot read them. Its commits are those of its `refs`
    that are neither on the default branch nor in the recorded head of a CR under it that does not
    carry the same mark (`bases`, in that order), nor another mark's CR under it (`others`): their
    commits, and their copies, are that mark's."""
    outside = [x for x in bases if x]
    own = _lines(wt, "rev-list", head, "--not", *outside, *others)
    limit = next((x for x in reversed(bases) if x), None)  # the CR under, else the default branch
    theirs_others: set[str] = set()
    for other in others:
        copied = _lines(wt, "cherry", other, head, *([limit] if limit else []))
        if copied is None:
            return None
        theirs_others |= {x[2:] for x in copied if x.startswith("- ")}
    for ref in refs:
        theirs = _lines(wt, "rev-list", ref, "--not", *outside, *others)
        copies = _lines(wt, "cherry", ref, head, *([limit] if limit else []))
        if own is None or theirs is None or copies is None:
            return None
        same = {x[2:] for x in copies if x.startswith("- ")} - theirs_others
        held = next((x for x in own if x in same or x in set(theirs)), None)
        if held:
            return held
    return ""


def _lines(wt: Path, *args: str) -> list[str] | None:
    """The lines a git read prints; None when git refuses it."""
    code, out, _ = run(*args, cwd=wt)
    return out.splitlines() if code == 0 else None


def refuse_wrong_side(d: BatchRecord, named: list[str], rest: list[str]) -> None:
    """`stack <cr>…`: refuse an order that puts under a release a CR it does not wait for, or over
    it a CR it waits for. A release named takes the place the order gives it, the CRs not named
    above all named ones; one not named takes the place its waits give it, so only the named CRs'
    order among themselves is held to it."""
    for r in [x for x in chain(d) if x.kind == "release"]:
        waits = set(r.after)
        if r.id in named:
            order = [*named, *rest]
            at = order.index(r.id)
            _refuse_under(r.id, (x for x in order[:at] if x not in waits))
            _refuse_over(r.id, (x for x in order[at + 1 :] if x in waits))
            continue
        for i, x in enumerate(named):
            if x not in waits:
                _refuse_over(r.id, (y for y in named[i + 1 :] if y in waits))


def _refuse_under(release: str, found: Iterable[str]) -> None:
    for cr_id in found:
        raise ChantierError(
            f"{cr_id} cannot sit under {release}: {release} does not wait for it", EXIT_PRECONDITION
        )


def _refuse_over(release: str, found: Iterable[str]) -> None:
    for cr_id in found:
        raise ChantierError(
            f"{cr_id} cannot sit above {release}, nor above a CR {release} does not wait for: "
            f"{release} waits for it",
            EXIT_PRECONDITION,
        )


def refuse_held_draft(d: BatchRecord, c: CrEntry) -> None:
    """`stack --out-of-draft`: a CR held from its merge stays a draft."""
    if reason := held_reason(d, c):
        raise ChantierError(f"{c.id}: it stays a draft: it {held_words(reason)}", EXIT_PRECONDITION)
