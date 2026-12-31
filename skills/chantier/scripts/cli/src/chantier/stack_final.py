"""A stack batch's delivery: when the user is asked to merge. `continuous-stack` (the default, a
record with no `delivery`) asks as soon as a bottom part of the stack is mergeable; `final` asks
once, when everything the user has to merge is ready (`holds`), or when nothing more can move
(decision 5 of CR-597). One predicate, read from the record and the events only (no forge, no git),
so `next`, `status`, `judge`, `asks` and the shape line never disagree; it reads the same on a
running and on a paused batch."""

from __future__ import annotations

from typing import NamedTuple

from chantier.core.no_pr import is_study
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.releases import holding, marked, over_amount, ranked
from chantier.core.repo import Repo
from chantier.core.waits import open_counted
from chantier.rails import is_held, is_parked, over_budget
from chantier.rails_proven import proven
from chantier.stack_read import gaps, mergeable, names, ready_at
from chantier.stack_shape import shape_line
from chantier.stack_words import (
    CONTINUOUS,
    FINAL,
    draft_waits,
    held_for_grant,
    held_reason,
    is_final,
)
from chantier.stacks import chain, forming, needed
from chantier.status.release_due import done_restacks, marked_restacks, moved_restacks, restacks
from chantier.status.words import parked_reason, takeable, unheld, waits, waits_on

NOT_DUE = "delivery final, not due"
TOPIC = "stack-final"
SEND_ONLY = (
    "send it only on the user's word or a `deliver by` time; the Site Manager will not ask "
    f"for a merge on it otherwise (`help {TOPIC}`)"
)


def _restacks_owed(d: BatchRecord, events: list[EventRecord]) -> bool:
    """`next` lists a restack owed to the stack (`due._restacks`), a release done included."""
    owed, _ = restacks(d, events)
    ranks = [c.id for c in ranked(d.crs)]
    return bool(
        owed or moved_restacks(d, events) or marked_restacks(d, ranks) or done_restacks(d, events)
    )


def _take_stack_owed(d: BatchRecord) -> bool:
    """`stacks.stack_due`'s rule, whatever the batch's state (a paused batch reads as a running)."""
    return len([x for x in forming(d) if not x.stacked]) >= needed(d)


def can_start(d: BatchRecord, c: CrEntry, met: frozenset[str]) -> bool:
    """A queued CR `take` would accept once a slot is free: no `order slots 0`, no budget spent,
    nothing it waits for, not held, no release amount spent."""
    return (
        c.status == "queued"
        and d.slots > 0
        and not over_budget(d)
        and not is_held(c)
        and not waits(d, c, met)
        and not over_amount(d, c)
    )


def comes_back(c: CrEntry, cleared: set[str]) -> bool:
    """A blocked CR that comes back with nobody's word: a `waits:` reason or an open pipeline wait,
    an `unheld:` CR to take back, a parked CR whose wait is cleared, or a cleared CR of any ground
    (`words.takeable`: `cleared` holds their ids)."""
    if c.status != "blocked" or is_held(c) or c.handover is not None:
        return False
    pipeline = any(w["type"] == "pipeline" for w in open_counted(c))
    parked = parked_reason(c) and not open_counted(c)
    return waits_on(c) or unheld(c) or pipeline or parked or c.id in cleared


def _cleared(d: BatchRecord, events: list[EventRecord]) -> set[str]:
    waiting = {c.id for c in d.crs if c.environment_wait}  # it still moves the batch
    return {x.cr for x in takeable(d, events, waiting) if x.why != "queued"}


def moving(d: BatchRecord, events: list[EventRecord]) -> bool:
    """Some CR is working, can start or comes back: the batch can still move."""
    cleared, met = _cleared(d, events), proven(d, events)
    return any(
        c.status == "working" or can_start(d, c, met) or comes_back(c, cleared)
        for c in d.crs
        if not is_study(c)  # nothing advances a recorded study
    )


def complete(d: BatchRecord, events: list[EventRecord]) -> bool:
    """Every CR of the chain has handed back ready (a release included) and no parked CR whose
    wait is cleared is about to come back into it."""
    order = chain(d)
    cleared = _cleared(d, events)
    back = any(c.status == "blocked" and is_parked(c) and comes_back(c, cleared) for c in d.crs)
    return bool(order) and all(c.status == "ready" for c in order) and not back


