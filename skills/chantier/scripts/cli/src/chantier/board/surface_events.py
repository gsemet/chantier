"""What the surface watch tells beside the four `needs_you` kinds: the end of a batch, a budget
exceeded and a new ask that needs the user. Each has a key, so an occurrence is told once. An ask
is marked `repeat` when another event of the line says it again, and `over` when nothing is left of
what it speaks of. The Board serves them in their own field of a project's line, never inside
`needs_you`."""

from __future__ import annotations

import re
from typing import Any

from chantier.board.surface_links import forge_page
from chantier.core import releases
from chantier.core.ended import ENDED
from chantier.core.ids import normalize_cr
from chantier.core.records import AskRecord, BatchRecord, EventRecord
from chantier.rails import over_budget
from chantier.rails_release import CR_READINESS
from chantier.stack_final import marked_not_due
from chantier.stack_read import names
from chantier.stack_words import STACK_READINESS

END, BUDGET, ASK = "end", "budget", "ask"
ENDED_BATCH = ("paused", "closed")
# The closed batches a line still names: a watch reads the Board at each change, so a batch closed
# between two reads is among the newest.
CLOSED_KEPT = 3
# The asks that only inform: no one has to answer them.
INFORMING = ("merged", "released", "started")
# The ask's first word and the `needs_you` kinds it repeats.
REPEATS = {
    "ready-to-merge": ("merge",),
    "stack-ready-to-merge": ("merge",),
    "blocked": ("blocked",),
    "question": ("question", "approval"),
}
# The words of the asks an event says too: none is news once every CR it speaks of has ended.
EVENT_WORDS = (*CR_READINESS, STACK_READINESS, "blocked", "question")
CR_WORD = re.compile(r"(?:cr-)?(\d+)(?:-\S*)?", re.I)


def _event(kind: str, key: str, batch: str, **facts: Any) -> dict[str, Any]:
    return {"kind": kind, "key": key, "batch": batch, **facts}


def _end(batch: str, crs: list[str], closed: bool = False) -> dict[str, Any]:
    """One key for a batch and its CRs, paused or closed: told at its pause, not at its close,
    and told again once it ends with other CRs."""
    return _event(END, f"{END}:{batch}:{','.join(sorted(crs))}", batch, closed=closed)


def _budgets(d: BatchRecord) -> list[dict[str, Any]]:
    out = []
    if over_budget(d):
        out.append(
            _event(
                BUDGET,
                f"{BUDGET}:{d.id}:{d.budget_usd}",
                d.id,
                amount=d.budget_usd,
                spent=d.spent_usd,
            )
        )
    for c in d.crs:
        if (found := releases.over_amount(d, c)) is None:
            continue
        release, spent, amount = found
        key = f"{BUDGET}:{d.id}:{release.id}:{amount}"
        if key not in [e["key"] for e in out]:
            out.append(_event(BUDGET, key, d.id, cr=release.id, amount=amount, spent=spent))
    return out


def _named(word: str) -> str | None:
    """`CR-12` when `word` names a CR (`12`, `CR-12`, `12-its-slug`)."""
    match = CR_WORD.fullmatch(word.rstrip(":,"))
    return normalize_cr(match.group(1)) if match else None


def informing(text: str) -> bool:
    words = text.split()
    return bool(words) and (words[0] in INFORMING or words[1:3] == ["waits", "for"])


def _moved(events: list[EventRecord], cr: str, since: str | None) -> bool:
    """Whether the CR was taken, handed back or returned, or a wait of it cleared, after `since`."""
    return since is not None and any(
        e.cr == cr
        and (
            e.kind in ("take", "handback", "return")
            or (e.kind == "wait" and getattr(e, "action", None) == "clear")
        )
        and (e.t or "") > since
        for e in events
    )


def _subject(
    d: BatchRecord, events: list[EventRecord], a: AskRecord, cr: str | None
) -> dict[str, bool]:
    """What the record says now of the CRs an ask speaks of: the one it names, or those of a
    stack's ask."""
    crs = {c.id: c for c in d.crs}
    stack = a.text.split()[:1] == [STACK_READINESS]
    named = names(a.text, list(crs)) if stack else {cr}
    known = [crs[i] for i in named if i in crs]
    c = crs.get(cr or "")
    return {
        "ended": bool(known) and all(x.status in ENDED for x in known),
        "unready": c is not None and c.status != "ready",
        "moved": c is not None
        and c.status != "blocked"
        and (c.handover is not None or _moved(events, c.id, a.sent)),
    }


