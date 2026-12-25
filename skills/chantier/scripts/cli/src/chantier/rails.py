"""The refusals: what a command checks before it changes the record."""

from __future__ import annotations

from typing import Any

from chantier.core import ended
from chantier.core.ended import ABANDONED
from chantier.core.errors import EXIT_BUDGET, EXIT_PRECONDITION, ChantierError
from chantier.core.no_pr import holds_no_place, in_no_chain
from chantier.core.records import (
    LIVE,
    BatchRecord,
    CrEntry,
    OrderRecord,
    round_limit,
)
from chantier.core.releases import (
    fix_apart,
    is_change,
    marked,
    merged_release,
    over_amount,
    ranked,
)
from chantier.core.repo import Repo

ENDED = ended.ENDED


def check_no_open_batch(repo: Repo) -> None:
    """One batch at a time, running or paused until `close`: new work joins it by `order add`."""
    ids = repo.batch_ids()
    if ids:
        raise ChantierError(
            f"{ids[0]} is not closed (a paused batch stays until `close`): "
            "`order add` joins new work to it",
            EXIT_PRECONDITION,
        )


def live(d: BatchRecord) -> list[CrEntry]:
    return [c for c in d.crs if c.status in LIVE]


def qa_open(d: BatchRecord) -> list[OrderRecord]:
    """The QA orders not done: each is a QA driver, and holds a slot from the order on."""
    return [o for o in d.orders if o.kind == "qa" and not o.done]


def held(d: BatchRecord) -> list[str]:
    """What holds a slot: a CR in `working` and an open QA order, never a ready or blocked CR."""
    return [x.id + " working" for x in live(d)] + [f"{o.id} qa" for o in qa_open(d)]


def slot_free(d: BatchRecord) -> bool:
    """A slot is free by the rule `take` applies."""
    return len(held(d)) < d.slots


def check_slot(d: BatchRecord, what: str) -> None:
    if not slot_free(d):
        raise ChantierError(
            f"no free slot for {what}: {len(held(d))} of {d.slots} held "
            f"({', '.join(held(d)) or 'slots 0'}); it waits for a hand-back, "
            "or for an `order slots` from the Chief of Staff"
        )


def is_release(c: CrEntry) -> bool:
    return c.kind == "release"


def alone(crs: list[CrEntry], c: CrEntry) -> bool:
    """A release alone in its batch: no other CR but fixes was ever in it, whatever its state."""
    return not any(x.id != c.id and x.kind != "fix" for x in crs)


def is_held(c: CrEntry) -> bool:
    """A CR held out of the stack (`order hold`): open and carrying the hold's order id. A CR
    merged or cancelled with a stale `held` reads as not held."""
    return bool(c.held) and c.status not in ENDED


def is_parked(c: CrEntry) -> bool:
    """A CR the Foreman parked (`park`): open and carrying the time it was parked."""
    return bool(c.parked) and c.status not in ENDED


def apart(c: CrEntry) -> bool:
    """Held or parked: the CR stands outside the stack and the series order."""
    return is_held(c) or is_parked(c)


def _open_owner(crs: list[CrEntry], c: CrEntry) -> CrEntry | None:
    """The open CR whose branch `c.start_on` names, other than `c`, and that holds a place (not
    handed back with no PR)."""
    if not c.start_on:
        return None
    return next(
        (
            x
            for x in crs
            if x.branch == c.start_on
            and x.id != c.id
            and x.status not in ENDED
            and not holds_no_place(x)
            and not in_no_chain(x)
        ),
        None,
    )


def candidates(crs: list[CrEntry], c: CrEntry, mode: str | None) -> list[CrEntry]:
    """A dependent's candidates, in this order: in a series batch the open CR whose branch its
    `start_on` names (once it left `queued`), then its open `after` CRs in the order of `after`;
    none `in_no_chain` (a study or pruning CR not placed)."""
    found = {x.id: x for x in crs}
    out: list[CrEntry] = []
    if mode == "series" and c.status != "queued" and (owner := _open_owner(crs, c)):
        out.append(owner)
    after = [found[i] for i in c.after if i in found]
    out += [x for x in after if x.status not in ENDED and not in_no_chain(x)]
    return out


