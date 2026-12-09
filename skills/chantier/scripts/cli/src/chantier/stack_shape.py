"""The shape of a stack batch: what makes a per-CR ready ask a stack matter (`shape_blockers`),
the next step of its Foreman (`next_step`) and the lines of `status --refresh` and `brief
foreman` that show both (`shape_line`). Read from the record only."""

from __future__ import annotations

from chantier.core.records import BatchRecord, CrEntry
from chantier.stack_words import FINAL
from chantier.stacks import FORMING, chain, stack_due, standing


def shape_blockers(b_data: BatchRecord, cr: str | None = None) -> list[CrEntry]:
    """The CRs that make a per-CR ready ask for `cr` a stack matter, in `chain` order: every CR
    of the chain but `cr` with a PR, and every CR of the chain with `stacked` set (`cr` included).
    A fix CR, a held CR, a merged or a cancelled one is not in the chain, so never listed. With
    `cr=None`, the batch as a whole."""
    return [x for x in chain(b_data) if (x.pr and x.id != cr) or x.stacked]


def next_step(b_data: BatchRecord) -> str:
    """The step a stack batch's Foreman is next due for, as the shape line and the refusal of a
    per-CR ready ask say it: `stack_due`'s rule, not a copy of it."""
    if b_data.stack_agent:
        return "note to the stack driver"
    if stack_due(b_data):
        return "take stack"
    if standing(b_data):
        return "take stack at the next ready CR or merge"
    return f"parallel until {FORMING} ready with a PR"


def shape_line(b_data: BatchRecord, final_holds: bool = False) -> list[str]:
    """The lines of `status --refresh` and `brief foreman` for a stack batch: its shape, read
    from the record only, then the topic to read; [] for any batch that is not a stack. Under the
    `final` delivery the line says so, and before the first stack a lone ask is held until the
    stack's one ask (`final_holds`: `stack_final.holds`, which reads the events)."""
    if b_data.mode != "stack":
        return []
    order = chain(b_data)
    native = [x.id for x in order if x.stacked]
    with_pr = [x for x in order if x.pr]
    if native or len(with_pr) >= FORMING:
        alone = "through the stack's ask"
    elif with_pr:
        alone = f"allowed for {with_pr[0].id} only"
    else:
        alone = "allowed"
    final = b_data.delivery == FINAL
    if final and not native and not final_holds:
        alone = "held until the stack's one ask"
    present = f"present ({', '.join(native)})" if native else "absent"
    return [
        f"shape stack: next {next_step(b_data)}; stack driver: {b_data.stack_agent or 'none'}; "
        f"native stack: {present}; alone asks: {alone}" + ("; delivery: final" if final else ""),
        "shape: stack: read `$CHANTIER help stack` now and after each compaction",
    ]
