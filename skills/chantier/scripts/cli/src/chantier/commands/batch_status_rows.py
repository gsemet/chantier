"""The rows and head lines of `status`, shared by plain `status` and `status --since`: the
batch's head line, a CR's row, the journal's open conditions, the unpaused line. They read
only."""

from __future__ import annotations

from chantier.commands import wait_view
from chantier.commands.activity import stopped_text
from chantier.commands.batch_status_orders import ended_unrecorded
from chantier.commands.leftover import ended_words
from chantier.commands.plansync_line import entry as plansync_entry
from chantier.core import leases, no_pr, places
from chantier.core.clock import age_minutes
from chantier.core.endblockers import end_blockers
from chantier.core.ended import ENDED
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.core.rounds import round_limit
from chantier.forge import journal
from chantier.rails import (
    NO_FIGURES,
    SENT_PART,
    UNKNOWN_PART,
    all_merged,
    held,
    spent_text,
    waits_all,
)
from chantier.rails_proven import proven_now
from chantier.stack_words import state_word
from chantier.status import away, handover_words
from chantier.status.gate import gate_view
from chantier.status.words import phase_text, shape_word, steering_word


def age_text(d: BatchRecord) -> str:
    """How old the spend figure is: `12 min old`, `age unknown` for a record from before
    `spent_at`, and nothing while the spend is unknown."""
    if d.spent_usd is None:
        return ""
    age = age_minutes(d.spent_at)
    return "age unknown" if age is None else f"{age:.0f} min old"


def _heartbeat_text(d: BatchRecord, prev: str | None) -> str:
    hb = age_minutes(d.heartbeat)
    if d.heartbeat_stopped:
        return "stopped"
    if hb is None:
        return "never"
    text = f"{hb:.0f} min"
    since = age_minutes(prev) if prev else None
    if since is not None:  # a wake's own line: the gap since the wake before
        text += f" ({since - hb:.0f} min since the last)"
    return text


def _working_tail(repo: Repo, d: BatchRecord, c: CrEntry, stopped: set[str]) -> str:
    """What the status adds to a working CR's row about its Driver and its lease."""
    tail = ""
    if not c.agent:
        tail = " | no Driver recorded"
    elif c.agent in stopped:
        tail = f" | {stopped_text(c.agent)}"
    elif ended_unrecorded(repo, d, c.agent):
        tail = f" | Driver {c.agent} ended, no hand-back recorded"
    waits_there = c.environment and away.waiting(repo, d, c)  # the row's word says both
    if not waits_there and (late := leases.not_confirmed(repo, c.id, c.lease)):
        tail += f" | {late}"
    return tail


def _waiting_tail(repo: Repo, d: BatchRecord, c: CrEntry) -> str:
    """What keeps a CR back: the CRs it comes after, the environment it waits for."""
    tail = ""
    if c.status == "queued" and (waits := waits_all(d.crs, c, d.mode, proven_now(repo, d))):
        tail = f" | waits for {', '.join(waits)}"
    if (wait := c.environment_wait) and c.status in {"queued", "blocked"}:
        tail += f" | waits for {wait['environment']}: {wait['why']}"
    return tail


def _cr_row(
    repo: Repo, d: BatchRecord, c: CrEntry, notes: bool, seen: tuple[list[EventRecord], set[str]]
) -> str:
    events, stopped = seen
    word = f"{state_word(d, c, repo)}{places.tail(c)}{away.row_words(repo, d, c)}"
    row = f"{c.id} {word} r{c.round}/{round_limit(d, c)} {c.shown_pr() or '-'}"
    row += f" | long gate {gate_view(repo, d, c, events)['text']}"
    if no_pr.findings_ready(c):  # the verdict, own commits, CRs above, PR: before `order accept`
        row += f" | {no_pr.summary(c)}"
    if c.kind == "release":
        row += f" release{' ' + c.released if c.released else ''}"
        row += "".join(f" | draft {p}" for p in c.drafts[-2:])
    elif c.kind == "fix":
        row += f" fix for {c.fix_for}"
    if (text := phase_text(c)) is not None:
        row += f" | step: {text}"
    row += _waiting_tail(repo, d, c)
    row += wait_view.status_segment(repo, c)
    if c.status == "working":
        row += _working_tail(repo, d, c, stopped)
    if c.handover is not None:
        row += f" | {handover_words.WORD} {handover_words.marks(c)}"
    elif c.status == "blocked" and c.blocked_reason:
        row += f" | blocked: {c.blocked_reason[:70]}"
    elif c.notes and (notes or c.status == "queued"):
        row += f" | {c.notes[-1][:60]}"
    return f"{row} | {_cost_text(c)}"


def _cost_text(c: CrEntry) -> str:
    """The CR's recorded spend; with a Driver elsewhere, `at least` and the time of its last
    figures, or why there is none."""
    usd = c.cost_usd
    sent = [k.removeprefix(SENT_PART) for k in c.cost_unpriced if k.startswith(SENT_PART)]
    missing = [k for k in c.cost_unpriced if k.startswith(NO_FIGURES)]
    if not sent and not missing:
        return "-" if usd is None else f"${usd:.2f}"
    if usd is None:
        return "; ".join([k for k in c.cost_unpriced if k.startswith(UNKNOWN_PART)] + sent)
    return f"at least ${usd:.2f} ({'; '.join(sent + missing)})"


def _seen_lines(repo: Repo, d: BatchRecord) -> list[str]:
    """What the forge saw merged that the record does not hold (the forge reader's and the board's
    journal): one line per open CR of this batch, then the `batch.slots` change saved on the board
    and not yet ordered, for the Site Manager. Nothing is written; an unreadable line is named."""
    entries, bad, later, unknown = journal.read(repo.store, repo.changes)
    lines = [f"{journal.FILE}: line {n} unreadable" for n in bad]
    lines += [
        f"{journal.FILE}: line {n} is version {v}, newer than this chantier: update it"
        for n, v in later
    ]
    lines += [
        f"{journal.FILE}: line {n} is of type {t}, unknown to this chantier: update it"
        for n, t in unknown
    ]
    open_crs = {c.id for c in d.crs if c.status not in ENDED}
    lines += journal.lines(entries, d.id, open_crs, d.orders, wait_view.open_keys(d))
    if repo.external:
        lines += journal.plansync_lines(entries, plansync_entry(repo))
    return lines


def _batch_line(d: BatchRecord, hb_text: str) -> str:
    queued = sum(1 for c in d.crs if c.status == "queued")
    return (
        f"{d.id} {d.status} steering {steering_word(d.steering)} "
        f"shape {shape_word(d.mode)} "
        f"live {len(held(d))}/{d.slots} queued {queued} "
        f"foreman {d.foreman or 'none'} e{d.foreman_epoch} "
        f"heartbeat {hb_text} spent {spent_text(d)}"
        + (f" of ${d.budget_usd:g}" if d.budget_usd else "")
        + (f", {age_text(d)}" if age_text(d) else "")
        + (" (paused, cost to date)" if d.status == "paused" else "")
        + (", no CR yet" if d.status == "paused" and not d.crs else "")
    )


def _unpaused_line(d: BatchRecord) -> list[str]:
    """A running batch whose CRs have all ended: the automatic pause was blocked."""
    if d.status != "running" or not d.crs or not all_merged(d):
        return []
    causes = end_blockers(d)
    return [
        f"every CR is {ended_words(d)}, not paused: "
        f"{'; '.join(causes) or 'nothing'}; `chantier pause --epoch <n>`"
    ]
