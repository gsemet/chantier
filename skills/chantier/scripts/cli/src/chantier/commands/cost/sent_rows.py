"""The figures a Driver's machine sent (`sent.py`), on the Chantier Board: kept per thread in the
batch's local record (`batch.json`, never published), and priced with the batch's own prices as
rows the cost code reads like the main machine's. A figure sent is a floor: what the Driver spends
after its last send is not seen."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any

from chantier.commands.cost.pricing import add_unpriced
from chantier.commands.cost.t3rows import T3_TASK, unknown
from chantier.core import observation, places
from chantier.core.batch import Batch, find_cr_batch, read_batch
from chantier.core.clock import local_hhmm, now
from chantier.core.driver_record import DriverFigures
from chantier.core.errors import ChantierError
from chantier.core.ids import normalize_batch, normalize_cr
from chantier.core.observation import Call, Figures, SentAgent
from chantier.core.records import BatchRecord, EventRecord
from chantier.core.repo import Repo
from chantier.costs.transcripts import empty_row, row_of
from chantier.rails import NO_FIGURES, SENT_PART, unknown_only

Row = dict[str, Any]


def _calls(figures: Figures) -> int:
    return sum(len(a.calls) for a in figures.agents)


Spent = tuple[int, float | None, int, int, int, int, int]  # a call, its woke flag aside


def _spent(call: Call, model: int) -> Spent:
    _, when, ins, w5m, w1h, read, out, _ = call
    return (model, when, ins, w5m, w1h, read, out)


def merged(old: Figures, new: Figures) -> Figures:
    """The new figures of a thread, with the older calls they do not hold: a call sent is spend
    made, so a transcript that cannot be read any more loses none, and a call in both counts
    once."""
    models = list(new.models)
    held: defaultdict[str, Counter[Spent]] = defaultdict(Counter)
    for a in new.agents:
        held[a.agent].update(_spent(c, c[0]) for c in a.calls)
    kept: list[SentAgent] = []
    for a in old.agents:
        calls: list[Call] = []
        for c in a.calls:
            if old.models[c[0]] not in models:
                models.append(old.models[c[0]])
            key = _spent(c, models.index(old.models[c[0]]))
            if held[a.agent][key]:
                held[a.agent][key] -= 1
            else:
                calls.append((*key, c[7]))
        if calls:
            compactions = a.compactions if len(calls) == len(a.calls) else 0
            update = {"calls": calls, "unread": [], "compactions": compactions}
            kept.append(a.model_copy(update=update))
    return Figures(thread=new.thread, models=models, agents=[*kept, *new.agents])


def keep(args: argparse.Namespace, *, accepted: bool = False) -> None:
    """Keep what the command's caller sent, before the command runs: a command that is then
    refused still spent what it says. A thread already kept stays on its CR until a command that
    was `accepted` names another, so a refused one moves no figure. Never fails the command."""
    sent, machine = observation.figures(), observation.environment()
    cr = normalize_cr(getattr(args, "cr", None))
    if sent is None or machine is None or cr is None:
        return
    try:
        repo = Repo.find()
        batch = getattr(args, "batch", None) or os.environ.get("CHANTIER_BATCH")
        batch = normalize_batch(batch) if batch else find_cr_batch(repo, cr, None)
        if accepted and all(
            x.cr == cr for x in read_batch(repo, batch).driver_figures if x.thread == sent.thread
        ):
            return  # nothing to move: no lock, no write
        with Batch(repo, batch, actor="driver") as b:
            if accepted:
                _move(b, cr, machine, sent.thread)
            else:
                _record(b, cr, machine, sent)
    except (ChantierError, OSError, ValueError) as e:
        print(f"warning: the Driver's figures were not recorded: {e}", file=sys.stderr)


def _had(b: Batch, cr: str, machine: str) -> bool:
    """Whether the machine had the CR: another one's figures are not kept."""
    held = next((c for c in b.record.crs if c.id == cr), None)
    return held is not None and any(places.same(machine, name) for name in held.places)


def _kept(b: Batch, machine: str, thread: str) -> DriverFigures | None:
    found = b.record.driver_figures
    return next((x for x in found if places.same(x.machine, machine) and x.thread == thread), None)


def _move(b: Batch, cr: str, machine: str, thread: str) -> None:
    """Put a thread's kept figures on the CR of a command that was accepted."""
    old = _kept(b, machine, thread)
    if old is None or old.cr == cr or not _had(b, cr, machine):
        return
    entry = old.model_copy(update={"cr": cr})
    b.record.driver_figures = [entry if x is old else x for x in b.record.driver_figures]
    b.log("figures", None, machine=machine, unit=cr)


