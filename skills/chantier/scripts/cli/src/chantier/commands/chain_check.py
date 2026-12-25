"""The chain check of an ordered batch: a CR the record places on another CR's branch must hold
that CR's recorded head (`stack_chain.chain_below`). Read-only: nothing is fetched or recorded."""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from chantier.commands import place
from chantier.commands.crs import short_head
from chantier.commands.facts import _place_base
from chantier.commands.forge_base import is_stacked
from chantier.commands.stack_rows import branch_ref
from chantier.core import handover as handed
from chantier.core import places
from chantier.core.batch import read_batch
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git, is_ancestor, run
from chantier.core.ids import normalize_cr
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.forge import journal
from chantier.stack_chain import chain_below
from chantier.stacks import _live_start, chain


def landed_of(repo: Repo, d: BatchRecord) -> frozenset[str]:
    """The CRs of the batch the forge reader saw merged, as `take` reads them."""
    return journal.seen_merged(journal.read(repo.store, repo.changes)[0], d)


def _below_head(
    d: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str]
) -> tuple[CrEntry, str] | None:
    """The CR below `c` in an ordered batch and its recorded head, None when `c` is not checked
    or the CR below was never shipped (no head to hold)."""
    below = chain_below(d, c, repo, landed)
    return (below, below.head) if below is not None and below.head else None


class OffChain(NamedTuple):
    """A head that does not hold the recorded head of the CR below it: `lacks` it, the branch
    below `moved` past it (its remote `tip`), or git cannot read it (`unreadable`); `head` is the
    head read."""

    case: str
    below: CrEntry
    rec: str
    head: str
    tip: str = ""


