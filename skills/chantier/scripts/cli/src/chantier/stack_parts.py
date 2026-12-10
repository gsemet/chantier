"""The local long gate of a stack with releases: the releases cut the chain's change CRs into
parts, each part's top runs the gate for it, and a `stack` waiver leaves that one run on each
part's top. Computed from the chain, never stored: a release that ended, or whose PR was merged,
leaves the chain, and the parts it separated are one again."""

from __future__ import annotations

from chantier.core.ended import ENDED
from chantier.core.records import BatchRecord, CrEntry, GateWaiver
from chantier.core.releases import allows_merge, fix_apart, marked, waited_open
from chantier.stacks import chain, in_order


def parts(d: BatchRecord) -> list[list[CrEntry]]:
    """The change CRs of the chain, bottom first, cut at each release; no empty part."""
    out: list[list[CrEntry]] = [[]]
    for c in chain(d):
        if c.kind == "release":
            out.append([])
        else:
            out[-1].append(c)
    return [p for p in out if p]


def part_tops(d: BatchRecord) -> list[CrEntry]:
    """The top of each part, bottom first; the last one is the stack's top."""
    return [p[-1] for p in parts(d)]


def stack_top(d: BatchRecord) -> CrEntry | None:
    """The stack's top: the highest change CR of the chain."""
    tops = part_tops(d)
    return tops[-1] if tops else None


def part_top(d: BatchRecord, c: CrEntry) -> CrEntry | None:
    """The top of `c`'s part; for a CR in no part (a release, an ended CR), the stack's top."""
    mine = next((p for p in parts(d) if any(x.id == c.id for x in p)), None)
    return mine[-1] if mine is not None else stack_top(d)


def waived_gate(d: BatchRecord, c: CrEntry) -> GateWaiver | None:
    """The waiver that covers this CR's long gate, or None. A `cr` waiver covers its CR; a
    `stack` waiver covers every CR of the chain but its part's top, whose gate validates."""
    w = c.gate_waiver
    if w is None:
        return None
    if w.scope != "stack":
        return w
    top = part_top(d, c)
    return w if top is not None and top.id != c.id else None


def owes_run(d: BatchRecord, c: CrEntry) -> bool:
    """Whether `c` itself runs the long gate over code its carried pass came across: a CR with no
    CR above it, so in a stack a part's top or a fix standing apart, else every CR. Never a release
    CR (its driver runs no local gate), a CR with a waiver, one that left, nor a merged CR of a
    stack (its place under the top is gone)."""
    gone = ENDED - {"merged"} if d.mode != "stack" else ENDED
    if c.kind == "release" or c.status in gone or waived_gate(d, c) is not None:
        return False
    if d.mode != "stack" or fix_apart(d.crs, c):
        return True
    return any(x.id == c.id for x in part_tops(d))


def validating_cr(d: BatchRecord, c: CrEntry) -> CrEntry | None:
    """The CR whose gate validates this CR's `stack` waiver, None for any other CR."""
    w = waived_gate(d, c)
    return part_top(d, c) if w is not None and w.scope == "stack" else None


def merge_from(d: BatchRecord, r: CrEntry) -> CrEntry | None:
    """The CR whose PR the user merges from under release `r`: the highest of the run, from the
    bottom of the order, that is ready with a PR out of draft and carries no release's changes."""
    found = None
    for x in in_order(d):
        if x.id == r.id or x.status != "ready" or not x.pr or x.pr_draft is True or marked(x):
            break
        found = x
    return found


def grant_told(d: BatchRecord, r: CrEntry) -> str | None:
    """What the user is told whenever the grant lets the steering session merge `r`'s release PR:
    they merge what is under it, and that PR is not theirs. None when no grant allows it."""
    if r.status in ENDED or not allows_merge(d, r):
        return None
    own = f"{r.id}'s release PR is not yours: the grant lets the steering session merge it"
    waited = [x.id for x in waited_open(d.crs, r) if x.kind != "release"]
    if not waited:
        return own
    if d.mode not in ("stack", "series"):
        return f"merge the PRs of {', '.join(waited)} yourself; {own}"
    if start := merge_from(d, r):
        return f"merge the PRs under it yourself, from {start.pr} ({start.id}); {own}"
    return f"merge the PRs under it yourself once one is ready to merge; {own}"


def validated_ids(d: BatchRecord, c: CrEntry) -> list[str]:
    """The CRs a stack waiver leaves to this CR's gate: its part's, when it is its part's top and
    carries one."""
    if c.gate_waiver is None or c.gate_waiver.scope != "stack":
        return []
    if not any(x.id == c.id for x in part_tops(d)):
        return []
    return [x.id for x in chain(d) if (top := validating_cr(d, x)) is not None and top.id == c.id]
