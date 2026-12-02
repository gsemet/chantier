"""`chantier order abandon <release-cr> --note "<the user's words>"`: the user declares abandoned
a release that did what cannot be undone and has not ended. It stays in the batch, ended; the CLI
undoes nothing, and says what stays done and what is left to close. Not `chantier abandon
<folder>`, which throws away a CR that no batch holds."""

from __future__ import annotations

from chantier.commands import carries
from chantier.commands.orders_word import Word, target
from chantier.commands.release_waits import release_gone
from chantier.core import leases
from chantier.core.batch import Batch
from chantier.core.ended import ABANDONED, ENDED
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.records import CrEntry, read_events
from chantier.core.releases import abandon_waits_for_handback, done_actions, lapse
from chantier.lifecycle.moveout import pr_clause
from chantier.lifecycle.stages import abandoned_cr
from chantier.rails import apart
from chantier.stack_apart import dependents

USAGE = 'order abandon <release-cr> --note "<the user\'s words>"'


def _check(b: Batch, c: CrEntry) -> list[str]:
    """What refuses an abandonment, before anything changes; what the release did."""
    if c.kind != "release":
        raise ChantierError(
            f"order abandon names a release CR; {c.id} is not one (`order drop` takes it out)",
            EXIT_PRECONDITION,
        )
    if c.status in ENDED:
        raise ChantierError(f"order abandon: {c.id} is {c.status}", EXIT_PRECONDITION)
    done = done_actions(b.record, c, read_events(b.repo.store, b.dir))
    if not done:
        raise ChantierError(
            f"order abandon: {c.id} did nothing that cannot be undone: it leaves the batch with "
            f"`order drop {c.id} --note trash|ready|P1..P4`",
            EXIT_PRECONDITION,
        )
    if abandon_waits_for_handback(c):
        raise ChantierError(
            f"{c.id} is working: abandon is taken once its Driver has handed it back",
            EXIT_PRECONDITION,
        )
    return done


def abandon(w: Word) -> list[str]:
    """End the release as abandoned: its record keeps the user's words and what it did, its grant
    and unused approvals lapse, the CRs above it carry its changes unless its PR was merged, and
    its branch and worktree are kept."""
    b, c = w.b, target(w)
    done = _check(b, c)
    note = w.note.strip()
    if not note:
        raise ChantierError(USAGE, EXIT_USAGE)
    c.abandoned = note
    c.release_actions = done  # read before the grant lapses
    # read while it holds its place, with the CRs that waited with it while held or parked
    marked = carries.mark(b, c, dependents(b.record.crs, c, b.record.mode) if apart(c) else [])
    c.append("notes", f"abandoned: {note}")
    lost = lapse(b.record, c)
    leases.end(c.lease)
    c.unset("held")
    c.unset("parked")
    kept = abandoned_cr(b, c)  # a link the OS kept: one line each, the abandonment stands
    b.touch(c, status=ABANDONED, agent=None)
    told = release_gone(b, c)
    w.clause = pr_clause(b, c)
    w.ended = True  # `end_of_batch` pauses the batch, or says what keeps it open
    close = []
    if c.pr:
        by = " (the stack driver)" if b.record.mode == "stack" else ""
        close = [f"close its PR {c.pr}{by}: no branch deletion, no comment"]
    return [
        f"abandoned {c.id}: {c.path}",
        *kept,
        "what it did stays done:",
        *[f"  {x}" for x in done],
        "its branch and worktree are kept",
        *close,
        *[f"lapsed: {x}" for x in lost],
        *told,
        *carries.route(b, c, marked, ABANDONED),
    ]
