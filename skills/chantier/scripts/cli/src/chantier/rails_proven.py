"""The CRs a chained `after` wait counts as met before they are handed back ready."""

from __future__ import annotations

from chantier.core.heads import approved_and_verified
from chantier.core.records import BatchRecord, CrEntry, EventRecord, read_events
from chantier.core.releases import marked
from chantier.core.repo import Repo
from chantier.rails import apart, is_release


def _may_be_proven(c: CrEntry) -> bool:
    """Open for the chained wait: working or blocked, with a PR, not parked, held, handed over or
    carrying the changes of a CR that left."""
    if c.status not in {"working", "blocked"} or not c.pr:
        return False
    return not (apart(c) or c.handover or marked(c))


def proven(d: BatchRecord, events: list[EventRecord]) -> frozenset[str]:
    """The CRs that meet a CR's `after` wait before they are handed back ready: working or
    blocked, with a PR, and at their pushed head a VERIFIED verdict, run there or carried, and the
    Inspector's approval since their last round. CI is not read."""
    return frozenset(
        c.id
        for c in d.crs
        if _may_be_proven(c) and approved_and_verified([e for e in events if e.cr == c.id], c.head)
    )


def proven_now(repo: Repo, d: BatchRecord) -> frozenset[str]:
    """`proven` from the batch's events, read only when a queued CR waits for a CR it could be."""
    waited = {i for c in d.crs if c.status == "queued" and not is_release(c) for i in c.after}
    if not any(c.id in waited and _may_be_proven(c) for c in d.crs):
        return frozenset()
    return proven(d, read_events(repo.store, repo.batch_dir(d.id)))