def out_of_order(crs: list[CrEntry], c: CrEntry, mode: str | None) -> bool:
    """Apart (held or parked), or a dependent: an open CR with a candidate that is out of order
    (an `after` CR, or in a series the CR it started on). Computed on each call, never stored."""
    if c.status in ENDED:
        return False
    if apart(c):
        return True
    return any(out_of_order(crs, x, mode) for x in candidates(crs, c, mode))


def apart_owner(crs: list[CrEntry], c: CrEntry, mode: str | None) -> CrEntry:
    """For an apart CR itself; for a dependent, the apart owner of the last out-of-order CR among
    its candidates (the base rule's candidate), recursively."""
    if apart(c):
        return c
    base = base_owner(crs, c, mode)
    return apart_owner(crs, base, mode) if base is not None else c


def base_owner(crs: list[CrEntry], c: CrEntry, mode: str | None) -> CrEntry | None:
    """The last out-of-order CR among a dependent's candidates: the one its base is the branch
    of. None for a CR that is not a dependent."""
    if c.status in ENDED or apart(c):
        return None
    ordered = [x for x in candidates(crs, c, mode) if out_of_order(crs, x, mode)]
    return ordered[-1] if ordered else None


def series_predecessor(crs: list[CrEntry], c: CrEntry) -> CrEntry | None:
    """In a series, the nearest CR below `c` in the order (`releases.ranked`), a release
    included, that is no fix of a release that stays, no study, not cancelled or abandoned, not
    out of order and not handed back with no PR (it holds no place); a merged one counts, it is
    met. None
    for a release (its waits say what is under it), for such a fix and for a study (no place in
    the order)."""
    if not is_change(crs, c) or in_no_chain(c):
        return None
    order = ranked(crs)
    ids = [x.id for x in order]
    below = order[: ids.index(c.id)] if c.id in ids else []
    return next(
        (
            x
            for x in reversed(below)
            if not fix_apart(crs, x)
            and x.status not in {"cancelled", ABANDONED}
            and not holds_no_place(x)
            and not in_no_chain(x)
            and not out_of_order(crs, x, "series")
        ),
        None,
    )


def _unmet_word(c: CrEntry) -> str:
    """What `waits_for` says of an unmet CR: `parked`, `held`, the release whose changes it
    carries, else its status."""
    if is_parked(c):
        return "parked"
    if is_held(c):
        return "held"
    if marks := marked(c):
        return f"carries {', '.join(marks)}'s changes"
    return c.status


def _met(waiter: CrEntry, c: CrEntry, mode: str | None) -> bool:
    """`waiter`'s wait for `c` is over (see `waits_for`)."""
    if is_release(waiter) and is_release(c):
        return c.status in ENDED
    if marked(c):
        return False
    if is_release(waiter):
        return c.status in ENDED or (mode in {"stack", "series"} and c.status == "ready")
    return c.status in {"ready", "merged", ended.DONE} or merged_release(c)


def waits_for(crs: list[CrEntry], c: CrEntry, mode: str | None = "parallel") -> list[str]:
    """The CRs not yet met: those of `after`, then, in a series, the predecessor. For a CR, met
    is ready, merged or done, or a release whose PR is merged (a cancelled one stays unmet); for a
    release, ready or ended in an ordered batch (stack or series: it is prepared on top of
    them), ended in a parallel one (no branch holds all the work until they are merged), and an
    earlier release only once it ended, in every mode. A CR that carries the changes of a CR that
    left or a release that was abandoned is met for neither. A parked CR reads `<id> parked` and a
    held one `<id> held`."""
    found = {x.id: x for x in crs}
    ids = list(c.after)
    pred = series_predecessor(crs, c) if mode == "series" else None
    if pred and pred.id not in ids:
        ids.append(pred.id)
    return [
        f"{i} {_unmet_word(found[i])}" for i in ids if i in found and not _met(c, found[i], mode)
    ]


