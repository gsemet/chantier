"""The steps of a CR's page: what its log says it went through, then what is still ahead."""

from __future__ import annotations

from typing import Any

from chantier.commands.crs import across_of
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.stack_parts import owes_run
from chantier.status.gate import carried_suffix, event_step
from chantier.status.words import ENDED

AHEAD = ("Shipped", "Handed back")
AHEAD_NO_PR = ("Handed back", "Accepted")  # handed back with no PR: nothing is shipped


def _carried_note(e: EventRecord, owes: bool) -> str:
    """What a `carry` event carried, from which head, and what the gate pass came across."""
    gate, verdict = e.gate_from, e.verdict_from
    crossed = carried_suffix(across_of(e), owes) if gate else ""
    if gate and gate == verdict:
        return f"long gate and verdict from {str(gate)[:7]}{crossed}"
    parts = (("long gate", gate), ("verdict", verdict))
    return " and ".join(f"{w} from {str(s)[:7]}" for w, s in parts if s) + crossed


def step_entries(
    e: EventRecord, d: BatchRecord, c: CrEntry, out: list[dict[str, Any]]
) -> list[tuple[str, str, str]]:
    """The steps (name, verdict, note) one event of the log makes."""
    kind, note = e.kind, e.note or ""
    head = (e.head or "")[:7]  # display only
    result = e.result if e.result is not None else ""
    plain = {
        "round": (f"Round {e.round}", "", note),
        "note": ("Note", "", note),
        "gate": ("Long gate", result, head),
        "verdict": ("Verdict", result, head),
        "ship": ("Shipped", "", e.pr if e.pr is not None else ""),
        **({"carry": ("Carried", "", _carried_note(e, owes_run(d, c)))} if kind == "carry" else {}),
        **({"order": ("Accepted", "", note)} if e.order_kind == "accept" else {}),
        "handover": ("Handed over", "", note),
        "unreachable": ("Driver unreachable", "", note),
        "return": ("Returned", "", str(e.head_after or "")[:7]),
    }
    if kind in plain:
        return [plain[kind]]
    if kind == "handback":
        if result != "ready":
            return [("Blocked", "", note)]
        if e.no_pr:  # findings ready: the verdict the hand-back saw, no long gate
            return [("Handed back", str(e.verdict or ""), f"findings ready, no PR: {note}")]
        # handed back with no long gate pass of its own: the exemption, the waiver or the
        # carried pass is shown, in the words of the "Long gate" column
        says = event_step(d, e)
        carried = (
            [("Verdict", f"carried from {str(e.verdict_from)[:7]}", "")] if e.verdict_from else []
        )
        return [*([("Long gate", says, "")] if says else []), *carried, ("Handed back", "", "")]
    merged = kind == "order" and e.order_kind == "merged"
    if merged and not any(s["name"] == "Merged" for s in out):
        return [("Merged", "", c.shown_pr() or "")]
    return []


def steps(d: BatchRecord, c: CrEntry, events: list[EventRecord]) -> list[dict[str, Any]]:
    """What the CR went through, from its log, then what is still ahead of it."""
    out: list[dict[str, Any]] = []
    for e in events:
        for name, verdict, note in step_entries(e, d, c, out):
            out.append({"name": name, "done": True, "verdict": verdict, "note": note, "at": e.t})
    if c.status not in ENDED and c.kind != "release":
        seen = {s["name"] for s in out}
        ahead = AHEAD_NO_PR if c.no_pr is not None else AHEAD
        out += [
            {"name": name, "done": False, "verdict": "", "note": "", "at": ""}
            for name in ahead
            if name not in seen
        ]
    return out
