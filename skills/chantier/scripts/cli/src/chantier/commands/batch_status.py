"""`chantier status`, `asks` and `agents`."""

from __future__ import annotations

import argparse
from typing import Any

from chantier.commands.activity import activity, stopped_agents
from chantier.commands.arrival_line import closing_lines
from chantier.commands.batch_status_orders import order_lines, stack_driver_lines
from chantier.commands.batch_status_rows import (
    _batch_line,
    _cr_row,
    _heartbeat_text,
    _seen_lines,
    _unpaused_line,
    age_text,
)
from chantier.commands.batch_status_since import check_since, since_lines
from chantier.commands.checkout_line import main_checkout_line
from chantier.commands.cost.breakdown import cost_groups, cost_summary
from chantier.commands.cost.chief import chief_line
from chantier.commands.cost.pricing import TO_DATE, sum_unpriced
from chantier.commands.cost.sessions import cost_rows, foreman_uuid
from chantier.commands.plansync_line import plansync_lines
from chantier.core import environments, surface_words
from chantier.core.batch import (
    Batch,
    check_epoch,
    read_batch,
    require_epoch,
    resolve_batch,
)
from chantier.core.batch_records import last_closed
from chantier.core.clock import now
from chantier.core.ended import ENDED
from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.records import (
    BatchRecord,
    CrEntry,
    numbered_events,
    read_events,
)
from chantier.core.releases import fix_apart, has_amount, ranked
from chantier.core.repo import Repo
from chantier.core.surface_batches import other_batches
from chantier.forge.autostart import records_foreman
from chantier.forge.lines import watch_lines
from chantier.history import last_closed_text
from chantier.lifecycle.issue_sync import reminders
from chantier.lifecycle.running_batch import open_batch_id, running_batch_lines
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock
from chantier.rails import (
    group_usd,
    not_priced,
    spent_text,
    usd_text,
)
from chantier.rails_release import not_due_line, record_ask
from chantier.stack_apart import parked_lines
from chantier.stack_final import delivery_line, shape
from chantier.stack_upkeep import status_lines
from chantier.stacks import held_lines
from chantier.status import away
from chantier.status.due import stack_judges
from chantier.status.figures import status_block
from chantier.status.ready_line import batch_line, ready_line, ready_lines


def _stop_heartbeat(repo: Repo, batch: str, epoch: int | None) -> list[str]:
    """The steering session records that it ended its loop: `status` says "heartbeat stopped"
    until the next wake (`status --refresh --epoch`) clears it."""
    require_epoch(epoch, "status --stop-heartbeat --epoch <n>")
    with RenderedBatch(repo, batch, actor="foreman") as b:
        check_epoch(b, epoch)
        b.record.heartbeat_stopped = now()
        b.log("heartbeat_stopped", None)
    return [
        f"heartbeat stopped recorded for {batch}; the next `status --refresh --epoch "
        f"{epoch}` clears it"
    ]


def _refresh(repo: Repo, batch: str, epoch: int | None) -> tuple[list[str], int, str | None]:
    """The facts the state cannot keep by itself: the activity of each working CR and the spend
    the budget reads. With `--epoch`, it is the Foreman's wake, and the batch records it. The
    last value is the heartbeat the wake overwrote (None: no wake, or the first one)."""
    prev = None
    with (
        changes_lock(repo),
        RenderedBatch(repo, batch, actor="foreman" if epoch is not None else "chief-of-staff") as b,
    ):
        check_epoch(b, epoch)
        if epoch is not None:
            prev = b.record.heartbeat
            b.record.heartbeat = now()
            b.record.heartbeat_stopped = None
            b.log("heartbeat", None)
        data = b.record.model_copy(deep=True)
    lines = activity(repo, data)
    actor = "foreman" if epoch is not None else "chief-of-staff"
    try:
        total, floor = refresh_spend(repo, batch, data, actor)
    except ChantierError as e:
        return [*lines, f"spend not updated: {e}"], e.code, prev
    return (
        [*lines, f"spent {usd_text(total, floor)}" + (f"; {not_priced(floor)}" if floor else "")],
        0,
        prev,
    )


def refresh_spend(
    repo: Repo, batch: str, data: BatchRecord, actor: str
) -> tuple[float, dict[str, int]]:
    """The one path that reads the spend from the transcripts and records it (the batch's
    figure and its time, each CR's share, a `cost` event, a paused batch's summary). `data` is a
    copy read outside any session, so the lock is not held while the transcripts are parsed.
    Raises the ChantierError of an unreadable spend. Returns the spend and what is not priced."""
    rows = cost_rows(repo, data, foreman_uuid(data))
    with RenderedBatch(repo, batch, actor=actor) as b:
        total = record_costs(repo, b, rows)
        if b.record.status == "paused":  # the header and the Cost section read one figure
            b.record.summary = [
                *cost_summary(
                    b.record,
                    rows,
                    cost_groups(repo, b.id, rows, "cr"),
                    cost_groups(repo, b.id, rows, "driver"),
                    chief_line(repo, b.record),
                ),
                TO_DATE,
            ]
    return total, sum_unpriced(rows)