def _record(b: Batch, cr: str, machine: str, sent: Figures) -> None:
    """The thread's figures into the record, in place of those kept for it."""
    if not _had(b, cr, machine):
        return
    old = _kept(b, machine, sent.thread)
    figures, received = sent, now()
    if old is not None:
        cr = old.cr
        before = Figures.model_validate_json(old.figures)
        figures = merged(before, sent)
        if not _calls(sent) and _calls(before):
            received = old.received  # the time of the figures kept
    entry = DriverFigures(
        machine=machine,
        thread=sent.thread,
        cr=cr,
        received=received,
        figures=figures.model_dump_json(),
    )
    b.record.driver_figures = [*[x for x in b.record.driver_figures if x is not old], entry]
    b.log("figures", None, machine=machine, unit=cr)


def _row(
    a: SentAgent, models: list[str], cr: str, since: str, prices: dict[str, Any] | None
) -> Row:
    calls = [
        {
            "model": models[i],
            "when": None if when is None else datetime.fromtimestamp(when, UTC),
            "tokens": (ins, w5m, w1h, read, out),
            "woke": woke,
        }
        for i, when, ins, w5m, w1h, read, out, woke in a.calls
    ]
    row = row_of(calls, a.compactions, since, prices)
    for line in a.unread:
        whose, _, cause = line.partition(": ")
        add_unpriced(row["unpriced"], unknown(whose, cause))
    row.update(agent=a.agent, type=a.type or T3_TASK, parent=a.parent or None, description="")
    row["cr"] = cr
    return row


def _priced(d: BatchRecord, prices: dict[str, Any] | None) -> list[Row]:
    """The rows of every thread sent, each agent once: from the latest figures that hold it,
    with the parent any of them gives it."""
    agents: dict[str, list[Row]] = {}
    parents: dict[str, str] = {}
    for x in sorted(d.driver_figures, key=lambda x: x.received):
        figures = Figures.model_validate_json(x.figures)
        mine: dict[str, list[Row]] = {}
        for a in figures.agents:
            mine.setdefault(a.agent, []).append(
                _row(a, figures.models, x.cr, d.created or "", prices)
            )
            if a.parent:
                parents[a.agent] = a.parent
        agents.update(mine)
    rows: list[Row] = []
    for agent, got in agents.items():
        for r in got:
            r["parent"] = parents.get(agent)
            if r["calls"] or r["unpriced"] or not r["parent"]:
                rows.append(r)
    return rows


def _labels(d: BatchRecord) -> dict[str, list[str]]:
    """Per CR, `<machine>, figures of HH:MM` for each machine that sent some: the latest one."""
    latest: dict[tuple[str, str], str] = {}
    for x in d.driver_figures:
        latest[x.cr, x.machine] = max(x.received, latest.get((x.cr, x.machine), ""))
    out: dict[str, list[str]] = {}
    for (cr, machine), at in latest.items():
        out.setdefault(cr, []).append(f"{SENT_PART}{machine}, figures of {local_hhmm(at)}")
    return out


def _missing(d: BatchRecord) -> list[Row]:
    """A row for each machine that held a CR and sent nothing: unknown, never $0.00."""
    rows: list[Row] = []
    for c in d.crs:
        for name in c.places:
            if any(x.cr == c.id and places.same(x.machine, name) for x in d.driver_figures):
                continue
            row = {**empty_row(), "agent": f"{c.id} on {name}", "type": T3_TASK, "parent": None}
            row.update(description="", cr=c.id, unpriced={f"{NO_FIGURES}{name}": 1})
            rows.append(row)
    return rows


def with_sent(
    d: BatchRecord, rows: list[Row], events: list[EventRecord], prices: dict[str, Any] | None
) -> list[Row]:
    """The main machine's rows with those of the Drivers elsewhere. An agent the main machine
    priced itself is not counted again; what it says it cannot read of an agent recorded on
    another machine gives way to that machine's figures, or to their absence."""
    if not d.driver_figures and not any(c.places for c in d.crs):
        return rows
    away = {e.agent for e in events if e.kind == "agent" and e.agent and e.environment}
    rows = [
        r
        for r in rows
        if not (r["agent"] in away and not r["calls"] and unknown_only(r.get("unpriced") or {}))
    ]
    here = {r["agent"] for r in rows if r["calls"]}
    sent = [r for r in _priced(d, prices) if r["agent"] not in here]
    labels = _labels(d)
    for r in sent:
        if not r["parent"]:  # the Driver's own row: its CR's figure is a floor
            for label in labels.get(r["cr"], []):
                r["unpriced"][label] = 1
    return rows + sent + _missing(d)
