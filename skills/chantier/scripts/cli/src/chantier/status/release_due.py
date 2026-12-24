"""What releases add to the steering session's due list, read from the record and the events: the
restacks they owe, and when a CR a release held back is due again."""

from __future__ import annotations

from chantier.core import handover as handed
from chantier.core.cr_times import ended
from chantier.core.ended import ABANDONED, ENDED
from chantier.core.no_pr import is_study
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.releases import fix_apart, marked, ranked, releases
from chantier.rails import is_held, is_parked
from chantier.stack_words import held_reason
from chantier.stacks import chain, in_order, stacked_on


def _held_until(d: BatchRecord, events: list[EventRecord], c: CrEntry) -> tuple[str, str]:
    """When the last release that held `c` back ended, and its id: one that ran, did not wait for
    `c` and is not its own."""
    found = [
        (ended([e for e in events if e.cr == r.id], r) or "", r.id)
        for r in releases(d.crs)
        if r.status in ENDED
        and r.attempts
        and r.id != c.id
        and c.id not in r.after
        and c.fix_for != r.id
    ]
    return max(found, default=("", ""))


def _cleared(events: list[EventRecord], c: CrEntry) -> str:
    """When a `ship` last cleared a mark of `c`."""
    return max((e.t for e in events if e.kind == "ship" and e.cr == c.id and e.cleared), default="")


def _handed_back(events: list[EventRecord], cr_id: str) -> str:
    found = (e.t for e in events if e.kind == "handback" and e.cr == cr_id and e.result == "ready")
    return max(found, default="")


def _turned_ready(events: list[EventRecord], cr_id: str, since: str) -> str:
    """When `stack --out-of-draft` last turned the CR ready, at or after `since`; else ""."""
    found = (
        e.t
        for e in events
        if e.kind == "pr-draft" and e.cr == cr_id and e.draft is False and e.t >= since
    )
    return max(found, default="")


def freed_since(d: BatchRecord, events: list[EventRecord], crs: list[CrEntry]) -> str:
    """The time an ask about these CRs counts from: the latest of each one's last ready hand-back,
    the end of each release that held it back, the `ship` that cleared its mark and, for one held
    so, the `stack --out-of-draft` that turned it ready. Empty when none is recorded."""
    found = [""]
    for c in crs:
        freed = max(_held_until(d, events, c)[0], _cleared(events, c))
        found += [_handed_back(events, c.id), freed]
        if freed:
            found.append(_turned_ready(events, c.id, freed))
    return max(found)


def done_releases(d: BatchRecord, events: list[EventRecord]) -> list[tuple[str, list[str]]]:
    """In a stack batch, per finished release, the CRs it held back that are ready, free of any
    hold, and still a draft: the stack driver turns them ready."""
    found: dict[str, list[str]] = {}
    for c in chain(d):
        if c.status != "ready" or c.pr_draft is not True or c.kind == "release":
            continue
        until, release = _held_until(d, events, c)
        kept = until and _handed_back(events, c.id) <= until  # handed back while it was held
        if kept and not held_reason(d, c) and not _turned_ready(events, c.id, until):
            found.setdefault(release, []).append(c.id)
    return list(found.items())


def done_restacks(d: BatchRecord, events: list[EventRecord]) -> list[tuple[str, list[str]]]:
    """`done_releases` as a restack to send: none of a CR the user's handover holds."""
    waiting = handed.waiting(d)
    found = ((r, [x for x in ids if x not in waiting]) for r, ids in done_releases(d, events))
    return [(r, ids) for r, ids in found if ids]


def _shipped(events: list[EventRecord], cr_id: str) -> int:
    return max((i for i, e in enumerate(events) if e.kind == "ship" and e.cr == cr_id), default=-1)


def moved_restacks(d: BatchRecord, events: list[EventRecord]) -> list[str]:
    """In an ordered batch, one line per CR with a PR that an `order after` moved across a release
    since its last `ship`: its base is the one of its new place."""
    out, waiting = [], handed.waiting(d)
    ordered = in_order(d) if d.mode in {"stack", "series"} else []
    for c in (x for x in ordered if x.id not in waiting):
        shipped = _shipped(events, c.id)
        by = [
            str(e.cr)
            for i, e in enumerate(events)
            if i > shipped and e.kind == "depends" and c.id in (e.moved or [])
        ]
        if c.pr and by:
            out.append(
                f"restack owed: {c.id} moved across {by[-1]} (`order after`): rebase it onto "
                "the base of its new place and ship (`help stack-restack`)"
            )
    return out


def restacks(d: BatchRecord, events: list[EventRecord]) -> tuple[list[str], str]:
    """The open CRs of the chain with a PR whose last `ship` came before the last merge of a CR
    below them (the merge moved their base), and the highest CR merged so."""
    place = {c.id: i for i, c in enumerate(ranked(d.crs))}
    found = {c.id: c for c in d.crs}
    merges = [
        (i, found[e.cr])
        for i, e in enumerate(events)
        if e.kind == "order" and e.order_kind == "merged" and e.cr in found
    ]
    owed: list[str] = []
    by, waiting = "", handed.waiting(d)  # nobody restacks these until the return
    for c in (x for x in chain(d) if x.id not in waiting):
        below = [
            (i, m.id)
            for i, m in merges
            if place[m.id] < place[c.id] or (c.kind == "release" and fix_apart(d.crs, m))
        ]
        if c.pr and below and _shipped(events, c.id) < below[-1][0]:
            owed.append(c.id)
            by = max(by, below[-1][1], key=lambda x: place.get(x, -1))
    return owed, by


def marked_restacks(d: BatchRecord, order: list[str]) -> list[tuple[str, str]]:
    """One restack owed for each CR that carries a leaving CR's changes, held and parked ones once
    they are back: the unit and the line. A working CR's branch is its Driver's, who restacks it
    on a note; in a stack the others are the stack driver's."""
    found = {c.id: c for c in d.crs}
    out, waiting = [], handed.waiting(d)
    for c in (found[i] for i in order if i not in waiting):
        marks = marked(c)
        if not marks or is_held(c) or is_parked(c):
            continue
        if is_study(c) and not (d.mode == "stack" and c.status == "ready"):  # `take` refuses it
            continue
        head = f"restack owed: {c.id} carries {', '.join(marks)}'s changes"
        if d.mode == "stack" and c.status != "working":
            out.append(("stack", f"{head}: the stack driver rebases it without them and ships"))
            continue
        if d.mode == "stack":
            note = f"rebase: stacked on {stacked_on(d, c, marks)}, without {', '.join(marks)}"
        else:
            word = "abandoned" if found[marks[-1]].status == ABANDONED else "dropped"
            note = f"rebase: {marks[-1]} {word}"
        how = (
            f"send its Driver the note `{note}`"
            if c.status == "working"
            else f'`take {c.id} --note "{note}" --epoch <n>`'
        )
        out.append((c.id, f"{head}: {how}"))
    return out
