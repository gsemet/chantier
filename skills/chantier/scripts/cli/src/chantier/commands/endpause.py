"""The end of a batch's last CR: the merged CRs' worktrees and branches are removed, then the
batch is paused (the one pause body, `closing.record_pause`)."""

from __future__ import annotations

from chantier.commands import tidy
from chantier.commands.closing import record_pause
from chantier.commands.leftover import ended_words, left, way_back, way_out
from chantier.core.batch import read_batch
from chantier.core.clock import now
from chantier.core.endblockers import end_blockers
from chantier.core.records import BatchRecord, EventRecord, read_events
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch
from chantier.rails import all_merged
from chantier.rails_proven import proven

__all__ = ["end_of_batch", "left_open", "way_back"]
PAUSE = "`chantier pause --epoch <n>`"


def _next_line() -> str:
    return (
        "next: the retro is offered to the user, drafted only on their yes; then offer the "
        "close (`chantier close`, then `close --yes` on the user's yes)"
    )


def left_open(d: BatchRecord, events: list[EventRecord]) -> list[str]:
    """A CR ended and every CR not ended is parked, held or blocked, or queued behind such CRs:
    the batch pauses nothing and cleans nothing; one line says what keeps it open."""
    met = proven(d, events)
    rest = left(d, met)
    if not rest:
        return []
    ways = "; ".join(way_back(d, c, met) for c in rest)
    out = way_out(d, rest, events)
    return [
        f"{d.id}: every other CR is {ended_words(d)}; {ways}: "
        f"the batch stays open until it comes back or the user sends it out ({out})"
    ]


def end_of_batch(repo: Repo, batch: str, trigger: str) -> list[str]:
    """The batch's last CR just ended (locks released): clean, then pause, and say what is next.
    When the pause cannot run, nothing is cleaned and the line says what blocks it."""
    d = read_batch(repo, batch)
    if d.status == "paused":
        return []
    if not all_merged(d):
        return left_open(d, read_events(repo.store, repo.batch_dir(batch)))
    causes = end_blockers(d)
    if causes:
        return [
            f"every CR is {ended_words(d)}, not paused: {'; '.join(causes)}; "
            f"{PAUSE} once they are done"
        ]
    git_lines, kept = tidy.clean_merged(repo, d)
    with RenderedBatch(repo, batch, actor="foreman") as b:
        blocked = end_blockers(b.record)
        if blocked:  # it changed while we cleaned
            return [
                *git_lines,
                f"every CR is {ended_words(b.record)}, not paused: {'; '.join(blocked)}; "
                f"{PAUSE} once they are done",
            ]
        for o in b.record.orders:
            if not o.done:
                o.done = now()
                b.log("order-done", None, order=o.id)
        summary = record_pause(repo, b, trigger)
    return [
        *git_lines,
        f"paused {batch}: every CR is {ended_words(d)}; cost to date below",
        f"report: {b.dir / 'STATUS.md'}",
        *summary,
        _next_line(),
        *kept,
    ]