def waits_all(crs: list[CrEntry], c: CrEntry, mode: str | None = "parallel") -> list[str]:
    """What a queued CR waits for, as `status` shows it: its `after`, then a release's fixes
    not ended."""
    status = {x.id: x.status for x in crs}
    return waits_for(crs, c, mode) + [f"{i} {status[i]}" for i in pending_fixes(crs, c)]


def unmet(d: BatchRecord, c: CrEntry) -> list[str]:
    return waits_for(d.crs, c, d.mode)


def over_budget(d: BatchRecord) -> bool:
    budget = d.budget_usd
    if not budget:
        return False
    return (d.spent_usd or 0) >= budget  # the priced part; no spend seen yet: 0


def spent_text(d: BatchRecord) -> str:
    """The spend as shown to a reader: `unknown` until a priced refresh, never a false $0.00, and
    `at least` while calls of a model with no price are left out of it."""
    spent = d.spent_usd
    if spent is None:
        return "none yet" if not d.crs else "unknown"
    return f"{'at least ' if d.unpriced else ''}${spent:.2f}"


def usd_text(amount: float, unpriced: dict[str, Any] | None, places: int = 2) -> str:
    """A priced amount; `at least` while calls of a model with no price are left out of it."""
    return f"{'at least ' if unpriced else ''}${amount:.{places}f}"


UNKNOWN_PART = "unknown: "  # an `unpriced` key that is a part not read (T3 Code), not a model
SENT_PART = "figures: "  # a key of figures a machine sent (a floor): `<machine>, figures of HH:MM`
NO_FIGURES = f"{UNKNOWN_PART}a Driver's thread: no figures from "  # then the machine's name
NOT_MODELS = (UNKNOWN_PART, SENT_PART)


def not_priced(unpriced: dict[str, Any]) -> str:
    """`3 calls of <model> not priced`, one `N calls of <model>` per model; a part that could not
    be read at all (an `unknown: <who>: <cause>` key) is named as it is, with no count, and the
    time of a machine's figures (`Mac, figures of 14:32`) comes first."""
    models = {m: n for m, n in unpriced.items() if not m.startswith(NOT_MODELS)}
    parts = [", ".join(f"{n} calls of {m}" for m, n in models.items()) + " not priced"] * bool(
        models
    )
    sent = [m.removeprefix(SENT_PART) for m in unpriced if m.startswith(SENT_PART)]
    return "; ".join(sent + parts + [m for m in unpriced if m.startswith(UNKNOWN_PART)])


def unknown_only(un: dict[str, Any]) -> bool:
    """Only parts that could not be read, no call of a model left unpriced."""
    return bool(un) and all(m.startswith(NOT_MODELS) for m in un)


def group_usd(group: list[Any]) -> float | None:
    """A CR's dollars from its `cost_groups` entry (calls, dollars, not priced...); None
    (unknown, never $0.00) when none of its agents could be read."""
    return None if not group[0] and unknown_only(group[2]) else round(group[1], 4)


def all_merged(d: BatchRecord) -> bool:
    return all(c.status in ENDED for c in d.crs)


def check_budget(d: BatchRecord) -> None:
    """No Driver of any kind starts, and no Driver starts a new round, past the budget; the spend
    is the one the caller refreshed from the transcripts just before (`refresh_for_check`), or
    the last recorded one when they cannot be read. The gate, the verdict, the ship, the notes
    and the hand-back stay open, and so do the workers of a round already started."""
    if over_budget(d):
        raise ChantierError(
            f"budget spent: {spent_text(d)} of "
            f"${d.budget_usd}; only the user raises it (`order budget`)",
            EXIT_BUDGET,
        )


def check_amount(d: BatchRecord, c: CrEntry) -> None:
    """Past a release's own budget amount, no Driver starts or runs a round on it or its fixes,
    and none of them goes; the spend is the recorded cost of the release and of its fixes."""
    if over := over_amount(d, c):
        r, spent, amount = over
        raise ChantierError(
            f"budget spent: ${spent:.2f} of {r.id}'s ${amount:g} (the release and its fixes); "
            f'only the user raises it (`order grant {r.id} --note "budget=<usd>"`)',
            EXIT_BUDGET,
        )