def _asks(d: BatchRecord, events: list[EventRecord], batch_ended: bool) -> list[dict[str, Any]]:
    out = []
    for a in d.asks:
        if informing(a.text) or marked_not_due(a.text):
            continue
        words = a.text.split()
        cr = next((c for w in words[:2] if (c := _named(w))), None)
        key = f"{ASK}:{d.id}:{a.id}"
        event = _event(ASK, key, d.id, cr=cr, ask=a.id, text=a.text, read=bool(a.read))
        subject = _subject(d, events, a, cr) | {"batch_ended": batch_ended}
        out.append(event | {"subject": subject})
    return out


def of_project(
    d: BatchRecord | None, history: list[Any], events: list[EventRecord]
) -> list[dict[str, Any]]:
    """A project's events beside `needs_you`, from its batch's record, that batch's `events` and
    the closed batches' records."""
    out: list[dict[str, Any]] = []
    if d is not None:
        ended = bool(d.crs) and d.status in ENDED_BATCH and all(c.status in ENDED for c in d.crs)
        if ended:
            out.append(_end(d.id, [c.id for c in d.crs]))
        out += [*_budgets(d), *_asks(d, events, ended)]
    closed = [
        r
        for r in history
        if isinstance(r, dict)
        and r.get("state") == "closed"
        and r.get("crs")
        and (d is None or r.get("batch") != d.id)
    ]
    for record in closed[:CLOSED_KEPT]:
        crs = [str(c.get("cr")) for c in record["crs"] if isinstance(c, dict)]
        out.append(_end(str(record.get("batch")), crs, closed=True))
    return out


def _over(word: str, read: bool, repeat: bool, subject: dict[str, bool]) -> bool:
    """Whether nothing is left of what an ask speaks of. Unread, only one an event says too is
    ever over: another is still news, even about an ended CR. Read, it may still wait for the
    user, unless what it speaks of is gone."""
    if word in EVENT_WORDS and subject["ended"]:
        return True
    if not read or repeat:
        return False
    if subject["ended"] or subject["batch_ended"]:
        return True
    if word in (BUDGET, "ready-to-merge", STACK_READINESS):  # repeats nothing: its event is gone
        return True
    if word in CR_READINESS:
        return subject["unready"]
    # a question may wait with no event of its own: over only once its CR has moved since
    return word in ("blocked", "question") and subject["moved"]


def marked(events: list[dict[str, Any]], needs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`events`, each ask marked: `repeat` when it says again what another event says, `over` when
    nothing is left of it. A watch keeps both as told and prints nothing, so neither is told
    later."""
    open_by_kind: dict[str, set[str]] = {}
    for n in needs:
        if n["cr"]:  # an inbox item's wait is no CR's
            open_by_kind.setdefault(n["kind"], set()).add(n["cr"])
    budget = any(e["kind"] == BUDGET for e in events)

    def repeats(word: str, words: list[str]) -> bool:
        if word == BUDGET:
            return budget
        found = set().union(*(open_by_kind.get(k, set()) for k in REPEATS.get(word, ())))
        if word == STACK_READINESS:
            return bool(found)
        # The CR is the second word, as `readiness_key` reads it: a later number is not one.
        return len(words) > 1 and _named(words[1]) in found

    def mark(e: dict[str, Any]) -> dict[str, Any]:
        if e["kind"] != ASK:
            return e
        words = e["text"].split()
        word = words[0] if words else ""
        repeat = repeats(word, words)
        over = _over(word, e["read"], repeat, e["subject"])
        kept = {k: v for k, v in e.items() if k != "subject"}
        return kept | {"repeat": repeat, "over": over}

    return [mark(e) for e in events]


def linked(events: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`events`, each one of a CR of `rows` with its `forge_page`, whatever the CR's state: the
    lists of the project's line leave out a queued CR and one whose PR is in draft."""
    pages = {r["cr"]: forge_page(r["pr"], r["issue"]) for r in rows}
    return [e | {"forge_page": pages[e["cr"]]} if e.get("cr") in pages else e for e in events]
