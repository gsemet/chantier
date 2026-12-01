"""`chantier order waive`: a long gate waived, recorded as a fact on each CR it covers."""

from __future__ import annotations

from pathlib import Path

from chantier.core.batch import Batch
from chantier.core.errors import ChantierError
from chantier.core.records import CrEntry, GateWaiver
from chantier.core.releases import fix_apart, is_change
from chantier.lifecycle.backlog import backlog_folder
from chantier.rails import ENDED
from chantier.stack_parts import part_top, part_tops
from chantier.stacks import chain

USAGE = (
    'order waive stack --note "<the user\'s words>" | order waive <cr> --note '
    '"<the user\'s words>" --follow-up <backlog folder> (--note - withdraws)'
)


def stack_waiver(b: Batch) -> GateWaiver | None:
    """The stack waiver that stands: that of an open CR of the chain, in a stack batch."""
    for x in chain(b.record):
        if x.gate_waiver is not None and x.gate_waiver.scope == "stack":
            return x.gate_waiver
    return None


def join_waiver(b: Batch, added: CrEntry) -> list[str]:
    """A CR added under a standing stack waiver takes it too; the line that says whose gate
    validates it. A release and its fixes take none."""
    standing = stack_waiver(b)
    if standing is None or not is_change(b.record.crs, added):
        return []
    added.gate_waiver = standing.model_copy()
    top = part_top(b.record, added)
    whose = (
        "it is its part's top, its gate validates"
        if top is None or top.id == added.id
        else f"validated by the gate of {top.id}, its part's top"
    )
    return [f"{added.id} joins the stack waiver {standing.order}: {whose}"]


def _validators(b: Batch) -> str:
    tops = [x.id for x in part_tops(b.record)]
    if len(tops) > 1:
        return f"validated by the gates of {', '.join(tops)}, each part's top"
    return f"validated by the gate of {tops[0] if tops else 'the stack top'}"


def waive_stack(b: Batch, note: str, follow_up: str | None, oid: str) -> list[str]:
    """One long gate on each part's top only (`stack_parts`): every open change CR of the chain
    takes the waiver (its part's top validates it); `note` `-` withdraws it."""
    if b.record.mode != "stack":
        raise ChantierError(
            f"order waive stack: {b.id} is a {b.record.mode} batch, not a stack: one long "
            "gate on the top PR needs a stack (`order waive <cr> --follow-up <folder>` "
            "waives one CR's gate)"
        )
    crs = [x for x in chain(b.record) if x.kind != "release"]
    if note == "-":
        gone = [x for x in crs if x.gate_waiver and x.gate_waiver.scope == "stack"]
        for x in gone:
            x.unset("gate_waiver")
            b.touch(x)
        return [f"stack waiver withdrawn on {', '.join(x.id for x in gone) or 'no CR'}"]
    if follow_up:
        raise ChantierError("order waive stack: the top's gate validates, no --follow-up")
    covered = [x for x in crs if not (x.gate_waiver and x.gate_waiver.scope == "cr")]
    for x in covered:
        x.gate_waiver = GateWaiver(order=oid, scope="stack", note=note)
        b.touch(x)
    return [
        f"long gate waived on {', '.join(x.id for x in covered) or 'no CR'} ({oid}): "
        f"{_validators(b)}"
    ]


def waive_cr(b: Batch, c: CrEntry, note: str, follow_up: str | None, oid: str) -> list[str]:
    """One CR's long gate, with nothing in the batch to validate it: the backlog folder of the CR
    that runs it on main afterwards is required and must exist; `note` `-` withdraws."""
    if note == "-":
        if c.gate_waiver is not None and c.gate_waiver.scope == "stack":
            raise ChantierError(
                f"order waive {c.id}: its long gate is waived by the stack waiver "
                f"({c.gate_waiver.order}), not by a waiver of its own: withdraw that one for "
                "the whole stack with `order waive stack --note -`"
            )
        c.unset("gate_waiver")
        b.touch(c)
        return [f"{c.id}: long gate waiver withdrawn, it needs its long gate again"]
    if c.kind == "release" or fix_apart(b.record.crs, c) or c.status in ENDED:
        raise ChantierError(
            f"order waive: {c.id} is a {c.kind} CR, {c.status}: a waiver covers an open change CR"
        )
    if not follow_up:
        raise ChantierError(
            f"order waive {c.id}: --follow-up <backlog folder> names the CR that runs the long "
            "gate on main afterwards (file it first: `file`)"
        )
    folder = backlog_folder(b.repo, Path(follow_up.replace("\\", "/")).name).name
    c.gate_waiver = GateWaiver(order=oid, scope="cr", note=note, follow_up=folder)
    b.touch(c)
    return [f"{c.id}: long gate waived ({oid}): follow-up {folder}"]
