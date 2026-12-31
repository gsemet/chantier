"""The words and icons of a CR's status."""

from __future__ import annotations

from collections.abc import Collection
from typing import NamedTuple

from chantier.core import ended, no_pr
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.releases import over_amount
from chantier.core.repo import Repo
from chantier.core.rounds import round_limit
from chantier.core.waits import open_counted, what
from chantier.rails import is_held, over_budget, slot_free, waits_all
from chantier.rails_proven import proven
from chantier.stack_words import (
    FINDINGS_READY,
    PR_IN_DRAFT,
    READY_LOCALLY,
    READY_TO_MERGE,
    draft_clause,
    draft_waits,
    held_reason,
    ready_word,
)
from chantier.status import handover_words
from chantier.status.takeable import UNHELD, WAIT, Track, ground, tracks_of

ASKING = {"question", "approval", "merge", "fix", "infra", "budget", "refused", "rounds", "waits"}


ENDED = ended.ENDED


def parked_reason(c: CrEntry) -> bool:
    """A blocked CR the Foreman parked: its reason starts with `parked:`."""
    return c.status == "blocked" and (c.blocked_reason or "").startswith("parked:")


def _blocked_step(c: CrEntry) -> str:
    """A blocked CR's step: `Parked`, `Held`, `Unheld`, the asking word of its reason, else
    `Blocked`; `Handover` while the user has it."""
    if c.handover is not None:
        return "Handover"
    if parked_reason(c):
        return "Parked"
    if is_held(c):
        return "Held"
    if unheld(c):
        return "Unheld"
    if handover_words.returned(c):
        return "Returned"
    word = (c.blocked_reason or "").split(":")[0].split(" ")[0].lower()
    return word.capitalize() if word in ASKING else "Blocked"


def step(c: CrEntry) -> str:
    status = c.status
    if status == "queued" and is_held(c):
        return "Held"
    if status in {"queued", "ready"}:
        return "Queued" if status == "queued" else "Notify"
    if status == "blocked":
        return _blocked_step(c)
    if status in ENDED:
        return {"cancelled": "Dropped", ended.ABANDONED: "Abandoned", ended.DONE: "Done"}.get(
            status, "Merged"
        )
    if c.kind == "release":
        return "Release"
    return "CI" if c.pr else "Round"


def forge_word(links: list[str | None]) -> str:
    """ "MR" for a GitLab merge request link, "PR" for any other, "PR/MR" with no link yet."""
    shown = [x for x in links if x]
    if not shown:
        return "PR/MR"
    return "MR" if any("/merge_requests/" in x for x in shown) else "PR"


def severity(c: CrEntry) -> str:
    if c.status == "blocked" and c.handover is None and not handover_words.returned(c):
        return "red"
    if c.status in {"ready", "merged", ended.DONE}:
        return "green"
    return "grey" if c.status in ENDED else "yellow"


def _round(c: CrEntry) -> int:
    """The round under way, or the last one done: `chantier round` counts it."""
    return max(c.round, 1)


def waits(d: BatchRecord, c: CrEntry, met: frozenset[str]) -> list[str]:
    """What a queued CR waits for: the rule of `take`, read from the batch's record and `met`,
    the CRs `rails.proven` names."""
    return waits_all(d.crs, c, d.mode, met) if c.status == "queued" else []


def unheld(c: CrEntry) -> bool:
    """A blocked CR the user's `order unhold` released: it waits for the Foreman to take it back."""
    return c.status == "blocked" and (c.blocked_reason or "").startswith("unheld:")


def waits_on(c: CrEntry) -> bool:
    """A blocked CR that waits for a thing already on its way: nobody has to decide."""
    return c.status == "blocked" and (c.blocked_reason or "").lower().startswith("waits:")


def can_start(d: BatchRecord) -> bool:
    """A queued CR could start now: `take` refuses on no free slot and on a spent budget."""
    return slot_free(d) and not over_budget(d)


class Takeable(NamedTuple):
    """A CR `take` would accept for a free slot, and why."""

    cr: str
    why: str  # `queued`, or the ground of a cleared CR (`takeable.ROUND`, ...)
    note: str | None  # the `--note` of its `take`; None for a queued CR


