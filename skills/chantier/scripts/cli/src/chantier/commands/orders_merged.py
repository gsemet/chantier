"""`order merged`, before its record: check, then stop the CR's running gate and wait for it."""

from __future__ import annotations

import argparse

from chantier.commands.gate_run import stop_and_wait, stopped_line
from chantier.core import no_pr
from chantier.core.batch import Batch, check_epoch, resolve_batch
from chantier.core.ended import ABANDONED, DONE
from chantier.core.errors import ChantierError
from chantier.core.files import LOCK_TIMEOUT_S
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import find, fix_apart, waited_open
from chantier.core.repo import Repo
from chantier.gate_slots import slot_of
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock
from chantier.stacks import chain

STOP_WAIT_S: float = LOCK_TIMEOUT_S  # how long the order waits for a stopped gate to end


def open_ids(b: Batch, cr_id: str) -> list[str]:
    """The CRs a release waits for that have not ended."""
    release = find(b.record.crs, cr_id)
    return [x.id for x in waited_open(b.record.crs, release)] if release else []


def check_merged(b: Batch, c: CrEntry) -> bool:
    """The refusals of `order merged`, changing nothing; True when the CR is already merged."""
    if c.status == "merged":
        return True
    if c.status in ("cancelled", ABANDONED):
        raise ChantierError(f"cannot mark {c.status} {c.id} merged")
    if c.status == DONE:
        raise ChantierError(f"cannot mark {c.id} merged: it is done, accepted with no PR")
    if no_pr.findings_ready(c) and not c.pr:
        raise ChantierError(
            f"order merged: {c.id} was handed back with no PR and none is recorded: nothing to "
            f'merge; the user\'s word that accepts it is `order accept {c.id} --note "<words>"`'
        )
    open_ = open_ids(b, c.id) if c.kind == "release" else []
    if open_:
        raise ChantierError(
            f"order merged: {', '.join(open_)} not merged or cancelled: the release PR merges "
            "after every CR it waits for"
        )
    return False


def stop_before_merge(repo: Repo, args: argparse.Namespace, actor: str) -> list[str]:
    """Steps 1 and 2 of `order merged <cr>`: under the locks, the order's refusals, changing
    nothing; then, with the locks released (the stopped gate needs the batch lock to log its
    `stopped`), stop the CR's running gate and wait for its command to end, so the folder moves
    with no process on it. Returns the line of the gate it stopped, none when it stopped none."""
    cr_id = args.cr
    with (
        changes_lock(repo),
        RenderedBatch(repo, resolve_batch(repo, args.batch), actor=actor) as b,
    ):
        check_epoch(b, args.epoch)
        if check_merged(b, b.cr(cr_id)):
            return []
    v = slot_of(repo, cr_id)
    if v is None or v.holder is None:
        return []
    s = stop_and_wait(repo.store, v.slot, v.holder, STOP_WAIT_S)
    if s is None:
        return []
    return [stopped_line(cr_id, s.pg)]


def chain_above(d: BatchRecord, c: CrEntry) -> list[str]:
    """Before `order merged <c>`, in a stack batch: the ids of the open CRs above `c` in the chain
    that have a PR, bottom first; [] for a fix of a release that stays, a CR outside the chain or
    any other mode. The CRs that stood on its branch, which a restack owes."""
    if d.mode != "stack" or fix_apart(d.crs, c):
        return []
    order = chain(d)
    ids = [x.id for x in order]
    if c.id not in ids:
        return []
    return [x.id for x in order[ids.index(c.id) + 1 :] if x.pr]
