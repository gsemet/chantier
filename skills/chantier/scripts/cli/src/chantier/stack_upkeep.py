"""A stack batch keeps its stack up to date as CRs turn ready: the step line that `judge`, `next
--epoch` and `status` print (a `take stack` due, or a note to the running stack driver), a stack
overdue, the stack's state and whether its mergeable part grew since the stack's last ask. Read
from the record, the events and the clock only: no forge, no git."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import timedelta

from chantier.core import clock
from chantier.core.records import AskRecord, BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.rails_release import readiness_key
from chantier.stack_read import mergeable, names, ready_at
from chantier.stack_words import READY_TO_MERGE, pr_base_of, ready_word
from chantier.stacks import chain, forming, needed, stack_due, standing
from chantier.status.release_due import freed_since

OVERDUE_MIN = 30  # minutes a due `take stack` waits before `status` calls the stack overdue
IDLE_MIN = 20  # minutes a slot stands free with a CR takeable before the watcher calls it idle
TAKE_STACK = "`take stack --epoch <n>`"


def _named(crs: Sequence[CrEntry]) -> str:
    """`CR-1, CR-2 (<PR>, <PR>)`: the CRs and their PRs, in the order given."""
    prs = ", ".join(x.shown_pr() or "no PR" for x in crs)
    return f"{', '.join(x.id for x in crs)} ({prs})"


def take_stack_words(due: Sequence[CrEntry]) -> str:
    """The words of a due `take stack`, as `status` (after `stack: `), `next` and `judge` print
    them, naming each CR's PR."""
    return (
        f"take stack now: {_named(due)} ready with a PR, not stacked yet ({TAKE_STACK}); "
        "it holds no slot: start it now, even with every slot held"
    )


def _took_at(events: list[EventRecord]) -> str | None:
    """The time of the latest `take stack` (the `take` event with no CR), else None."""
    found = [e.t for e in events if e.kind == "take" and e.cr is None]
    return found[-1] if found else None


def _cleared_at(events: list[EventRecord]) -> str | None:
    """The time the last stack driver was cleared (`agents set stack -`), else None."""
    found = [e.t for e in events if e.kind == "agent" and e.cr == "stack" and e.agent is None]
    return found[-1] if found else None


def _waited(d: BatchRecord, cr: str) -> set[str]:
    """The CR and every CR it waits for, directly or not (`after`)."""
    after = {x.id: x.after for x in d.crs}
    found: set[str] = set()
    todo = [cr]
    while todo:
        if (i := todo.pop()) not in found:
            found.add(i)
            todo += after.get(i, [])
    return found


def _not_formed(
    d: BatchRecord, events: list[EventRecord], due: Sequence[CrEntry]
) -> tuple[str, str | None] | None:
    """The stack did not form: the latest `take stack` came, its driver has since been cleared
    and every due CR is one it could have placed (due at its take: the take event's `crs`) and did
    not. That take's time, then the time of the first thing new since (a ready hand-back, a `ship`
    of a CR it left, a CR that has joined the due ones), None while there is none. A due CR it did
    not leave has joined: not due at the take, or placed by it and due again. None when this is not
    the case, or when no event tells when a CR joined: the overdue rule then stands alone."""
    takes = [i for i, e in enumerate(events) if e.kind == "take" and e.cr is None]
    if not takes:
        return None
    took = takes[-1]
    could, since = events[took].crs, events[took + 1 :]
    if could is None or _cleared_at(since) is None:
        return None
    ids = {x.id for x in due}
    left = ids & set(could) - {i for e in since if e.kind == "stack-order" for i in e.crs}
    new = [
        e.t
        for e in since
        if (e.kind == "handback" and e.result == "ready" and e.cr in ids)
        or (e.kind == "ship" and e.cr in left)
    ]
    # A CR first ready after the take counts by its hand-back, above; any other that joined, by
    # the latest event on it or on a CR it waits for (an `unhold`, a dependency's end).
    for x in ids - left:
        if ready_at(events[:took], x):
            waited = _waited(d, x)
            new += [e.t for e in since if e.cr in waited][-1:]
    if ids - left and not new:
        return None
    return events[took].t, min(new, default=None)


def not_formed_words(crs: Sequence[CrEntry], took: str) -> str:
    """`stack not formed: …`, `status`'s line in place of the overdue one (local time)."""
    return (
        f"stack not formed: {_named(crs)} left unplaced by the stack driver taken at "
        f"{clock.local_hhmm(took)}; read its hand-back"
    )


