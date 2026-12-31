"""The orders the Foreman gives itself with `--epoch`: its merge, a release's fix, a repair CR
whose ask got no answer, and one slot more for one step. Every other order is the user's."""

from __future__ import annotations

import argparse
import math

from chantier.core import repair
from chantier.core.batch import Batch
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import merged_release, ranked
from chantier.lifecycle.stages import prepared_cr, stage_layout
from chantier.rails import ENDED


def check_repair_flags(args: argparse.Namespace) -> None:
    """`--repair` is `order add`'s alone; `--asked` is what the Foreman's own repair add names,
    and it needs one."""
    repairs, asked = getattr(args, "repair", False), getattr(args, "asked", None)
    if repairs and (args.kind != "add" or args.fix_for or args.release):
        raise ChantierError("--repair goes with `order add` alone", EXIT_USAGE)
    if asked and not (repairs and args.epoch is not None):
        raise ChantierError("--asked goes with `order add --repair --epoch` alone", EXIT_USAGE)
    if repairs and args.epoch is not None and not asked:
        raise ChantierError(
            f"`order add --repair --epoch` needs --asked <A-k>: {_ask_first(args.note or '')}",
            EXIT_USAGE,
        )


def _ask_first(note: str) -> str:
    """The way to the Foreman's own repair add."""
    return (
        f"ask the Site Manager first ({repair.ASK}); with no answer in "
        f"{repair.WAIT_MINUTES} minutes, `order add --note {note} --repair --asked <A-k> "
        "--epoch <n>`"
    )


def check_own_kind(args: argparse.Namespace) -> None:
    """The kinds `--epoch` goes with, before any record is read."""
    mine = args.kind == "add" and (args.fix_for or getattr(args, "repair", False))
    if args.epoch is not None and args.kind not in {"merged", "slots"} and not mine:
        raise ChantierError(
            "only `order merged`, `order add --fix-for`, `order add --repair` and "
            "`order slots` (one more, then back) take --epoch: the rest is the user's",
            EXIT_USAGE,
        )


def check_own_record(b: Batch, args: argparse.Namespace, note: str) -> None:
    """What the record must hold for the Foreman's own repair add or slots, in the lock."""
    if args.epoch is None:
        return
    if getattr(args, "repair", False):
        _check_asked(b, args, note)
    elif args.kind == "slots":
        _check_slots(b.record, note)


def _check_asked(b: Batch, args: argparse.Namespace, note: str) -> None:
    """The Foreman's repair add names a recorded repair ask of that folder that has waited its
    time: refused otherwise, with nothing written."""
    folder = prepared_cr(b.repo, note, stage_layout(b.repo)).directory.name
    ask = next((a for a in b.record.asks if a.id == args.asked), None)
    named = repair.asked_folder(ask.text) if ask is not None else None
    if ask is None or named is None or repair.folder_name(named) != folder:
        what = "unknown ask" if ask is None else f"not the repair ask of {folder}:"
        raise ChantierError(f"{what} {args.asked}: {_ask_first(note)}", EXIT_PRECONDITION)
    if (left := repair.minutes_left(ask)) > 0:
        raise ChantierError(
            f"{ask.id}: the Site Manager has {math.ceil(left)} more minute(s) to answer; keep "
            "filling slots: `next --epoch` names the command once the wait is over",
            EXIT_PRECONDITION,
        )


def place_repair(b: Batch, c: CrEntry) -> str:
    """A repair CR goes below every CR not ended, the others keeping their order: it is taken
    first and starts on the default branch. In a stack or a series a release that does not wait
    for it stays under it: what `add` says of the place."""
    open_ = sorted((x for x in b.record.crs if x.status not in ENDED), key=lambda x: x.order)
    places = [x.order for x in open_]
    for place, x in zip(places, [c, *(x for x in open_ if x.id != c.id)], strict=True):
        if x.order != place:
            b.touch(x, order=place)
    order = ranked(b.record.crs) if b.record.mode in {"stack", "series"} else [c]
    under = [
        x.id
        for x in order[: [x.id for x in order].index(c.id)]
        if x.kind == "release" and x.status not in ENDED and not merged_release(x)
    ]
    if under:
        which = ", ".join(under)
        return f", not first in the order: it sits above {which}, which does not wait for it"
    return ", first in the order: it starts on the default branch"


def _raise_stands(d: BatchRecord) -> bool:
    """The Foreman raised the slots and has not put them back: its own orders since the last
    number another gave are an odd count. An own order has no `applied`."""
    own = 0
    for o in d.orders:
        if o.kind == "slots":
            own = own + 1 if o.applied is None else 0
    return own % 2 == 1


def _check_slots(d: BatchRecord, note: str) -> None:
    """The Foreman's own `order slots`: one more for one step, never over a hold, or back to
    the number before it."""
    stands = _raise_stands(d)
    allowed = d.slots - 1 if stands else d.slots + 1 if d.slots > 0 else None
    if allowed is not None and note == str(allowed):
        return
    if allowed is None:
        way = "0 slots is a hold, which only the user lifts"
    elif stands:
        way = f"your raise stands: put it back first, `order slots --note {allowed} --epoch <n>`"
    else:
        way = f"you may only raise by one, `order slots --note {allowed} --epoch <n>`"
    raise ChantierError(
        f"order slots --note {note} --epoch: {way}; any other number is the user's, "
        "by the Site Manager (`asks`)",
        EXIT_PRECONDITION,
    )
