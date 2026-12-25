"""`chantier next`: read-only advice. With `--epoch`, the steering session's due list; with `<cr>`,
that CR's next step; with neither, the Chief of Staff's view. It records nothing (its issue
reminders may write a moved CR's folder in `issues.json`, under that file's lock), renews no lease
and reads no forge: the rails keep their refusals."""

from __future__ import annotations

import argparse

from chantier.commands import environment_lines
from chantier.commands.activity import stopped_agents
from chantier.commands.context_size import context_line
from chantier.commands.crs import cr_events
from chantier.commands.stack_rows import stack_lines
from chantier.core import environment_slots, leases, surface_words
from chantier.core.batch import find_cr_batch, read_batch, resolve_batch, stale_epoch
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.places import refuse_machine
from chantier.core.records import read_events
from chantier.core.repo import Repo
from chantier.forge.autostart import not_running_line
from chantier.lifecycle.issue_sync import reminders
from chantier.status.advice import cr_step
from chantier.status.due import due
from chantier.status.ready_line import ready_lines
from chantier.status.words import takeable


def next_(args: argparse.Namespace) -> list[str]:
    if args.lease is not None and args.epoch is not None:
        raise ChantierError(
            "next: --lease is a Driver's, --epoch the steering session's; give one",
            EXIT_PRECONDITION,
        )
    if args.lease is not None and not args.cr:
        raise ChantierError(
            f"next --lease {args.lease} needs the CR: next <cr> --lease {args.lease}",
            EXIT_PRECONDITION,
        )
    repo = Repo.find(readonly=True)
    if args.cr == "stack":
        return _stack_next(repo, args)
    if args.cr:
        return _cr_next(repo, args)
    if args.epoch is not None:
        return _due_lines(repo, resolve_batch(repo, args.batch, paused=True), args.epoch)
    return chief_view(repo, args.batch)


def _due_lines(repo: Repo, batch: str, epoch: int) -> list[str]:
    d = read_batch(repo, batch)
    stale_epoch(d.id, d.foreman_epoch, epoch)
    events = read_events(repo.store, repo.batch_dir(batch))
    items = due(repo, d, events)
    held_back = surface_words.take_held_back(repo, d, events)  # in place of the `take` line
    said = [held_back] if held_back else []
    out = [*said, *(f"due: {x.text}" for x in items)] or ["nothing due: wait"]
    can: list[str] = []  # the CRs the take item names
    if any(x.kind == "take" and x.unit != "stack" for x in items):
        can = [t.cr for t in takeable(d, events, environment_slots.freed(repo, d))]
    return [*out, *environment_lines.next_lines(repo, d, can)]


def _cr_next(repo: Repo, args: argparse.Namespace) -> list[str]:
    cr = normalize_cr(args.cr)
    batch = find_cr_batch(repo, cr, args.batch)
    d = read_batch(repo, batch)
    c = next((x for x in d.crs if x.id == cr), None)
    if c is None:
        raise ChantierError(f"unknown CR {cr} in batch {batch}", EXIT_USAGE)
    stale_epoch(d.id, d.foreman_epoch, args.epoch)
    lease = leases.lease_of(d, cr)
    refuse_machine(d, cr, args.lease)
    if args.lease is not None and lease is not None and (lease.n != args.lease or lease.ended):
        # as `round` would; no claim is made
        raise leases.refusal(repo, d, cr, args.lease, lease, what=f"next {cr}")
    on = [f"{cr} on {c.environment}"] if c.environment else []
    return [*on, f"next: {cr_step(repo, d, c, cr_events(repo, batch, cr))}"]


def _stack_next(repo: Repo, args: argparse.Namespace) -> list[str]:
    """`next stack --lease <n>`, the stack driver's form: the stack as `stack` prints it (its
    order, each CR's row, the context line), after the same lease check as a CR's form."""
    batch = resolve_batch(repo, args.batch, paused=True)
    d = read_batch(repo, batch)
    if d.mode != "stack":
        raise ChantierError(
            f"batch {batch} is not a stack: next <cr> --lease <n> for a CR", EXIT_USAGE
        )
    stale_epoch(d.id, d.foreman_epoch, args.epoch)
    lease = leases.lease_of(d, "stack")
    if args.lease is not None and lease is not None and (lease.n != args.lease or lease.ended):
        raise leases.lost("stack", args.lease, lease)
    return [*stack_lines(repo, batch, d), context_line(repo, d, d.stack_agent)]


def chief_view(repo: Repo, batch: str | None) -> list[str]:
    """The unread asks, the CRs handed back ready, who steers, the watcher's line."""
    try:
        d = read_batch(repo, resolve_batch(repo, batch))
    except ChantierError:
        return ["no running batch", *reminders(repo), *not_running_line(repo)]
    events = read_events(repo.store, repo.batch_dir(d.id))
    unread = sum(1 for a in d.asks if a.read is None)
    out = [f"asks to carry: {unread} unread (`asks`)" if unread else "asks to carry: none"]
    out += ready_lines(repo, d, events, stopped_agents(repo, d, events)) or ["ready: none"]
    if held_back := surface_words.take_held_back(repo, d, events):
        out.append(held_back)
    if d.steering == "direct":
        out.append(f"direct mode: you steer: `next --epoch {d.foreman_epoch}` for what is due")
    return [*out, *reminders(repo), *not_running_line(repo)]
