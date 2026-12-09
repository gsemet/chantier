"""A stack batch keeps its stack up to date as CRs turn ready: the step line that `judge`, `next
--epoch` and `status` print (a `take stack` due, or a note to the running stack driver), a stack
overdue, the stack's state and whether its mergeable part grew since the stack's last ask. Read
from the record, the events and the clock only: no forge, no git."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import timedelta
from itertools import takewhile

from chantier.core import clock
from chantier.core.ids import normalize_cr
from chantier.core.records import AskRecord, BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.rails_release import STACK_READINESS, readiness_key
from chantier.stack_words import READY_TO_MERGE, pr_base_of, ready_word
from chantier.stacks import chain, forming, needed, stack_due, standing
from chantier.status.release_due import freed_since

OVERDUE_MIN = 30  # minutes a due `take stack` waits before `status` calls the stack overdue
TAKE_STACK = "`take stack --epoch <n>`"
_PAIR = re.compile(r"(?:^|\s)([^\s=]+)=\S")


def _named(crs: Sequence[CrEntry]) -> str:
    """`CR-1, CR-2 (<PR>, <PR>)`: the CRs and their PRs, in the order given."""
    prs = ", ".join(x.shown_pr() or "no PR" for x in crs)
    return f"{', '.join(x.id for x in crs)} ({prs})"


def take_stack_words(due: Sequence[CrEntry]) -> str:
    """The words of a due `take stack`, as `status` (after `stack: `), `next` and `judge` print
    them, naming each CR's PR."""
    return f"take stack now: {_named(due)} ready with a PR, not stacked yet ({TAKE_STACK})"


def _ready_at(events: list[EventRecord], cr: str) -> str | None:
    """The time of the CR's latest ready hand-back, else None."""
    found = [e.t for e in events if e.kind == "handback" and e.cr == cr and e.result == "ready"]
    return found[-1] if found else None


def _took_at(events: list[EventRecord]) -> str | None:
    """The time of the latest `take stack` (the `take` event with no CR), else None."""
    found = [e.t for e in events if e.kind == "take" and e.cr is None]
    return found[-1] if found else None


def _cleared_at(events: list[EventRecord]) -> str | None:
    """The time the last stack driver was cleared (`agents set stack -`), else None."""
    found = [e.t for e in events if e.kind == "agent" and e.cr == "stack" and e.agent is None]
    return found[-1] if found else None


def unnoted(d: BatchRecord, events: list[EventRecord]) -> list[CrEntry]:
    """The CRs the running stack driver has not been told of, in `chain` order: with a driver
    recorded in a running stack batch, each CR of `forming` not stacked yet whose latest ready
    hand-back came after the driver's `take` (one ready at or before it is in its brief). The
    Foreman's notes are not recorded: a CR stays named until `stack` places it."""
    if d.mode != "stack" or d.status != "running" or not d.stack_agent:
        return []
    took = _took_at(events) or ""
    return [x for x in forming(d) if not x.stacked and (_ready_at(events, x.id) or "") > took]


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
    A driver recorded is never overdue (`stack_due` is empty)."""
    due = stack_due(d)
    if not due:
        return None
    times = sorted(_ready_at(events, x.id) or "" for x in due)
    since = max(times[needed(d) - 1], _cleared_at(events) or "")
    if not since:
        return None
    late = clock.parse(now) - clock.parse(since) >= timedelta(minutes=OVERDUE_MIN)
    return (due, since) if late else None


def overdue_words(crs: Sequence[CrEntry], since: str) -> str:
    """`stack overdue: <crs> (<PRs>) ready since <HH:MM>` (local time): the same words for
    `status` and the Chief of Staff's watcher."""
    return f"stack overdue: {_named(crs)} ready since {clock.local_hhmm(since)}"


def mergeable(repo: Repo, d: BatchRecord) -> list[CrEntry]:
    """The longest prefix of `chain` whose CRs all read `ready to merge`, from the record."""
    return list(takewhile(lambda x: ready_word(d, x, repo) == READY_TO_MERGE, chain(d)))


def state_line(repo: Repo, d: BatchRecord) -> list[str]:
    """The `status` line of a stack that stands, read from the record (not the forge): its
    mergeable part and the PR to merge (the part's top), and the CRs to come; [] with none."""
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
    return [
        f"stack: {len(part)} of {len(prs)} PRs mergeable: merge {top.id} {top.shown_pr()} (the "
        f"top of the mergeable part); to come: {rest} {told}"
    ]


def names(text: str, ids: list[str]) -> set[str]:
    """The CRs an ask names: those of its `<cr>=<link>` pairs, the one after `stack-ready-to-merge`
    (the short form) and the one after `ready-to-merge`, when it is a CR of the batch. The `merge
    <cr> <link>` words of a full stack ask name nothing of their own."""
    found = set(_PAIR.findall(text))
    words = text.split()
    cr = normalize_cr(words[1]) if len(words) > 1 else ""
    if words[:1] and words[0] in (STACK_READINESS, "ready-to-merge") and cr in ids:
        found.add(cr)
    return found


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
    """`status`'s stack lines: the step (`stack: …`), the stack overdue, then the state."""
    out = [f"stack: {x}" for x in step_lines(d, events)]
    if late := overdue(d, events, now):
        out.append(overdue_words(*late))
    return out + state_line(repo, d)