def refresh_for_check(repo: Repo, batch: str, actor: str) -> list[str]:
    """Before a budget check: with a budget, the batch's or a release's amount, the spend is read
    from the transcripts and recorded (kept on disk even if the command is then refused). When it
    cannot be read the check runs on the last recorded figure, and the line returned says so. With
    no budget, nothing is read."""
    d = read_batch(repo, batch)
    if not d.budget_usd and not has_amount(d):
        return []
    try:
        refresh_spend(repo, batch, d, actor)
    except ChantierError as e:
        age = age_text(d) or "age unknown"
        return [f"spend not refreshed: {e}; budget checked on {spent_text(d)} ({age})"]
    return []


def record_costs(repo: Repo, b: Batch, rows: list[dict[str, Any]]) -> float:
    """The spend the budget check reads, and each CR's share, shown in its STATUS.md."""
    total: float = sum(r["usd"] for r in rows)
    b.record.spent_usd = round(total, 4)  # the priced part: the budget reads it as it is
    b.record.spent_at = now()  # every writer of the spend dates it
    b.record.unpriced = sum_unpriced(rows)  # model -> calls left out of it: a floor, said so
    by_cr = cost_groups(repo, b.id, rows, "cr")
    for c in b.record.crs:
        if c.id in by_cr:
            c.cost_usd = group_usd(by_cr[c.id])  # None: none of its agents could be read
            if by_cr[c.id][2]:
                c.cost_unpriced = by_cr[c.id][2]
            else:
                c.unset("cost_unpriced")
    b.log("cost", None, usd=total)
    return total


def no_cr_lines(d: BatchRecord) -> list[str]:
    """A paused batch that never held a CR: how a CR joins it."""
    if d.status != "paused" or d.crs:
        return []
    return [f"no CR yet: `order add --note <folder> --batch {d.id}` joins one"]


def _resolve(repo: Repo, args: argparse.Namespace) -> str:
    """The batch `status` reads; with none, the refusal also names the stale marks."""
    try:
        return resolve_batch(repo, args.batch, paused=not (args.refresh or args.stop_heartbeat))
    except ChantierError as e:
        marks = running_batch_lines(repo, open_batch_id(repo))
        raise ChantierError("; ".join([str(e), *marks]), e.code) from e


def _other_batches_lines(repo: Repo) -> list[str]:
    line = other_batches(repo)
    return [line] if line else []


def _flags(repo: Repo, batch: str, args: argparse.Namespace) -> tuple[list[str], int, str | None]:
    """What `--stop-heartbeat` or `--refresh` record and print: their lines, the exit code, the
    heartbeat a wake overwrote."""
    if args.stop_heartbeat:
        return _stop_heartbeat(repo, batch, args.epoch), 0, None
    if args.refresh:
        return _refresh(repo, batch, args.epoch)
    return [], 0, None


def _neighbours(d: BatchRecord, c: CrEntry) -> list[CrEntry]:
    """The CRs directly stacked on `c` or under it, merged ones included: in a stack or a series
    batch the CRs next to it in the order, in any batch the CRs it waits for and those waiting
    for it."""
    order = [x for x in ranked(d.crs) if not fix_apart(d.crs, x)]
    near: set[str] = {*c.after, *(x.id for x in d.crs if c.id in x.after)}
    if d.mode in ("stack", "series") and c in order:
        at = order.index(c)
        near |= {x.id for x in order[max(at - 1, 0) : at + 2]}
    near.discard(c.id)
    return [x for x in sorted(d.crs, key=lambda x: x.order) if x.id in near]


def _status_cr(repo: Repo, batch: str, args: argparse.Namespace) -> list[str]:
    """`status <cr>`, read-only: the batch's first line, the CR's row and its `handed back:`
    line, the rows of the CRs directly under and above it, and the pointer to the plain form."""
    if args.refresh or args.stop_heartbeat or args.since is not None or args.epoch is not None:
        raise ChantierError(
            "status <cr> takes no --refresh, --since, --epoch or --stop-heartbeat: "
            "use `status` with no CR",
            EXIT_USAGE,
        )
    d = read_batch(repo, batch)
    cr_id = normalize_cr(args.cr)
    c = next((x for x in d.crs if x.id == cr_id), None)
    if c is None:
        raise ChantierError(f"unknown CR {cr_id} in batch {batch}", EXIT_USAGE)
    events = read_events(repo.store, repo.batch_dir(batch))
    stopped = stopped_agents(repo, d, events)
    seen = (events, stopped)
    rows = [c, *_neighbours(d, c)]
    return [
        _batch_line(d, _heartbeat_text(d, None)),
        *(_cr_row(repo, d, x, args.notes, seen) for x in rows[:1]),
        *([ready_line(repo, d, c, events, stopped)] if c.status == "ready" else []),
        *(_cr_row(repo, d, x, args.notes, seen) for x in rows[1:]),
        "full: status",
    ]