def _cleared(d: BatchRecord, c: CrEntry, t: Track) -> Takeable | None:
    """A blocked CR that can go on, from the record (its status, hold, waits, rounds) and the
    events (what was granted, cleared or ended since its latest hand-back)."""
    mine = open_counted(c)
    last = max((w.get("cleared_at") or "" for w in c.waits), default="")
    reason = (c.blocked_reason or "").lower()
    g = ground(
        t,
        held=is_held(c),
        open_waits=len(mine),
        cleared=bool(last) and last > t.hb_t,
        unheld=unheld(c),
        rounds=(c.round, round_limit(d, c)),
        context=reason.startswith("context:"),
    )
    if g is None or over_amount(d, c):
        return None
    note = g.note
    if g.word == WAIT:
        waited = [w for w in c.waits if w.get("cleared_at") == last]
        note = f"wait cleared: {what(waited[-1])}" if waited else note
    elif g.word == UNHELD:
        note = f"unhold: {(c.blocked_reason or '').split()[-1]}"
    return Takeable(c.id, g.word, note)


def takeable(
    d: BatchRecord, events: list[EventRecord], freed: Collection[str] = ()
) -> list[Takeable]:
    """The CRs `take` would accept for a free slot, in order: the cleared blocked CRs first, then
    the queued ones with every `after` met, each group in batch order. Nothing with the budget
    spent. A held CR, a parked CR with a wait open, a release's CR with its amount spent and a CR
    that waits for an environment (but one in `freed`, a slot having freed there) are left out.
    Every reader of "which CR is next" calls this one function."""
    if over_budget(d):
        return []
    tracks = tracks_of(events) if any(c.status == "blocked" for c in d.crs) else {}
    met = proven(d, events)
    back: list[Takeable] = []
    queued: list[Takeable] = []
    for c in sorted(d.crs, key=lambda x: x.order):
        if no_pr.is_study(c):  # `take` refuses a study an earlier version recorded
            continue
        if c.environment_wait and c.id not in freed:  # `take --later`
            continue
        if c.status == "queued":
            if not (is_held(c) or waits(d, c, met) or over_amount(d, c)):
                queued.append(Takeable(c.id, "queued", None))
        elif c.status == "blocked" and (t := _cleared(d, c, tracks.get(c.id) or Track(c.id))):
            back.append(t)
    return back + queued


def next_to_start(
    d: BatchRecord, events: list[EventRecord], freed: Collection[str] = ()
) -> str | None:
    """The first CR of `takeable`, none when there is none. The Foreman takes them all, as far as
    the slots go, the user's priority note first."""
    found = takeable(d, events, freed)
    return found[0].cr if found else None


_PHASE_WORDS = {"conflict-resolver": "conflict resolver", "pr": "PR", "ci": "CI"}


def _not_a_drivers(c: CrEntry) -> str | None:
    """A blocked CR no Driver takes back now: a recorded study first, then one the user has."""
    if no_pr.is_study(c):  # recorded by an earlier version: no Driver takes it back
        return "waits for the user"
    return "the user works on it" if c.handover is not None else None


def _blocked_text(c: CrEntry) -> str | None:
    """A blocked CR's phase: parked (what it waits for), held by the user, to take back (waits
    for the Foreman), waiting for the user, or None when a thing already on its way is awaited."""
    if c.status == "queued":
        return f"held (order {c.held})" if is_held(c) else None
    if said := _not_a_drivers(c):
        return said
    if parked_reason(c):
        mine = open_counted(c)
        return (
            f"parked: waits for {'; '.join(what(w) for w in mine)}"
            if mine
            else "parked: wait cleared"
        )
    if is_held(c):
        return f"held (order {c.held})"
    if unheld(c) or handover_words.returned(c):
        return "to take back"
    return None if waits_on(c) else "waits for the user"


def phase_text(c: CrEntry) -> str | None:
    """The step a CR shows, the text every surface copies: its Driver's recorded step while it
    works, "waits for the user" when it is blocked and nobody else is on it."""
    if c.status in {"blocked", "queued"}:
        return _blocked_text(c)
    if c.status != "working" or not c.phase:
        return None
    n = _round(c)
    word = _PHASE_WORDS.get(c.phase, c.phase)
    detail = c.phase_detail or ""
    if c.phase in {"study", "coder", "inspector"}:
        return f"{word} r{n}"
    if c.phase == "review":
        return f"{detail} r{n}".strip()
    if c.phase in {"gate", "release"}:
        return f"{word} {detail}".strip()
    return word


READY_ICON = {READY_LOCALLY: "🟣", PR_IN_DRAFT: "🟤", READY_TO_MERGE: "🟢", FINDINGS_READY: "🔵"}
DONE_ICON = "☑️"  # done with no PR: never merged's ✅, never dropped's ⚪


