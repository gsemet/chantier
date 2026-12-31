"""What the steering session has due, read from the record and the events only: `next --epoch`
prints it, one `due:` line each, and the `state:` line counts it (`status --since`, the steering
watcher). Advice: a safety step stays its command's refusal, and a live lease is never named."""

from __future__ import annotations

from itertools import takewhile
from typing import NamedTuple

from chantier.commands.crs import Across
from chantier.core import environment_slots, lease_stack, leases, no_pr, repair, surface_words
from chantier.core.records import BatchRecord, CrEntry, EventRecord, Lease, OrderRecord
from chantier.core.releases import holding, marked, ranked
from chantier.core.repo import Repo
from chantier.rails import held, qa_open, slot_free
from chantier.rails_release import readiness_key
from chantier.stack_final import Final, clauses, reading
from chantier.stack_parts import part_tops
from chantier.stack_read import mergeable
from chantier.stack_shape import shape_blockers
from chantier.stack_upkeep import grown, single, single_owed, step_lines
from chantier.stack_words import PR_IN_DRAFT, STACK_READINESS, is_final, ready_word
from chantier.stacks import chain
from chantier.status import away, handover_words
from chantier.status.gate import gate_view
from chantier.status.release_due import (
    done_releases,
    done_restacks,
    freed_since,
    marked_restacks,
    moved_restacks,
    restacks,
)
from chantier.status.words import Takeable, takeable


class Due(NamedTuple):
    kind: str  # take, check, drop, judge, gate, order, repair, restack, reclaim
    unit: str
    text: str  # the line, without its `due: `


def order_words(o: OrderRecord) -> str:
    """An order as `status` and `next` name it: its id, kind, CR and the note's start."""
    cr = f" {o.cr}" if o.cr != "-" else ""
    return f"{o.id} {o.kind}{cr}{' ' + o.note[:40] if o.note else ''}"


def restack_line(d: BatchRecord, cr_id: str, above: list[str]) -> list[str]:
    """The `restack owed:` line of `order merged <cr_id>`, or []: who restacks `above`."""
    if not above:
        return []
    head = f"restack owed: {', '.join(above)} stood on {cr_id}'s branch; "
    if d.stack_agent:
        return [
            head + f"the stack driver {d.stack_agent} restacks them in one pass: "
            f"send it the note `merged: {cr_id}` (`help stack-merge`)"
        ]
    return [
        head + "the stack driver restacks them in one pass: one `take stack --epoch <n>` "
        "once every CR this merge merged is recorded (`help stack-merge`)"
    ]


def _take_command(c: CrEntry | None, t: Takeable, environment: str | None = None) -> str:
    """The first CR's `take` in full, with the `--note` of its ground, and the environment it
    waited for; an agent still recorded on it (`rails.check_take`) is cleared first."""
    note = f' --note "{t.note}"' if t.note else ""
    if environment:
        note += f' {environment_slots.flag(environment)} --why "<reason>"'
    cmd = f"`take {t.cr}{note} --epoch <n>`"
    if c is not None and c.agent:
        return f"first `agents set {t.cr} - --epoch <n>`, then {cmd}"
    return cmd


def _named(t: Takeable, freed: dict[str, str]) -> str:
    """A takeable CR as the take item names it: its ground, and the slot that freed for it."""
    said = [f"cleared: {t.why}"] if t.why != "queued" else []
    if t.cr in freed:
        said.append(f"a slot freed on {freed[t.cr]}")
    return f"{t.cr} ({'; '.join(said)})" if said else t.cr


def _take_item(d: BatchRecord, found: list[Takeable], freed: dict[str, str]) -> Due:
    """The one item that names every takeable CR, with the rule `foreman.md` states."""
    first = found[0]
    named = ", ".join(_named(t, freed) for t in found)
    doubt = (
        "in doubt about a dependency, record it (`order after`) and take the next one"
        if d.steering == "direct"
        else "in doubt, send `chain <cr> after <cr>: <reason>` and take the next one"
    )
    c = next((x for x in d.crs if x.id == first.cr), None)
    text = (
        f"a free slot ({len(held(d))} of {d.slots} held): take now, in this order, as far as the "
        f"slots go: {named} ({_take_command(c, first, freed.get(first.cr))}). The user's "
        "priority note on a CR goes before this order. Only an unmet `after`, a hold, a park or "
        f"a wait for an environment keeps a CR back; {doubt}"
    )
    return Due("take", first.cr, text)