def unnoted(d: BatchRecord, events: list[EventRecord]) -> list[CrEntry]:
    """The CRs the running stack driver has not been told of, in `chain` order: with a driver
    recorded in a running stack batch, each CR of `forming` not stacked yet whose latest ready
    hand-back came after the driver's `take` (one ready at or before it is in its brief). The
    Foreman's notes are not recorded: a CR stays named until `stack` places it."""
    if d.mode != "stack" or d.status != "running" or not d.stack_agent:
        return []
    took = _took_at(events) or ""
    return [x for x in forming(d) if not x.stacked and (ready_at(events, x.id) or "") > took]


def step_lines(d: BatchRecord, events: list[EventRecord]) -> list[str]:
    """The stack's one step, when there is something to do: a `take stack` due (no stack driver
    recorded), else a note to the running stack driver for the CRs it has not been told of;
    [] otherwise."""
    if due := stack_due(d):
        return [take_stack_words(due)]
    if notes := unnoted(d, events):
        ids = ", ".join(x.id for x in notes)
        return [
            f"note to the stack driver {d.stack_agent}: {_named(notes)} ready with a PR, not "
            f"stacked yet; send it the note `ready: {ids}` (`help stack-joins`)"
        ]
    return []


def overdue(
    d: BatchRecord, events: list[EventRecord], now: str
) -> tuple[list[CrEntry], str] | None:
    """The due CRs and the time the stack fell due, once `OVERDUE_MIN` minutes have passed since,
    else None. It fell due at the later of the ready hand-back of the CR that completed `needed`
    (the due CRs taken in the order they were handed back) and the last stack driver's clearing.
    A driver recorded is never overdue (`stack_due` is empty), and a stack that driver did not
    form (`_not_formed`) counts again only from the first thing new since its take."""
    due = stack_due(d)
    if not due:
        return None
    times = sorted(ready_at(events, x.id) or "" for x in due)
    since = max(times[needed(d) - 1], _cleared_at(events) or "")
    if left := _not_formed(d, events, due):
        if left[1] is None:
            return None
        since = max(since, left[1])
    if not since:
        return None
    late = clock.parse(now) - clock.parse(since) >= timedelta(minutes=OVERDUE_MIN)
    return (due, since) if late else None


