"""The `next:` line at the end of the commands that move a CR or the batch: each handler here
runs the command's own, then adds its one line, the last: the advice `chantier next` gives on the
record read again (`status/advice.py`), or for `stack` and `release` their words in
`core/driver_steps.py`. A refusal raises before it: no `next:` line, the refusal names its
command."""

from __future__ import annotations

import argparse

from chantier.commands import delivery, driver, msg, orders, served_steps
from chantier.commands import gate as gate_command
from chantier.commands import push as push_command
from chantier.commands import release as release_command
from chantier.commands.checkout_line import main_checkout_lag
from chantier.core import driver_steps as steps
from chantier.core import observation
from chantier.core.batch import find_cr_batch, read_batch, resolve_batch
from chantier.core.errors import ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.host_rows import load_rows, row_lines
from chantier.plugin_files import detect_host
from chantier.status.advice import NOTHING_DUE, first_due, handed_back, next_line, step_after

BEHIND = "the main checkout is {n} behind {ref}: `help main-checkout`"


def _step(args: argparse.Namespace, out: list[str]) -> list[str]:
    repo = Repo.find(readonly=True)
    batch = find_cr_batch(repo, args.cr, args.batch)
    return [*out, *step_after(repo, batch, read_batch(repo, batch), args.cr, out)]


def round_(args: argparse.Namespace) -> list[str]:
    return _step(args, driver.round_(args))


def push(args: argparse.Namespace) -> list[str]:
    if args.step == "begin":
        return served_steps.push(args)
    run = served_steps.push if args.step else push_command.push
    return _step(args, run(args))


def ship(args: argparse.Namespace) -> list[str]:
    return _step(args, delivery.ship(args))


def verdict(args: argparse.Namespace) -> list[str]:
    return _step(args, delivery.verdict(args))


def stack(args: argparse.Namespace) -> list[str]:
    """The writing forms only: `stack` with no CR reads, and prints what `next stack` prints."""
    out = delivery.stack(args)
    if not args.crs:  # a draft form with no CR is refused before
        return out
    repo = Repo.find(readonly=True)
    lease = read_batch(repo, resolve_batch(repo, args.batch)).stack_lease
    n = args.lease if args.lease is not None else lease.n if lease else "<n>"
    if args.out_of_draft:
        text = steps.STACK_OUT_OF_DRAFT
    elif args.draft:
        text = steps.STACK_IN_DRAFT.format(n=n)
    else:
        text = steps.STACKED.format(n=n)
    return [*out, *next_line(out, text)]


def _release_step(action: str, c: CrEntry, lease: int | None) -> str:
    """The step after an accepted `release` command. A `go` of a working release CR lets its
    Driver act; any other `go` (a ready release PR, a fix) lets a merge under the grant."""
    if action == "go" and (c.kind != "release" or c.status != "working"):
        return steps.RELEASE_MERGE
    words = {
        "start": steps.RELEASE_STARTED,
        "go": steps.RELEASE_GO,
        "published": steps.RELEASE_PUBLISHED,
    }[action]
    n = lease if lease is not None else c.lease.n if c.lease else "<n>"
    return words.format(cr=c.id, n=n)


def release(args: argparse.Namespace) -> tuple[list[str], int]:
    """No `next:` line when `go` answers no; the exit code unchanged."""
    out, code = release_command.release(args)
    if code:
        return out, code
    repo = Repo.find(readonly=True)
    d = read_batch(repo, find_cr_batch(repo, args.cr, args.batch))
    c = next(x for x in d.crs if x.id == normalize_cr(args.cr))
    return [*out, *next_line(out, _release_step(args.action, c, args.lease))], code


def gate(args: argparse.Namespace) -> tuple[list[str], int]:
    """The run form only, on a pass and on a FAIL; its exit code unchanged."""
    out, code = (served_steps.gate if args.step else gate_command.gate)(args)
    if args.first or args.stop or args.step in ("begin", "queued", "running"):
        return out, code
    return _step(args, out), code


def _hand_back_rows(d: BatchRecord) -> list[str]:
    """The host rows a Driver's end needs, as `host <capability>` prints them: how to hand back
    and, in direct mode, how its message reaches the steering session."""
    rows = {r.capability: r for r in load_rows(d.host or detect_host())}
    wanted = ["driver-hand-back"]
    wanted += ["driver-messages-steering-direct"] if d.steering == "direct" else []
    return [line for name in wanted for line in row_lines(rows[name])]


def handback(args: argparse.Namespace) -> list[str]:
    """An accepted hand-back, then its `next:` line and the rows that say how to send it."""
    out = driver.handback(args)
    repo = Repo.find(readonly=True)
    d = read_batch(repo, find_cr_batch(repo, args.cr, args.batch))
    # a Driver elsewhere may not be heard: its ready or blocked line wakes the Foreman's watcher
    if observation.environment() is not None and args.result in ("ready", "blocked"):
        msg.tell(repo, d, normalize_cr(args.cr), "handback", out[0][: msg.TEXT_MAX])
    return [*out, *handed_back(d, out), *_hand_back_rows(d)]


def order(args: argparse.Namespace) -> list[str]:
    """`order merged`, `order accept` and `order done`, to the steering session only (`--epoch`,
    or a batch steered `direct`): the first due item. A Chief of Staff's order in a Foreman's
    batch: none."""
    out = orders.order(args)
    if args.kind not in ("merged", "accept", "done"):
        return out
    repo = Repo.find(readonly=True)
    try:
        d = read_batch(repo, resolve_batch(repo, args.batch, paused=True))
    except ChantierError:  # the batch ended: its own lines say what follows
        return out
    if args.epoch is None and d.steering != "direct":
        return out
    text = first_due(repo, d)
    if args.kind == "merged" and (lag := main_checkout_lag(repo, d)):
        step = BEHIND.format(n=lag[0], ref=lag[1])
        text = step if text == NOTHING_DUE else f"{text}; {step}"
    return [*out, *next_line(out, text)]
