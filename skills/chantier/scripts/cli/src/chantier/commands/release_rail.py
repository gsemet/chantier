"""What `ship` and `stack` refuse because of a release. A CR marked as carrying the changes of a
release that left or was abandoned (`core/release_records.Carry`) is shipped only once its head
holds none of them (read-only git). The stack's order keeps each CR on its side of each release,
and a PR held from its merge stays a draft."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from chantier.commands.chain_check import landed_of
from chantier.commands.crs import short_head
from chantier.core.ended import ABANDONED
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git, run
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.release_records import Carry
from chantier.core.releases import find, marked
from chantier.core.repo import Repo
from chantier.stack_words import held_reason, held_words
from chantier.stacks import chain, under_without


def cleared_marks(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> list[str]:
    """The releases whose mark the head clears: all the CR's marks, once it holds none of their
    unmerged commits and no copy of one. Refuse (nothing recorded) the first it still holds. The
    recorded head of a CR under it excuses a release's commit only when that CR does not carry
    the release's mark too: marked CRs are cleared bottom up."""
    if not marked(c):
        return []
    below = under_without(d, c, marked(c), landed_of(repo, d))
    on = next((x for x in below if x.pr), None)
    ref = f"{repo.config['remote']}/{repo.config['default_branch']}"
    default = git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False) or None
    base = on.branch if on is not None else str(repo.config["default_branch"])
    for mark in c.carries:
        under = next((x.head for x in below if x.head and mark.release not in marked(x)), None)
        held = _holds(wt, head, _release_refs(repo, d, wt, mark), (default, under))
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


def _release_refs(repo: Repo, d: BatchRecord, wt: Path, mark: Carry) -> list[str]:
    """The release's recorded heads, and the tip of its remote branch while there is one."""
    release = find(d.crs, mark.release)
    if release is None:
        return list(mark.heads)
    ref = f"{repo.config['remote']}/{release.branch}"
    tip = git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False)
    return list(dict.fromkeys([*mark.heads, *([tip] if tip else [])]))


def _holds(
    wt: Path, head: str, refs: list[str], bases: tuple[str | None, str | None]
) -> str | None:
    """The first commit of the head that is one of the release's, or a copy of its patch; "" when
    the head holds none, None when git cannot read them. The release's commits are those of its
    `refs` that are neither on the default branch nor in the recorded head of a CR under it that
    does not carry the release's mark (`bases`, in that order)."""
    outside = [x for x in bases if x]
    own = _lines(wt, "rev-list", head, "--not", *outside)
    limit = next((x for x in reversed(bases) if x), None)  # the CR under, else the default branch
    for ref in refs:
        theirs = _lines(wt, "rev-list", ref, "--not", *outside)
        copies = _lines(wt, "cherry", ref, head, *([limit] if limit else []))
        if own is None or theirs is None or copies is None:
            return None
        same = {x[2:] for x in copies if x.startswith("- ")}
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