def _check_item(w: environment_slots.Wait) -> Due:
    """The ask at each heartbeat for a wait nothing here ends: look at the machine, or, when it
    is described no more, choose another."""
    named = "--environment <name>" if w.gone else environment_slots.flag(w.environment)
    take = f'`take {w.cr} {named} --why "<reason>" --epoch <n>`'
    ask = (
        f"{w.environment} is not described any more: choose another machine (`environments`), "
        f"{take}, or `take {w.cr} --epoch <n>` for the main machine"
        if w.gone
        else f"Check that machine by the host's means; when it can take the CR, {take}"
    )
    return Due("check", w.cr, f"{w.cr} waits for {w.environment}: {w.why}. {ask}")


def _takes(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """A free slot and the CRs `take` gives it, cleared ones first (`words.takeable`), as one
    item; the stack's step when there is one (a `take stack` due, or a note to the running stack
    driver: `stack_upkeep.step_lines`), which holds no slot and shows at 0 slots too."""
    out = []
    waits = environment_slots.environment_waits(repo, d) if d.status == "running" else []
    freed = {w.cr: w.environment for w in waits if w.freed}
    found = takeable(d, events, freed) if d.status == "running" and slot_free(d) else []
    if found and not surface_words.take_held_back(repo, d, events):  # `next` says why, not `take`
        out.append(_take_item(d, found, freed))
    out += [_check_item(w) for w in waits if w.check]
    out += [Due("take", "stack", x) for x in step_lines(d, events)]
    return out


def _asked(d: BatchRecord, key: tuple[str, str], since: str) -> bool:
    """An ask of this readiness key (read or not) sent at or after `since`."""
    ids = [c.id for c in d.crs]
    return any(
        a.sent is not None and a.sent >= since and readiness_key(a.text, ids) == key for a in d.asks
    )


def _free(d: BatchRecord, c: CrEntry) -> bool:
    """No running release holds the CR back, and it carries no changes of a CR that left."""
    return not (marked(c) or holding(d.crs, c))


def _stack_pieces(d: BatchRecord) -> list[CrEntry]:
    """The CRs of the stack's readiness ask, once every CR under its lowest unfinished release
    (all of them with no release; a release whose PR is merged is not in the chain) is ready:
    those that may be merged."""
    under = list(takewhile(lambda c: c.kind != "release", chain(d)))
    if not all(c.status == "ready" for c in under):
        return []
    return [c for c in under if _free(d, c)]


def owed_runs(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """Each ready CR whose carried long gate pass came across CRs it did not hold, and that runs
    the gate: the take-back that runs it (none of a study, which `take` refuses: its ask says what
    is owed)."""
    out = []
    for c in sorted(d.crs, key=lambda c: c.order):
        if c.status != "ready" or not c.head or no_pr.findings_ready(c) or no_pr.is_study(c):
            continue
        g = gate_view(repo, d, c, events, live=False)
        if not g["owes_run"]:
            continue
        across = Across(tuple(g["owed_across"]), g["across_unread"] or "")
        text = (
            f"{c.id} long gate owed at {c.head[:7]}: its pass is "
            f"{across.carried_words(g['head'])}; take it back to run it (help local-gate)"
        )
        out.append(Due("gate", c.id, text))
    return out


def _top_owes(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> bool:
    """A part's top of the stack owes its run: no stack ask until it has run."""
    tops = {c.id for c in part_tops(d)} if d.mode == "stack" else set()
    return any(x.unit in tops for x in owed_runs(repo, d, events))


def _judges(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """Each CR handed back ready with no ask since; in a stack batch the chain as one item. A CR
    held from its merge is not proposed; once freed, it is proposed again. A CR that owes a long
    gate run gets that item instead."""
    in_chain = {c.id for c in chain(d)}
    owed = owed_runs(repo, d, events)
    skipped = in_chain | {x.unit for x in owed}
    out = []
    for c in sorted(d.crs, key=lambda c: c.order):
        if c.status != "ready" or c.id in skipped or not _free(d, c):
            continue
        if not _asked(d, ("cr", c.id), freed_since(d, events, [c])):
            word = (ready_word(d, c, repo) or PR_IN_DRAFT).replace(" ", "-").lower()
            said = word + no_pr.qualifier(c)  # `findings-ready, NOT VERIFIED` when that is so
            text = f'{c.id} handed back {said}, no ask yet (`asks "{word} {c.id} …"`)'
            out.append(Due("judge", c.id, text))
    return out + owed + stack_judges(repo, d, events)


def one_item(d: BatchRecord, c: CrEntry) -> Due:
    """The ask of the one ready CR before the first stack: a one-PR stack ask when other CRs of
    the chain have PRs, else its own `ready-to-merge`."""
    if shape_blockers(d, c.id):
        text = (
            f"{c.id} ready to merge, no stack yet, no ask yet "
            f'(`asks "{STACK_READINESS} {c.id} {c.shown_pr()}"`)'
        )
        return Due("judge", "stack", text)
    text = f'{c.id} handed back ready-to-merge, no ask yet (`asks "ready-to-merge {c.id} …"`)'
    return Due("judge", c.id, text)


def _one_ready(
    repo: Repo, d: BatchRecord, events: list[EventRecord], pieces: list[CrEntry]
) -> list[Due]:
    """The one ready CR before the first stack (`stack_upkeep.single_owed`), asked at once: as a
    one-PR stack ask when other CRs of the chain have PRs, else as its own `ready-to-merge`. It
    replaces the complete stack's item when that names only it."""
    c = single_owed(repo, d, events)
    if c is None or (pieces and [x.id for x in pieces] != [c.id]):
        return []
    return [one_item(d, c)]


def final_judges(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """`final`: no stack ask until the predicate holds (`stack_final`), then the one ask while the
    mergeable part holds a CR no ask has named: the one ready CR as `continuous-stack` words it,
    else the stack's, each with the PRs for after a publication and the CRs left out."""
    r = reading(repo, d, events)
    if not r.due or _top_owes(repo, d, events):
        return []
    lone = single(repo, d)
    if lone is not None and [x.id for x in r.part] == [lone.id]:
        item = one_item(d, lone)
    else:
        text = (
            f"{', '.join(c.id for c in r.part)} handed back {STACK_READINESS}, no ask yet "
            f'(`asks "{STACK_READINESS} …"`)'
        )
        item = Due("judge", "stack", text)
    return [item._replace(text="; ".join([item.text, *clauses(events, r)]))]


def final_due(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> Final | None:
    """The reading of a `final` batch whose one ask is due, else None."""
    r = reading(repo, d, events) if is_final(d) else None
    return r if r is not None and r.due else None


def stack_judges(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """The ready part of the stack with no ask yet, as `next` and `status` word it: the one ready
    CR before the first stack, the complete stack, the grown mergeable part; one item, never two.
    Under `final`: the one ask, once the predicate holds."""
    if is_final(d):
        return final_judges(repo, d, events)
    if _top_owes(repo, d, events):
        return []
    pieces = _stack_pieces(d)
    drafts = {c for _, ids in done_releases(d, events) for c in ids}
    asks = pieces and not drafts & {c.id for c in pieces}  # the held PRs turn ready first
    out = _one_ready(repo, d, events, pieces)
    lone = single(repo, d)
    if lone is not None and [x.id for x in pieces] == [lone.id]:
        asks = False  # its own item above, asked or not
    if asks and not _asked(d, ("stack", ""), freed_since(d, events, pieces)):
        text = (
            f"{', '.join(c.id for c in pieces)} handed back {STACK_READINESS}, no ask yet "
            f'(`asks "{STACK_READINESS} …"`)'
        )
        out.append(Due("judge", "stack", text))
    return out + _grown(repo, d, bool(out))


def _grown(repo: Repo, d: BatchRecord, asked: bool) -> list[Due]:
    """The stack whose mergeable part grew since the stack's last ask (`stack_upkeep.grown`), no
    stack driver recorded; none beside the complete stack's item (`asked`): one item, not two."""
    if asked or d.stack_agent or not grown(repo, d, d.asks):
        return []
    part = mergeable(repo, d)
    text = (
        f"stack mergeable up to {part[-1].id} ({len(part)} PRs), no ask yet for it "
        f'(`asks "{STACK_READINESS} …"`)'
    )
    return [Due("judge", "stack", text)]


def _orders(d: BatchRecord) -> list[Due]:
    out = []
    for o in d.orders:
        if o.done:
            continue
        done = f"`order done {o.id} --epoch <n>`"
        how = f"the CLI applied it; {done}" if o.applied else f"pending; do your part, then {done}"
        pause = handover_words.pause_text(d, o.id) if o.kind == "handover" else None
        out.append(Due("order", o.id, pause or f"order {order_words(o)}: {how}"))
    return out


def _repairs(d: BatchRecord) -> list[Due]:
    """Each repair ask with no answer after its wait: the Foreman's own add."""
    out = []
    for folder, ask in repair.unanswered(d):
        text = (
            f"{ask.id} has had no answer for {repair.WAIT_MINUTES} minutes: `order add --note "
            f"{folder} --repair --asked {ask.id} --epoch <n>`, take it in the first free slot, "
            "then tell the user (`help repair-cr`)"
        )
        out.append(Due("repair", ask.id, text))
    return out


def _restacks(d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """The restacks owed: after a merge under them, after `order after` moved them across a
    release, and to take the changes of a release that left or was abandoned out of them."""
    owed, by = restacks(d, events)
    lines = restack_line(d, by, owed) + moved_restacks(d, events)
    found = [Due("restack", "stack", x) for x in lines]
    ranks = [c.id for c in ranked(d.crs)]
    found += [Due("restack", unit, text) for unit, text in marked_restacks(d, ranks)]
    for release, ids in done_restacks(d, events):
        how = (
            f"send the stack driver {d.stack_agent} the note"
            if d.stack_agent
            else "`take stack --epoch <n> --note`"
        )
        text = (
            f"release done: {release}: {how} `release done: {release}`; it turns "
            f"{', '.join(ids)} out of draft bottom up (`stack --out-of-draft`)"
        )
        found.append(Due("restack", "stack", text))
    return found


def _reclaims(repo: Repo, d: BatchRecord) -> list[Due]:
    units: list[tuple[str, Lease | None]] = [
        (c.id, c.lease)
        for c in sorted(d.crs, key=lambda c: c.order)
        if c.status == "working" and not no_pr.is_study(c)  # `take` refuses it: no `--reclaim`
    ]
    if d.stack_agent:
        units.append(("stack", d.stack_lease))
    units += [(o.id, o.lease) for o in qa_open(d)]
    out = []
    for unit, lease in units:
        if lease is None or not (late := leases.not_confirmed(repo, unit, lease)):
            continue
        if text := _reclaim_text(repo, d, (unit, lease), late):
            out.append(Due("reclaim", unit, text))
    return out


def _reclaim_text(repo: Repo, d: BatchRecord, held: tuple[str, Lease], late: str) -> str | None:
    """What a lease not confirmed asks; none for a Driver elsewhere that said it waits."""
    unit, lease = held
    there = next((c for c in d.crs if c.id == unit and c.environment), None)
    if there is not None:
        return None if away.waiting(repo, d, there) else away.silent_item(repo, there)
    route = (
        lease_stack.STACK_RESTART if unit == "stack" else f"`{leases.reclaim_command(unit, lease)}`"
    )
    return f"{unit}: {late}; check with the host that its Driver ended, then {route}"


def _studies(d: BatchRecord) -> list[Due]:
    """Each study an earlier version recorded that is not ready: its way out."""
    return [
        Due("drop", c.id, no_pr.study_way_out(c))
        for c in sorted(d.crs, key=lambda c: c.order)
        if no_pr.recorded_study(c)
    ]


def due(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[Due]:
    """The steering session's due items, in order: a free slot to take (and the first stack), a
    CR handed back with no ask, an order not done, a repair ask with no answer, a restack owed, a
    lease not confirmed. The commands carry the batch's own `--epoch`."""
    found = [
        *_studies(d),
        *_takes(repo, d, events),
        *_judges(repo, d, events),
        *_orders(d),
        *_repairs(d),
        *_restacks(d, events),
    ]
    found += _reclaims(repo, d)
    epoch = f"--epoch {d.foreman_epoch}"
    return [x._replace(text=x.text.replace("--epoch <n>", epoch)) for x in found]
