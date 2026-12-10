"""The stack's lease number seen from a CR: what it claims, and why a CR's command refuses it."""

from __future__ import annotations

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, Lease

# the stack driver's commands on a CR, which it runs with no `--lease`
STACK_FORMS = {"ship": "ship {cr} <pr link>", "gate": "gate {cr} <name>…", "note": "note {cr} …"}
# a Driver's command whose `what` is not the form one runs
DRIVER_FORMS = {"msg": "msg steering <kind> <text> --cr {cr}"}
# a stale stack lease: the clearance ends it, so `take stack` needs no `--reclaim`
STACK_RESTART = "`agents set stack - --epoch <n>` then `take stack --epoch <n>`"


def stacks_number(d: BatchRecord, cr: str, number: int) -> bool:
    """`number` is the stack's lease, not ended, and the CR is in the stack's chain."""
    from chantier.stacks import chain  # noqa: PLC0415 - imports the rails

    stack = d.stack_lease
    if stack is None or stack.ended or stack.n != number:
        return False
    return cr in {x.id for x in chain(d)}


def number_refusal(cr: str, number: int, own: Lease, state: str | None, what: str) -> ChantierError:
    """The stack's number on a CR's command: what to run instead. `state` is that of the CR's own
    lease, None once it ended. When the number is also that of the CR's own ended lease, its old
    Driver is told first to stop."""
    stop = ""
    if own.ended and own.n == number:
        stop = f"{cr}'s lease {number} ended: if it was yours, stop at once, nothing recorded; "
    stacks = f"lease {number} is the stack's"
    word = what.split(maxsplit=1)[0]
    form = STACK_FORMS.get(word)
    if form is None:
        named = DRIVER_FORMS[word].format(cr=cr) if word in DRIVER_FORMS else what
        text = (
            f"{stop}{stacks}: `{named}` is {cr}'s Driver's; the stack's number goes on the "
            "stack's commands (`stack`, `forge-stack`, `push <cr> --unit stack`, `lease stack`, "
            "among others)"
        )
    elif state is not None:  # a Driver holds the CR: no form with no `--lease` is the stack's
        text = f"{what}: {stacks}, not {cr}'s: {cr}'s lease {own.n} is {state}: its Driver runs it"
    else:
        who = f"{stop}if you are the stack driver, " if stop else f"{stacks}, not {cr}'s: "
        text = f"{what}: {who}run `{form.format(cr=cr)}` with no --lease"
    return ChantierError(
        f"{text} ({'' if stop else 'nothing recorded; '}`help lease`)", EXIT_PRECONDITION
    )