def icon(c: CrEntry, waiting: list[str], free: bool, ready: str | None = None) -> str:
    """The icon of a state, the one the report copies; `severity` is another reading. A ready
    CR's icon follows its word (`ready_word`)."""
    status = c.status
    if status == "queued":
        return "🔴" if is_held(c) else "🟠" if waiting or not free else "⚪"
    if status == "blocked":
        if c.handover is not None:
            return "🟡"
        return "🟠" if waits_on(c) or handover_words.returned(c) else "🔴"
    if status == "ready":
        return READY_ICON.get(ready or PR_IN_DRAFT, "🟤")
    return {"working": "🟡", "merged": "✅", ended.DONE: DONE_ICON}.get(status, "⚪")  # dropped


def label(
    c: CrEntry,
    max_rounds: int,
    waiting: list[str] | None = None,
    free: bool = True,
    ready: str | None = None,
) -> str:
    """`🔴 blocked CI 1/3`: how a CR's state reads in every table. A ready CR reads its word
    (`ready_word`); a PR in draft is held by what it waits for, as a queued CR is."""
    if c.handover is not None:
        return f"{icon(c, [], free)} {handover_words.WORD} {handover_words.marks(c)}"
    state = {"cancelled": "dropped", "ready": ready or PR_IN_DRAFT}.get(c.status, c.status)
    if no_pr.findings_ready(c):
        state = no_pr.findings_words(c)  # `findings ready, NOT VERIFIED` when that is so
    if c.moved_to():
        state = f"dropped to {c.moved_to()}"
    mark = icon(c, waiting or [], free, ready)
    if c.status == "queued" and is_held(c):
        return f"{mark} held (order {c.held})"
    if waiting:
        return f"{mark} {state}, waits for {', '.join(waiting)}"
    if c.status in ENDED | {"queued"}:
        return f"{mark} {state}"
    return f"{mark} {state} {step(c)} {_round(c)}/{max_rounds}"


def state_label(repo: Repo, d: BatchRecord, c: CrEntry, waiting: list[str]) -> str:
    """The CR's `label` as the record gives it: every table, STATUS file and view copies it. A PR
    in draft a release holds reads why, in the words of its `do not merge:` line (`held_reason`),
    any other what it waits for."""
    word = ready_word(d, c, repo)
    if word == PR_IN_DRAFT and (reading := held_reason(d, c)):
        return f"{icon(c, [], True, word)} {word}, {reading}"
    held = [draft_waits(d, c, repo)] if word == PR_IN_DRAFT else waiting
    free = can_start(d) and not over_amount(d, c)
    return label(c, round_limit(d, c), held, free, word)


def notify(repo: Repo, d: BatchRecord, c: CrEntry, pr: str) -> tuple[str, str]:
    """The now and next lines of a ready CR, by the word it reads."""
    word = ready_word(d, c, repo)
    if word == FINDINGS_READY:
        verdict = no_pr.verdict_words(c) or "a study"
        return (
            f"{no_pr.findings_words(c).capitalize()}: no PR; {verdict}; "
            "it waits for the user's acceptance.",
            "The user's `order accept`, then the archive.",
        )
    if word == READY_TO_MERGE:
        return f"Ready to merge: {pr} waits for the user's merge.", "The merge, then the archive."
    if word == READY_LOCALLY:
        return "Ready locally: no PR yet.", "Its PR."
    clause = draft_clause(d, c, repo, c.kind == "release" and bool(c.pr))
    out = "" if c.pr_draft is False else " and the PR is out of draft"
    return f"PR in draft: {clause}.", f"Ready to merge once what is under it is{out}."


def no_start(d: BatchRecord, c: CrEntry) -> str:
    """Why a queued CR with nothing to wait for does not start: the budget, the batch's or its
    release's own, else the slots."""
    if is_held(c):
        return f"Held by the user (order {c.held})."
    spent = over_budget(d) or over_amount(d, c)
    return "Waiting for the budget." if spent else "Waiting for a free slot."


def steering_word(steering: str | None) -> str:
    """Who steers the batch, in the words the user reads; a batch that says nothing is unknown."""
    return {"direct": "direct (the Site Manager)", "foreman": "Foreman"}.get(
        steering or "", "unknown"
    )


def shape_word(mode: str | None) -> str:
    return mode if mode in ("stack", "series", "parallel") else "unknown"
