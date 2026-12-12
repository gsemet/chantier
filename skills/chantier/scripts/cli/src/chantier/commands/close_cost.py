"""The final cost `close` records: priced to now, a floor for a declared agent whose calls are in
no file, or unknown when `--unpriced` passes what cannot be read."""

from __future__ import annotations

from typing import TYPE_CHECKING

from chantier.commands.close_archive import Unpriceable, final_rows, unpriced_refused
from chantier.commands.cost.breakdown import cost_groups, cost_summary
from chantier.commands.cost.chief import chief_line, chief_read
from chantier.commands.cost.receipt import cost_receipt, unread_receipt
from chantier.commands.cost.shares import driver_units
from chantier.commands.cost.t3rows import unknown
from chantier.core.batch_records import Rec
from chantier.core.leases import is_order
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.costs.transcript_errors import meta_cause
from chantier.costs.transcripts import empty_row

if TYPE_CHECKING:
    import argparse

    from chantier.costs.endings import Ending

# final cost rows, summary lines, receipt, why the cost is unknown (`closed_unpriced`), and
# whether a `.meta.json` that cannot be read was passed
Cost = tuple[list[Rec], list[str], Rec | None, str | None, bool]


def _unknown_cost(repo: Repo, d: BatchRecord, cause: str, passed_meta: bool = False) -> Cost:
    """`--unpriced` on a final cost that cannot be priced: no row, the cause, and the Chief of
    Staff's session with its public wording."""
    try:
        chief = chief_read(repo, d, public=True)
    except (OSError, ValueError) as e:
        meta = meta_cause(e)
        if meta is None:
            raise
        chief, passed_meta = meta, True
    summary = [f"Spent: unknown: {cause}", *chief_line(repo, d, chief)]
    return [], summary, unread_receipt(d, chief, cause), cause, passed_meta


def _count_unread(rows: list[Rec], declared: list[Ending]) -> None:
    """A held Driver or QA driver declared stopped whose transcript holds none of its calls
    (gone, or with no user or assistant record) is a part not read: the cost is then a floor
    that names it by its unit, as for a T3 Code thread."""
    for e in declared:
        if not (e.agent and e.absent):
            continue
        who = f"the {'QA driver' if is_order(e.unit) else 'Driver'} of {e.unit}"
        entry = unknown(who, e.public_cause())
        stem = e.agent.removeprefix("agent-")  # a priced row names it without `agent-`
        row = next((r for r in rows if r["agent"] in {e.agent, stem}), None)
        if row is None:
            own = {"agent": e.agent, "type": "not read", "parent": None, "description": who}
            rows.append({**empty_row(), **own, "unpriced": entry})
        else:
            row["unpriced"] = {**row.get("unpriced", {}), **entry}


def close_cost(
    repo: Repo, batch: str, d: BatchRecord, declared: list[Ending], args: argparse.Namespace
) -> Cost:
    """The final cost of a `close`. Without `--unpriced`, a batch whose cost cannot be priced is
    refused, and a subagent's `.meta.json` that cannot be read stops the command. With it, either
    one is the cost unknown, with a cause with no path or id; an unread `.meta.json` in the Chief
    of Staff's session alone leaves the batch's cost known and that line unknown; and a batch
    that can be priced, or has nothing to price, is refused. `declared`: the transcripts the
    user declared stopped; `args`: `close`'s own words, `--unpriced` and `--stopped`."""
    unpriced, stopped = args.unpriced, args.stopped or []
    try:
        rows = final_rows(repo, batch, d, stopped)
    except Unpriceable as e:
        if not unpriced:
            raise
        return _unknown_cost(repo, d, e.cause)
    except (OSError, ValueError) as e:
        meta = meta_cause(e)
        if meta is None or not unpriced:
            raise
        return _unknown_cost(repo, d, meta, True)
    # where the declaration keeps no path, the Chief of Staff's cause keeps none either
    public = unpriced or any(e.hides_path for e in declared)
    meta = None
    try:
        chief = chief_read(repo, d, public=public)  # the Chief of Staff's transcripts, read once
    except (OSError, ValueError) as e:
        meta = meta_cause(e)
        if meta is None or not unpriced:
            raise
        chief = meta
    if unpriced and meta is None:
        raise unpriced_refused(batch, stopped)
    if rows:
        _count_unread(rows, declared)
    by_driver = cost_groups(repo, batch, rows, "driver")
    summary = cost_summary(
        d, rows, cost_groups(repo, batch, rows, "cr"), by_driver, chief_line(repo, d, chief)
    )
    return (
        rows,
        summary,
        cost_receipt(d, rows, by_driver, chief, driver_units(repo, d)),
        None,
        meta is not None,
    )
