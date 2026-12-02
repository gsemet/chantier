"""A batch's releases, read from the record: which entries they are, whether one is open or runs,
each one's own grant and amount, what it did that cannot be undone, and the place each gives the
CRs of a stack or a series. Nothing here writes a file; `own_grant` and `drop_grant` change the
record their caller holds."""

from __future__ import annotations

from collections.abc import Iterable

from chantier.core.ended import ABANDONED, ENDED
from chantier.core.records import LIVE, BatchRecord, CrEntry, EventRecord
from chantier.core.release_records import ReleaseGrant


def releases(crs: Iterable[CrEntry]) -> list[CrEntry]:
    """The batch's release CRs, in the order they were added."""
    return sorted((c for c in crs if c.kind == "release"), key=lambda c: c.order)


def find(crs: Iterable[CrEntry], cr_id: str | None) -> CrEntry | None:
    return next((c for c in crs if c.id == cr_id), None)


def is_leaving(c: CrEntry) -> bool:
    """It left the batch, or is leaving it: its drop is recorded while its Driver still works."""
    return c.status == "cancelled" or c.left_to is not None


def is_open_release(c: CrEntry) -> bool:
    """A release that has not ended and is not leaving."""
    return c.kind == "release" and c.status not in ENDED and not is_leaving(c)


def open_releases(crs: Iterable[CrEntry]) -> list[CrEntry]:
    return [r for r in releases(crs) if is_open_release(r)]


def has_started(c: CrEntry) -> bool:
    """It ran an attempt, or it is not queued any more."""
    return c.attempts > 0 or c.status != "queued"


def unstarted(crs: Iterable[CrEntry]) -> list[CrEntry]:
    """The open releases that have not started: a CR that arrives joins their waits."""
    return [r for r in open_releases(crs) if not has_started(r)]


def running(crs: Iterable[CrEntry]) -> list[CrEntry]:
    """The releases started and not ended, their PR merged or not."""
    return [r for r in releases(crs) if r.status not in ENDED and has_started(r)]


def fix_apart(crs: Iterable[CrEntry], c: CrEntry) -> bool:
    """A fix of a release that stays in the batch: it stands apart from the stack, the series and
    the releases' waits. A fix whose release left the batch or was abandoned is an ordinary CR."""
    if c.kind != "fix":
        return False
    r = find(crs, c.fix_for)
    return r is None or not (is_leaving(r) or r.status == ABANDONED)


def is_change(crs: Iterable[CrEntry], c: CrEntry) -> bool:
    """A CR that counts as a change: no release, and no fix of a release that stays."""
    return c.kind != "release" and not fix_apart(crs, c)


def merged_release(c: CrEntry) -> bool:
    """A release whose release PR was merged: for the starts, the chain and the bases it counts as
    merged, whatever its next attempts open."""
    return c.kind == "release" and bool(c.merged_pr)


def marked(c: CrEntry) -> list[str]:
    """The CRs that left whose changes an open CR still carries (`core/release_records.Carry`)."""
    return [] if c.status in ENDED else [x.release for x in c.carries]


def holding(crs: Iterable[CrEntry], c: CrEntry) -> list[CrEntry]:
    """The releases running now that do not wait for `c`, its own release aside: merging it now
    could ship it with them."""
    return [r for r in running(crs) if r.id != c.id and c.id not in r.after and c.fix_for != r.id]


def waited_open(crs: Iterable[CrEntry], r: CrEntry) -> list[CrEntry]:
    """The CRs release `r` waits for that have not ended, in the order of its waits. A release
    among them has not finished."""
    found = {x.id: x for x in crs}
    return [found[i] for i in r.after if i in found and found[i].status not in ENDED]


def ranked(crs: Iterable[CrEntry]) -> list[CrEntry]:
    """The CRs in the order of a stack or a series, bottom first. Each release stands above every
    CR it waits for and below every other, an earlier release below a later one: a CR sits under
    the first release, in the order they were added, whose waits hold it, else above the last one,
    and the record's `order` ranks the CRs between two releases. Every release entry counts, ended
    ones too, so the order stands when a release ends. An ended CR no release waits for sits at
    the bottom. With no release it is the record's `order`."""
    found = list(crs)
    marks = releases(found)
    own = {r.id: i for i, r in enumerate(marks)}

    def place(c: CrEntry) -> tuple[int, int, int]:
        if c.id in own:
            return own[c.id], 1, c.order
        holding = next((i for i, r in enumerate(marks) if c.id in r.after), None)
        if holding is None:
            holding = -1 if marks and c.status in ENDED else len(marks)
        return holding, 0, c.order

    return sorted(found, key=place)


def grant_of(d: BatchRecord, c: CrEntry) -> ReleaseGrant | None:
    """The release CR's grant: its own, else the single one an older record keeps in `release`
    for the CR it names."""
    if c.grant is not None:
        return c.grant
    old = d.release
    return old if old is not None and c.kind == "release" and old.cr in (None, c.id) else None


def own_grant(d: BatchRecord, c: CrEntry) -> ReleaseGrant:
    """The release CR's grant, to be changed: on its entry, where an older record's moves with its
    counts at its first change."""
    found = grant_of(d, c) or ReleaseGrant(autonomous=0, fixes=False, published=0)
    if found is d.release:
        found.unset("cr")
        d.unset("release")
    c.grant = found
    return found