def holds(d: BatchRecord, events: list[EventRecord]) -> bool:
    """The `final` ask is due on the stack's own steps: no stack driver, no `take stack` due, no
    restack owed, and the stack is complete or nothing more can move. False outside `final`."""
    if not is_final(d) or d.stack_agent or _take_stack_owed(d) or _restacks_owed(d, events):
        return False
    return complete(d, events) or not moving(d, events)


class Final(NamedTuple):
    """What a `final` stack batch reads."""

    holds: bool  # `holds`: the ask is due when `unnamed` is not empty
    complete: bool
    ready: int  # CRs of the chain handed back ready
    total: int  # CRs of the chain
    to_come: list[str]  # CRs of the chain not handed back ready
    part: list[CrEntry]  # the mergeable part
    unnamed: list[CrEntry]  # of it, those no ask since their last hand-back has named
    after: list[tuple[str, list[CrEntry]]]  # PRs to merge after a release is published
    left_out: list[tuple[str, str]]  # (CR, why), when the stack is not complete

    @property
    def due(self) -> bool:
        return self.holds and bool(self.unnamed)


def marked_not_due(text: str) -> bool:
    """An ask recorded while not due (`mark`): the user may never have seen it."""
    return NOT_DUE in text


def mark(to_come: list[str]) -> str:
    """The mark `asks` puts at the end of a partial ask."""
    return f"({NOT_DUE}; to come: {', '.join(to_come) or 'none'})"


def _unnamed(d: BatchRecord, events: list[EventRecord], part: list[CrEntry]) -> list[CrEntry]:
    """The CRs of the part that no ask (not marked) sent since their last ready hand-back names."""
    ids = [x.id for x in d.crs]
    sent = [a for a in d.asks if a.sent is not None and not marked_not_due(a.text)]
    return [
        c
        for c in part
        if not any(
            a.sent is not None
            and a.sent >= (ready_at(events, c.id) or "")
            and c.id in names(a.text, ids)
            for a in sent
        )
    ]


def _release_of(
    d: BatchRecord, c: CrEntry, part: list[CrEntry], order: list[CrEntry]
) -> str | None:
    """The release `c` waits for the publication of: a running one that does not wait for it, or
    the nearest one under it whose PR is in the ask or is held for its grant."""
    if marked(c) or c.kind == "release" or not c.pr:
        return None
    if running := holding(d.crs, c):
        return running[0].id
    under = order[: order.index(c)]
    if any(x.status != "ready" for x in under):
        return None
    rel = next((x for x in reversed(under) if x.kind == "release"), None)
    if rel is not None and (rel in part or held_for_grant(d, rel)):
        return rel.id
    return None


def _after(d: BatchRecord, part: list[CrEntry]) -> list[tuple[str, list[CrEntry]]]:
    """The ready PRs of the chain, not in the mergeable part, that wait only for a release to be
    published, by release."""
    order = chain(d)
    found: dict[str, list[CrEntry]] = {}
    for c in order:
        if c.status == "ready" and c not in part and (rel := _release_of(d, c, part, order)):
            found.setdefault(rel, []).append(c)
    return list(found.items())


def _not_ready(d: BatchRecord, c: CrEntry, met: frozenset[str]) -> str:
    """Why a CR of the chain is not ready, from the record."""
    if c.status == "blocked":
        said = f"blocked: {' '.join((c.blocked_reason or 'no reason recorded').split())[:80]}"
        return f"with the user (order {c.handover.order})" if c.handover else said
    if c.status == "working":
        return "still working"
    if why := waits(d, c, met):
        return f"waits for {', '.join(why)}"
    if over_budget(d):
        return "budget spent"
    if over_amount(d, c):
        return "its release's amount is spent"
    return "no slots" if d.slots <= 0 else "not started"


def _left(repo: Repo, d: BatchRecord, c: CrEntry, order: list[CrEntry]) -> str:
    """Why a ready CR of the chain is not in the mergeable part."""
    under = order[: order.index(c)]
    if bad := next((x for x in under if x.status != "ready"), None):
        return f"{bad.id} under it is not ready"
    if reason := held_reason(d, c):
        return reason
    if not c.pr:
        return "ready locally, no PR"
    return f"PR in draft, waits for {draft_waits(d, c, repo)}"