def _clock_lines(repo: Repo, d: BatchRecord) -> list[str]:
    """The machines of the CRs still open whose clock differs from the Board's."""
    there = {c.environment for c in d.crs if c.environment and c.status not in ENDED}
    return environments.clock_lines(repo, there)


def status(args: argparse.Namespace) -> tuple[list[str], int]:
    repo = Repo.find()
    lines, code = _status(repo, args)
    return away.without_board_paths(repo, lines), code


def _status(repo: Repo, args: argparse.Namespace) -> tuple[list[str], int]:
    batch = _resolve(repo, args)
    if getattr(args, "cr", None):
        return _status_cr(repo, batch, args), 0
    since = getattr(args, "since", None)
    if since is not None:  # refused before anything is printed or recorded
        check_since(since, batch, numbered_events(repo.store, repo.batch_dir(batch))[1])
    extra, code, prev = _flags(repo, batch, args)
    d = read_batch(repo, batch)
    events = read_events(repo.store, repo.batch_dir(batch))
    stopped = stopped_agents(repo, d, events)
    if since is not None:
        numbered = numbered_events(repo.store, repo.batch_dir(batch))
        out = since_lines(
            repo, d, events, numbered, since, args.notes, stopped, extra=extra, prev=prev
        )
        return out + _issue_reminders(repo, d), code
    lines = [
        _batch_line(d, _heartbeat_text(d, prev)),
        batch_line(repo, d, events, stopped),
        *(shape(d, events) if args.refresh else []),
        *plansync_lines(repo),
        *_other_batches_lines(repo),
        *surface_words.status_lines(repo, d, events),
        *delivery_line(repo, d, events),
    ]
    lines += _clock_lines(repo, d)
    lines += no_cr_lines(d)
    lines += running_batch_lines(repo, d.id) + _unpaused_line(d)
    lines.append(last_closed_text(last_closed(repo)))
    lines += watch_lines(repo, d)
    lines += main_checkout_line(repo, d)
    lines += status_block(repo, d)
    lines += [
        _cr_row(repo, d, c, args.notes, (events, stopped))
        for c in sorted(d.crs, key=lambda c: c.order)
    ]
    lines += ready_lines(repo, d, events, stopped)
    lines += status_lines(repo, d, events, now())
    lines += [f"stack: {x.text}" for x in stack_judges(repo, d, events)]
    lines += held_lines(d, repo)
    lines += parked_lines(d)
    lines += stack_driver_lines(d, repo)
    lines += order_lines(d, repo)
    lines += _seen_lines(repo, d)
    unread = sum(1 for a in d.asks if not a.read)
    if unread:
        lines.append(f"{unread} asks unread: `chantier asks`")
    return lines + _issue_reminders(repo, d) + extra + closing_lines(repo), code


def _issue_reminders(repo: Repo, d: BatchRecord) -> list[str]:
    """The listened issues behind their CR: the Chief of Staff's, never the Foreman's."""
    return [] if records_foreman(d) else reminders(repo)


def asks(args: argparse.Namespace) -> list[str]:
    """The Chief of Staff reads what the Foreman had to tell it, sent or not, and marks what it
    heard. With `text`, the Foreman records an ask of its own and gets the line to send."""
    repo = Repo.find()
    text = " ".join(args.text)
    with RenderedBatch(
        repo, resolve_batch(repo, args.batch), actor="foreman" if text else "chief-of-staff"
    ) as b:
        check_epoch(b, args.epoch)
        if text:
            aid, old = record_ask(b, text, args.outside_stack)
            text = b.record.asks[-1].text
            return [
                f"[foreman→chief-of-staff] ask {aid}: {text}",
                *[f"{o} superseded by {aid} (marked read)" for o in old],
                *not_due_line(b, aid),
            ]
        if args.read:
            hit = [a for a in b.record.asks if not a.read and (args.read in ("all", a.id))]
            if not hit and args.read != "all":
                raise ChantierError(f"no unread ask {args.read}", EXIT_USAGE)
            for a in hit:
                a.read = now()
            if hit:
                b.log("asks-read", None, asks=[a.id for a in hit])
            return [f"read {len(hit)}"]
        unread = [a for a in b.record.asks if not a.read]
    return [f"{a.id}: {a.text}" for a in unread] or ["no unread ask"]