def drop_grant(d: BatchRecord, c: CrEntry) -> None:
    """The release's grant lapses, with its published count and its amount."""
    if d.release is not None and grant_of(d, c) is d.release:
        d.unset("release")
    c.unset("grant")


def has_grant(g: ReleaseGrant | None) -> bool:
    """It allows something without asking: a release, or the fixes."""
    return g is not None and (g.autonomous > g.published or g.fixes)


def allows_merge(d: BatchRecord, c: CrEntry) -> bool:
    """The release's grant lets the steering session merge its release PR."""
    g = grant_of(d, c)
    return g is not None and g.autonomous > g.published


def has_amount(d: BatchRecord) -> bool:
    """A release of the batch has its own budget amount."""
    grants = [grant_of(d, r) for r in releases(d.crs)]
    return any(g is not None and g.budget_usd for g in grants)


def release_of(crs: Iterable[CrEntry], c: CrEntry) -> CrEntry | None:
    """The release `c` belongs to: itself, or the one a fix of a release is for."""
    if c.kind == "release":
        return c
    found = list(crs)
    return find(found, c.fix_for) if fix_apart(found, c) else None


def spent_on(crs: Iterable[CrEntry], r: CrEntry) -> float:
    """The recorded cost of a release and of its fixes."""
    return sum(c.cost_usd or 0.0 for c in crs if r.id in (c.id, c.fix_for))


def over_amount(d: BatchRecord, c: CrEntry) -> tuple[CrEntry, float, float] | None:
    """The release of `c` whose own amount is spent, with what was spent and the amount."""
    r = release_of(d.crs, c)
    g = grant_of(d, r) if r is not None else None
    if r is None or g is None or not g.budget_usd:
        return None
    spent = spent_on(d.crs, r)
    return (r, spent, g.budget_usd) if spent >= g.budget_usd else None


def done_actions(d: BatchRecord, c: CrEntry, events: Iterable[EventRecord]) -> list[str]:
    """What a release did that cannot be undone: each `go` with the action it named, the merged
    release PR, each publication. Read from the log, the entry and, for what an older record does
    not hold, `merged_pr` and the grant's published count. Nothing for any other CR: a fix's `go`
    and merge do not count for its release."""
    if c.kind != "release":
        return []
    mine = [e for e in events if e.cr == c.id]
    found = [f"go: {e.action}" for e in mine if e.kind == "release-go" and e.result == "go"]
    if c.merged_pr:
        found.append(f"merged: {c.merged_pr}")
    published = [f"published: {e.note}" for e in mine if e.kind == "release-published"]
    g = grant_of(d, c)
    if g is not None and g.published > len(published):
        published.append(f"published: {g.published - len(published)} counted by the grant")
    found += published
    return found + [x for x in c.release_actions if x not in found]


HEAD_EVENTS = frozenset({"ship", "push"})  # the events that record a CR's pushed head


def acts(d: BatchRecord, c: CrEntry, events: Iterable[EventRecord]) -> list[str]:
    """What a release did that cannot be undone or that holds the user's word: what
    `done_actions` finds, its recorded PR, its branch pushed (a `push` or a `ship` event), its
    approvals and the procedure word. Nothing for a release that has not acted, nor for any other
    CR. A grant set but unspent and a refused `release go` are no act."""
    if c.kind != "release":
        return []
    found = list(events)
    out = done_actions(d, c, found)
    if c.pr:
        out.append(f"PR {c.pr}")
    pushed = next((e for e in found if e.cr == c.id and e.kind in HEAD_EVENTS), None)
    if pushed is not None:
        out.append(f"pushed branch {pushed.branch or c.branch or '?'}")
    out += [f"approval: {a}" for a in c.approvals]
    if c.procedure:
        out.append(f"procedure word: {c.procedure}")
    return out


def drop_waits_for_handback(c: CrEntry) -> bool:
    """`order drop` of this release is taken only once its Driver has handed it back: it is live
    with its release PR recorded."""
    return c.kind == "release" and c.status in LIVE and bool(c.pr)


def abandon_waits_for_handback(c: CrEntry) -> bool:
    """`order abandon` of this release is taken only once its Driver has handed it back."""
    return c.status in LIVE


LAPSING = ("approved:", "procedure:", "wait:")  # the notes that carried what lapses


def lapse(d: BatchRecord, c: CrEntry) -> list[str]:
    """A release that leaves the batch, or is abandoned, loses what the user gave it and it did not
    use: its approvals, the procedure word, its grant with its published count and amount; the
    notes that recorded them read as lapsed. What lapsed, to tell."""
    if c.kind != "release":
        return []
    found = [f"approval: {a}" for a in c.approvals]
    if c.procedure:
        found.append(f"procedure word: {c.procedure}")
    g = grant_of(d, c)
    if g is not None and (g.autonomous or g.fixes or g.published or g.budget_usd):
        amount = f", amount ${g.budget_usd}" if g.budget_usd else ""
        found.append(
            f"grant: releases={g.autonomous}, fixes={'on' if g.fixes else 'off'}, "
            f"published={g.published}{amount}"
        )
    c.unset("approvals")
    c.unset("procedure")
    drop_grant(d, c)
    if c.notes:
        c.notes = [f"lapsed {n}" if n.startswith(LAPSING) else n for n in c.notes]
    return found