def off_chain_case(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> OffChain | None:
    """The one rule of `ship`'s chain check, read for `c` at `head` in its worktree: None when
    `c` is not checked or its head holds the recorded head of the CR below. Reads only; the
    remote ref is read as the clone has it."""
    found = _below_head(d, c, repo, landed_of(repo, d))
    if found is None:
        return None
    below, rec = found
    held = is_ancestor(rec, head, cwd=wt)
    if held:
        return None
    if held is None:
        return OffChain("unreadable", below, rec, head)
    tip = f"{repo.config['remote']}/{below.branch}"
    if is_ancestor(tip, head, cwd=wt) and is_ancestor(tip, rec, cwd=wt) is False:
        return OffChain(
            "moved",
            below,
            rec,
            head,
            git("rev-parse", "--verify", "--quiet", tip, cwd=wt, check=False),
        )
    return OffChain("lacks", below, rec, head)


def refuse_off_chain(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> None:
    """`ship`: refuse, recording nothing, a CR placed on another CR's branch (the release on the
    top CR) whose head does not hold that CR's recorded head (`off_chain_case`). The first
    message says rebase; the second, when the head already holds the remote tip of the branch
    below and that tip is past the recorded head, says that CR ships first."""
    if d.mode not in {"stack", "series"}:
        return
    off = off_chain_case(repo, d, c, wt, head)
    if off is None:
        return
    below, rec7 = off.below, short_head(off.rec)
    if off.case == "unreadable":
        raise ChantierError(
            f"{c.id}: git cannot read {below.id}'s head {rec7}: fetch, then ship again; "
            "nothing recorded",
            EXIT_PRECONDITION,
        )
    if off.case == "moved":
        raise ChantierError(
            f"{c.id}: {below.id}'s branch moved since its last ship ({rec7} -> "
            f"{short_head(off.tip)}): it ships first, then ship again; nothing recorded",
            EXIT_PRECONDITION,
        )
    raise ChantierError(
        f"{c.id}: branch not based on {below.id}'s head {rec7}: rebase onto {below.branch}, "
        "push, ship again; nothing recorded",
        EXIT_PRECONDITION,
    )


def off_chain(repo: Repo, d: BatchRecord, c: CrEntry) -> OffChain | None:
    """`ship`'s chain check read early, for a `working` CR of a stack batch at its worktree's
    `HEAD`; None when the head is on the chain. `unreadable` only when the recorded head is absent
    from the clone; any other failing read (no worktree, `HEAD` unreadable, git failing, the
    journal unreadable) gives None and never fails the caller. Fetches, records and renews
    nothing; no forge."""
    if d.mode != "stack" or c.status != "working":
        return None
    try:
        if (at := place.at_head(repo, c)) is None:
            return None
        wt, head = at
        off = off_chain_case(repo, d, c, wt, head)
        if off is not None and off.case == "unreadable":
            present = run("cat-file", "-e", f"{off.rec}^{{commit}}", cwd=wt)[0] == 0
            return None if present else off
    except (ChantierError, OSError, ValueError):
        return None
    return off


def off_chain_words(off: OffChain) -> str:
    """The `off chain:` line of `off`, `ship`'s refusal in a line (`help retake-stack`)."""
    below, rec7 = off.below, short_head(off.rec)
    if off.case == "unreadable":
        said = f"git cannot read {below.id}'s head {rec7}: fetch"
    elif off.case == "moved":
        said = (
            f"{below.id}'s branch moved since its last ship ({rec7} -> {short_head(off.tip)}): "
            "it ships first; ship refuses until then"
        )
    else:
        said = (
            f"head {short_head(off.head)} lacks {below.id}'s head {rec7}: rebase onto "
            f"{below.branch} at your rebase step, before the long gate and the push "
            "(ship refuses it)"
        )
    return f"off chain: {said} (help retake-stack)"


def _has_below(repo: Repo, d: BatchRecord, c: CrEntry) -> bool:
    try:
        return _below_head(d, c, repo, landed_of(repo, d)) is not None
    except (ChantierError, OSError, ValueError):
        return False


def off_chain_lines(repo: Repo, d: BatchRecord, c: CrEntry) -> list[str]:
    """The `off chain:` line of a CR whose worktree's head is not on the chain, else none: what
    `gate`, `push`, `round`, `note` and `phase` print. Never fails."""
    if d.mode == "stack" and c.status == "working" and places.unknown(c):
        return [f"off chain: {places.not_seen(c)}"] if _has_below(repo, d, c) else []
    off = off_chain(repo, d, c)
    return [] if off is None else [off_chain_words(off)]


def off_chain_now(repo: Repo, batch: str, cr: str) -> list[str]:
    """`off_chain_lines` on the record as it stands now (the stack may have moved); none when
    the record cannot be read."""
    try:
        d = read_batch(repo, batch)
    except (ChantierError, OSError, ValueError):
        return []
    c = next((x for x in d.crs if x.id == cr), None)
    return [] if c is None else off_chain_lines(repo, d, c)


def rebase_messages(repo: Repo, d: BatchRecord, crs: list[str]) -> list[str]:
    """After `stack <crs>`: the ready-made note for each named `working` CR whose worktree's head
    lacks the recorded head of the CR now below it (`off_chain`, on the record just written),
    for the steering session to send to its Driver. Sends and records nothing."""
    out, waiting = [], handed.waiting(d)
    for cr in crs:
        c = next((x for x in d.crs if x.id == normalize_cr(cr) and x.id not in waiting), None)
        off = off_chain(repo, d, c) if c is not None else None
        if c is not None and off is not None and off.case == "lacks":
            out.append(
                f"send to the steering session: [foreman→driver {c.id}] note rebase: stacked on "
                f"{off.below.id}"
            )
    return out


NOT_PLACED = "not placed yet: the base may change"


def chain_base_lines(repo: Repo, d: BatchRecord, c: CrEntry) -> list[str]:
    """`phase <cr> rebase` for a CR of a stack batch's chain: `chain base: <ref>`, the ref of its
    place read from the record now (`_place_base`, no forge read), for a CR `stack` placed or whose
    start branch is live (the merges the forge reader saw read as ended); any other CR of the chain,
    `NOT_PLACED`. None for a CR out of the chain, or when a read fails."""
    try:
        if not is_stacked(d, c):
            return []
        landed = landed_of(repo, d)
        if not c.stacked and not _live_start(d, c, landed):
            return [NOT_PLACED]
        return [f"chain base: {branch_ref(repo, _place_base(d, c, repo, landed))}"]
    except (ChantierError, OSError, ValueError):
        return []


def check_chain(repo: Repo, d: BatchRecord, crs: list[CrEntry]) -> None:
    """`stack --out-of-draft`: bottom up over the named CRs, refuse the first whose recorded head
    does not hold its CR below's recorded head; its fix starts with putting back to draft the
    PRs of it and of every named CR above it."""
    landed = landed_of(repo, d)
    ids = [x.id for x in chain(d)]
    ordered = sorted(crs, key=lambda x: ids.index(x.id) if x.id in ids else len(ids))
    cwd = repo.clone if repo.external else repo.root
    for i, c in enumerate(ordered):
        found = _below_head(d, c, repo, landed)
        if found is None or not c.head:
            continue
        below, rec = found
        held = is_ancestor(rec, c.head, cwd=cwd)
        if held:
            continue
        rec7 = short_head(rec)
        if held is None:
            raise ChantierError(
                f"{c.id}: git cannot read {below.id}'s head {rec7}: fetch, then stack "
                "--out-of-draft again; nothing recorded",
                EXIT_PRECONDITION,
            )
        back = ", ".join(x.id for x in ordered[i:])
        raise ChantierError(
            f"{c.id}: branch not based on {below.id}'s head {rec7}: put {back}' PRs back to "
            f"draft, rebase onto {below.branch}, push, ship, then stack --out-of-draft again; "
            "nothing recorded",
            EXIT_PRECONDITION,
        )
