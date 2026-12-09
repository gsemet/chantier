"""`order accept <cr> --note "<the user's words>"`: the user accepts a CR handed back ready with no
PR (`handback --no-pr`); it ends done, its folder in `3-done` with `delivery.md`."""

from __future__ import annotations

from chantier.commands.orders_word import Word, target
from chantier.core import no_pr
from chantier.core.clock import now
from chantier.core.ended import DONE
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.records import CrEntry
from chantier.lifecycle.stages import accepted_cr

USAGE = 'order accept <cr> --note "<the user\'s words>"'


def check_accept(c: CrEntry) -> None:
    """The refusals of `order accept`, changing nothing: only a CR handed back ready with no PR."""
    if no_pr.findings_ready(c):
        return
    if c.status == DONE:
        raise ChantierError(f"order accept: {c.id} is already done", EXIT_PRECONDITION)
    if c.status == "ready" and c.pr:
        why = f"is ready with its PR {c.pr}: its end is the user's `order merged {c.id}`"
    elif c.status == "ready":
        why = "is ready, not handed back with --no-pr: only a CR with no PR is accepted"
    else:
        why = (
            f"is {c.status}: only a CR handed back ready with no PR "
            f"(`handback {c.id} ready <note> --no-pr`) is accepted"
        )
    raise ChantierError(f"order accept: {c.id} {why}", EXIT_PRECONDITION)


def accept(w: Word) -> list[str]:
    """The CR ends done: its folder goes to `3-done` with `delivery.md`, its links removed as at
    a merge; the verdict and every warning of the hand-back are said again."""
    b, c = w.b, target(w)
    note = w.note.strip()
    if not note:
        raise ChantierError(USAGE, EXIT_USAGE)
    check_accept(c)
    seen = c.no_pr
    assert seen is not None  # findings ready
    seen.note = note
    seen.accepted = now()
    c.unset("held")
    kept = accepted_cr(b, c)
    if c.lease is not None and c.lease.ended is not None and c.agent:
        b.log("agent", c.id, agent=None)
        b.touch(c, agent=None)  # its Driver handed back: the cleanup does not wait for it
    b.touch(c, status=DONE, no_pr=seen)
    w.ended = True  # `end_of_batch` pauses the batch, or says what keeps it open
    return [
        f"done {c.id}: accepted with no PR ({note}), moved to 3-done",
        *no_pr.warning_lines(c),
        *kept,
    ]