def _left_out(
    repo: Repo,
    d: BatchRecord,
    part: list[CrEntry],
    after: list[tuple[str, list[CrEntry]]],
    met: frozenset[str],
) -> list[tuple[str, str]]:
    """Each CR left out, with why: those of the chain not ready or not mergeable (not the PRs
    named for after a publication, nor a release PR held for its grant), then the held and the
    parked CRs, outside the chain."""
    order = chain(d)
    later = {c.id for _, crs in after for c in crs}
    found: list[tuple[str, str]] = []
    for c in order:
        if c in part or c.id in later or (c.kind == "release" and held_for_grant(d, c)):
            continue
        why = _not_ready(d, c, met) if c.status != "ready" else _left(repo, d, c, order)
        found.append((c.id, why))
    for c in sorted(d.crs, key=lambda x: x.order):
        if c in order:
            continue
        if is_held(c):
            found.append((c.id, f"held (order {c.held})"))
        elif is_parked(c):
            found.append(
                (c.id, f"parked ({'; '.join(w['ref'] for w in open_counted(c)) or 'wait cleared'})")
            )
    return found


def reading(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> Final:
    """What a stack batch reads under `final` (the figures are the record's whatever the
    delivery): the predicate, the mergeable part and what it holds back."""
    order = chain(d)
    part = mergeable(repo, d)
    done = complete(d, events)
    after = _after(d, part)
    return Final(
        holds(d, events),
        done,
        sum(c.status == "ready" for c in order),
        len(order),
        [c.id for c in order if c.status != "ready"],
        part,
        _unnamed(d, events, part),
        after,
        [] if done else _left_out(repo, d, part, after, proven(d, events)),
    )


def pairs(events: list[EventRecord], crs: list[CrEntry]) -> str:
    """`<cr>=<link>[ gaps: <gaps>] …`, the pairs an ask names its CRs with."""

    out = []
    for x in crs:
        found = " ".join(gaps(events, x).split())
        out.append(f"{x.id}={x.shown_pr()}" + (f" gaps: {found}" if found else ""))
    return " ".join(out)


def clauses(events: list[EventRecord], r: Final) -> list[str]:
    """The clauses the final ask carries after the stack's: the PRs to merge after a release is
    published, then the CRs left out with why."""
    out = [f"after {rel} is published: {pairs(events, crs)}" for rel, crs in r.after]
    return out + ([left_out_clause(r)] if r.left_out else [])


def left_out_clause(r: Final) -> str:
    """`left out: <cr> <why>; …`."""
    return "left out: " + "; ".join(f"{c} {why}" for c, why in r.left_out)


def delivery_line(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[str]:
    """`status`'s `stack delivery:` line, for a stack batch; [] for any other."""
    if d.mode != "stack":
        return []
    if not is_final(d):
        return [f"stack delivery: {CONTINUOUS} (asked as the mergeable part grows)"]
    r = reading(repo, d, events)
    figures = f"{r.ready} of {r.total} ready"
    if r.complete and r.holds:
        what = f"stack complete; {figures}"
    elif r.holds:
        what = f"nothing more can move; {figures}; {left_out_clause(r)}"
    else:
        come = ", ".join(r.to_come) or "none, a stack step is due first"
        what = f"one ask when the stack is complete; {figures}; to come: {come}"
    return [f"stack delivery: {FINAL} ({what})"]


def after_line(r: Final) -> list[str]:
    """`stack: after <release> is published: <cr> …` while those PRs are not mergeable yet."""
    return [
        f"stack: after {rel} is published: {', '.join(c.id for c in crs)}" for rel, crs in r.after
    ]


def not_due_lines(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[str]:
    """The `no ask:` lines of `judge` while the final ask is not due: the delivery, the CRs still
    to come, and the way out."""
    r = reading(repo, d, events)
    come = ", ".join(r.to_come) or "a stack step first"
    return [
        f"no ask: {d.id} delivers `{FINAL}`: the stack is asked once, when it is complete or "
        f"nothing more can move; still to come: {come} (`help {TOPIC}`)",
        "on the user's word: `order delivery --note continuous-stack` asks as the part grows",
    ]


def shape(d: BatchRecord, events: list[EventRecord]) -> list[str]:
    """`stack_shape.shape_line` with what the delivery adds (it reads the events)."""
    return shape_line(d, holds(d, events))