def pending_fixes(crs: list[CrEntry], c: CrEntry) -> list[str]:
    """The fix CRs of a release that have not ended: the release waits for them."""
    return [x.id for x in crs if x.fix_for == c.id and x.status not in ENDED]


def check_take(d: BatchRecord, c: CrEntry, note: str | None) -> None:
    """A Driver starts only in a free slot, within the budget, on a CR with no agent recorded. It
    takes a queued CR, resumes a working one (`--note`: a restart keeps the slot and counts no
    round), or takes a ready or blocked one when the Foreman says why (`--note`): an answer,
    a change, a merged fix, a rebase, a red check."""
    if c.status not in {"queued", "working", "ready", "blocked"}:
        raise ChantierError(f"{c.id} is {c.status}: nothing for a Driver to do")
    if c.status in {"ready", "blocked"} and not note:
        raise ChantierError(
            f"{c.id} is {c.status}: a Driver takes it back only with "
            "`--note` saying why (an answer, a change, a rebase, a red check): "
            f'`take {c.id} --note "<why>" --epoch <n>`'
        )
    if c.status == "working" and not note:
        raise ChantierError(
            f"{c.id} is working: a new Driver resumes it only with `--note` "
            "saying why (resume: <cause>): "
            f'`take {c.id} --note "resume: <cause>" --epoch <n>`'
        )
    if c.agent:  # one Driver per CR: the recorded one must have ended first
        raise ChantierError(
            f"{c.id} still has an agent recorded ({c.agent}): "
            f"`agents set {c.id} - --epoch <n>` first, once it ended"
        )
    check_budget(d)
    check_amount(d, c)
    if is_release(c) and c.status != "working":
        _check_no_held(d, c)
    if c.status != "working":
        check_slot(d, c.id)
    # a release taken back (ready, blocked) waits again for the stack under it, e.g. after a
    # change of content
    if unmet(d, c) and (
        c.status == "queued" or (is_release(c) and c.status in {"ready", "blocked"})
    ):
        _refuse_unmet(d, c)
    if is_release(c):
        fixes = pending_fixes(d.crs, c)
        if fixes:
            raise ChantierError(
                f"{c.id} waits for {', '.join(fixes)}: a fix of the release "
                "must be merged or cancelled first"
            )


def _refuse_unmet(d: BatchRecord, c: CrEntry) -> None:
    """The refusal of a CR that waits: what it waits for, and when each is met."""
    waits = unmet(d, c)
    ends = "handed back ready or merged"
    if is_release(c):
        ends = ends if d.mode in {"stack", "series"} else "merged or cancelled"
        named = {x.split(" ")[0] for x in waits}
        if any(x.id in named and is_release(x) for x in d.crs):
            ends += "; an earlier release once it is released, dropped or abandoned"
    raise ChantierError(f"{c.id} waits for {', '.join(waits)}: it starts once each is {ends}")


def _check_no_held(d: BatchRecord, c: CrEntry) -> None:
    """No release starts while a CR it waits for is held, in any mode: only the user's
    `order unhold` or `order drop` lets it start."""
    held_crs = sorted((x for x in d.crs if is_held(x) and x.id in c.after), key=lambda x: x.order)
    if held_crs:
        names = ", ".join(f"{x.id} held (order {x.held})" for x in held_crs)
        raise ChantierError(
            f"{c.id} waits for {names}: only the user's `order unhold {held_crs[0].id}` or "
            f"`order drop {held_crs[0].id}` lets it start",
            EXIT_PRECONDITION,
        )


def check_round(d: BatchRecord, c: CrEntry) -> int:
    """A round is counted before its Coder starts; past the budget, or past the limit, only the
    user grants more. The budget is checked first: when both are spent, more rounds alone would
    not let the Driver go on."""
    check_budget(d)
    check_amount(d, c)
    limit = round_limit(d, c)
    if c.round >= limit:
        raise ChantierError(
            f"{c.id}: round limit {limit} reached; hand back blocked, only the "
            "user grants more (`order rounds`)",
            EXIT_BUDGET,
        )
    return limit