def stopped(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> bool:
    """Something keeps a free slot unfilled on purpose: the surface holds the project back, the
    batch's budget is spent, or a CR's release amount is. The watcher times `IDLE_MIN` again from
    the moment it sees this gone."""
    from chantier.core import surface_words  # noqa: PLC0415 - it imports the status words
    from chantier.core.releases import over_amount  # noqa: PLC0415
    from chantier.rails import over_budget  # noqa: PLC0415

    if over_budget(d) or surface_words.take_held_back(repo, d, events):
        return True
    return any(over_amount(d, c) for c in d.crs if c.status in {"queued", "blocked"})


def idle(  # noqa: PLR0913, PLR0917 - what the watcher saw, named at the call
    repo: Repo,
    d: BatchRecord,
    events: list[EventRecord],
    now: str,
    gone_at: str | None = None,
    freed_at: Mapping[str, str] | None = None,
) -> tuple[list[str], str] | None:
    """The takeable CRs and the time the slot began standing idle, once `IDLE_MIN` minutes have
    passed since, else None. Idle: the batch runs, a slot is free, a CR is takeable
    (`words.takeable`) and nothing `stopped` keeps it. It began where the events' replay
    (`core/idle_slots`) says (the last event's time when the replay finds none), and no earlier
    than `gone_at`, when a stop was seen gone. `freed_at`: the CRs whose awaited environment has
    a free slot, each with the time the watcher first saw it. The replay counts no waiting CR, so
    with only these takeable the slot stands idle from the earliest of those times."""
    from chantier.core import idle_slots, surface_inputs  # noqa: PLC0415
    from chantier.rails import slot_free  # noqa: PLC0415
    from chantier.status.words import takeable  # noqa: PLC0415

    if d.status != "running" or not slot_free(d) or stopped(repo, d, events):
        return None
    freed_at = freed_at or {}
    found = takeable(d, events, freed_at)
    if not found:
        return None
    given = surface_inputs.for_batch(repo, d)
    episode = idle_slots.open_since(idle_slots.episodes(d, events, given, now), now)
    if episode:
        since = episode.start
    elif all(x.cr in freed_at for x in found):
        since = min(freed_at[x.cr] for x in found)
    else:
        since = events[-1].t if events else now
    since = max(since, gone_at or "")
    if clock.parse(now) - clock.parse(since) < timedelta(minutes=IDLE_MIN):
        return None
    return [x.cr for x in found], since


def idle_words(crs: Sequence[str], since: str) -> str:
    """`slot idle since <HH:MM>: <crs> takeable` (local time), the line's words."""
    return f"slot idle since {clock.local_hhmm(since)}: {', '.join(crs)} takeable"


def overdue_words(crs: Sequence[CrEntry], since: str) -> str:
    """`stack overdue: <crs> (<PRs>) ready since <HH:MM>` (local time): the same words for
    `status` and the Chief of Staff's watcher."""
    return f"stack overdue: {_named(crs)} ready since {clock.local_hhmm(since)}"


def state_line(repo: Repo, d: BatchRecord, events: list[EventRecord] | None = None) -> list[str]:
    """The `status` line of a stack that stands, read from the record (not the forge): its
    mergeable part and the PR to merge (the part's top), and the CRs to come; [] with none. Under
    `final` it names no PR to merge while the one ask is not due and the part holds a CR no ask has
    named, and adds the PRs that wait for a release to be published."""
    if not standing(d):
        return []
    order = chain(d)
    prs = [x for x in order if x.pr]
    part = mergeable(repo, d)
    told = "(the record's; `forge-stack show` reads the forge)"
    if not part:
        return [f"stack: {len(prs)} PRs stand, none mergeable yet {told}"]
    top = part[-1]
    rest = ", ".join(x.id for x in order[len(part) :]) or "none"
    from chantier.stack_final import reading  # noqa: PLC0415 - it imports this module
    from chantier.stack_words import is_final  # noqa: PLC0415 - it imports this module

    if is_final(d) and not (r := reading(repo, d, events or [])).holds and r.unnamed:
        return [
            f"stack: {len(part)} of {len(prs)} PRs mergeable, held until the stack's one ask "
            f"(delivery final: `help stack-final`); to come: {rest} {told}"
        ]
    return [
        f"stack: {len(part)} of {len(prs)} PRs mergeable: merge {top.id} {top.shown_pr()} (the "
        f"top of the mergeable part); to come: {rest} {told}"
    ]


def single(repo: Repo, d: BatchRecord) -> CrEntry | None:
    """The one ready CR of a stack batch before its first stack, asked at once (`continuous-stack`):
    no stack stands, no stack driver is recorded, no `take stack` is due, and exactly one CR of
    `chain` reads ready to merge, its PR based on the default branch. Asks not read."""
    if d.mode != "stack" or d.stack_agent or standing(d) or stack_due(d):
        return None
    ready = [x for x in chain(d) if ready_word(d, x, repo) == READY_TO_MERGE]
    if len(ready) != 1 or pr_base_of(d, ready[0], repo) != repo.config["default_branch"]:
        return None
    return ready[0]


def single_owed(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> CrEntry | None:
    """`single`, when no ask sent since the CR last became askable names it."""
    c = single(repo, d)
    if c is None:
        return None
    ids = [x.id for x in d.crs]
    since = freed_since(d, events, [c])
    named = any(
        a.sent is not None and a.sent >= since and c.id in names(a.text, ids) for a in d.asks
    )
    return None if named else c


def grown(repo: Repo, d: BatchRecord, asks: list[AskRecord]) -> bool:
    """The mergeable part holds a CR that the latest stack's ask (read or not) did not name in
    its `<cr>=<link>` pairs or short form, or no stack's ask was sent: growth only. A shrink, a
    changed top after a restack and a merge of the stack's PRs are not growth. No stack standing,
    no growth: the one ready CR of `single` has its own ask."""
    part = mergeable(repo, d) if standing(d) else []
    if not part:
        return False
    ids = [c.id for c in d.crs]
    stack_asks = [a for a in asks if a.sent and readiness_key(a.text, ids) == ("stack", "")]
    named = names(stack_asks[-1].text, ids) if stack_asks else set()
    return any(x.id not in named for x in part)


def status_lines(repo: Repo, d: BatchRecord, events: list[EventRecord], now: str) -> list[str]:
    """`status`'s stack lines: the step (`stack: …`), the stack overdue or not formed, then the
    state."""
    out = [f"stack: {x}" for x in step_lines(d, events)]
    if late := overdue(d, events, now):
        out.append(overdue_words(*late))
    due = stack_due(d)
    if due and (left := _not_formed(d, events, due)) and left[1] is None:
        out.append(not_formed_words(due, left[0]))
    out += state_line(repo, d, events)
    from chantier.stack_final import after_line, reading  # noqa: PLC0415 - as above
    from chantier.stack_words import is_final  # noqa: PLC0415 - as above

    return out + (after_line(reading(repo, d, events)) if is_final(d) else [])
