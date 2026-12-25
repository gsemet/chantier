"""`agents set`: the agent id a unit's Driver runs under, and the lease that goes with it."""

from __future__ import annotations

import argparse

from chantier.commands import tidy
from chantier.commands.context_size import record_limits
from chantier.core import leases
from chantier.core.batch import (
    Batch,
    check_epoch,
    find_cr_batch,
    read_batch,
    require_epoch,
    resolve_batch,
)
from chantier.core.endblockers import end_blockers
from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.core.lease_line import lease_line
from chantier.core.records import OrderRecord
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch
from chantier.rails import all_merged


def agents(args: argparse.Namespace) -> list[str]:
    """The agent id a CR's Driver or the stack driver runs under: the Foreman records it after
    each start, so a restart and the cost know who ran what."""
    require_epoch(args.epoch, f"agents set {args.cr} <id>|- --epoch <n>")
    repo = Repo.find()
    batch = (
        find_cr_batch(repo, args.cr, args.batch)
        if args.cr != "stack" and not args.cr.startswith("O-")
        else resolve_batch(repo, args.batch)
    )
    with RenderedBatch(repo, batch, actor="foreman") as b:
        check_epoch(b, args.epoch)
        if args.agent == "-":  # the agent ended: the next one may start
            args.agent = None
        extra: list[str] = []
        there: dict[str, str] = {}
        if args.cr == "stack":
            b.record.stack_agent = args.agent
        elif args.cr.startswith("O-"):  # a QA order: its driver is a Driver of the batch for `cost`
            o = next((x for x in b.record.orders if x.id == args.cr), None)
            if o is None or o.kind != "qa":
                raise ChantierError(f"agents set {args.cr}: not a QA order of {b.id}", EXIT_USAGE)
            if args.agent is not None:
                extra = _restart_lease(b, o, bool(args.reclaim))
                o.driven = True
                record_limits(repo, o)  # the context limits apply from this QA driver
            o.agent = args.agent
        else:
            c = b.cr(args.cr)
            b.touch(c, agent=args.agent)
            if c.environment and args.agent:  # its spend is read and sent by that machine
                there = {"environment": c.environment}
        if args.agent is None:  # the steering session cleared it after the agent's reported end
            _end_lease(b, args.cr)
        b.log("agent", args.cr, agent=args.agent, **there)
    if args.cr == "stack" and args.agent is None:
        return [f"{args.cr} → {args.agent}", *_stack_ended(repo, batch)]
    return [f"{args.cr} → {args.agent}", *extra]


def _stack_ended(repo: Repo, batch: str) -> list[str]:
    """The stack driver cleared: once every CR of the running batch has ended and nothing else
    keeps it open, its merged CRs are cleaned (outside the lock); it is not paused, `pause` is
    typed next. Otherwise nothing more is said."""
    d = read_batch(repo, batch)
    if d.status == "paused" or not all_merged(d) or end_blockers(d):
        return []
    lines, kept = tidy.clean_merged(repo, d)
    return [*lines, *kept]


def _end_lease(b: Batch, unit: str) -> None:
    """A lease that is live ends with the agent it belonged to; a not confirmed one stays, for the
    host check and `--reclaim`. The stack's ends in both states: `-` is recorded once the host
    showed the stack driver ended, which is that check."""
    lease = leases.lease_of(b.record, unit)
    if lease is None:
        return
    if unit == "stack" or leases.liveness(b.repo, unit, lease).state == leases.LIVE:
        leases.end(lease)


def _restart_lease(b: Batch, o: OrderRecord, reclaim: bool) -> list[str]:
    """A QA driver recorded: the first one (no driver recorded before, `driven`) keeps lease 1,
    or gets the next if a clearance ended it; a restart (a later one) is refused while the lease
    is live or not confirmed, unless `--reclaim`, and starts the next lease otherwise."""
    if o.lease is None:
        return []
    if not o.driven and o.lease.ended is None:
        return []
    old = leases.check_free(b.repo, b.record, o.id, reclaim)
    leases.reclaim(b, o.id, old)
    lease = leases.start(b.record, o.id)
    return [lease_line(b.repo, b.record, o.id, lease)]
