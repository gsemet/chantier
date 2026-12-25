"""The gate lines of a CR's facts: the waiver, the two boxes before the hand-back, and what a
pass or a verdict at an older head carries to the CR's head. Read only."""

from __future__ import annotations

from pathlib import Path

from chantier.commands import place
from chantier.commands.carry import Base, carried_across, carry_reason, head_base
from chantier.commands.crs import (
    Across,
    across_of,
    carry_at,
    cr_events,
    judged_gate,
    judged_verdict,
    last_verdict,
    short_head,
)
from chantier.core.heads import gate_passed
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.playbook.long_gate import load_long_gate
from chantier.stack_parts import owes_run, validated_ids, validating_cr, waived_gate
from chantier.stacks import stack_base


def _waiver_line(d: BatchRecord, c: CrEntry) -> str | None:
    """The one `gate:` line a waiver sets: covered, or the part's top that validates."""
    w = waived_gate(d, c)
    if w is not None:
        top = validating_cr(d, c)
        by = f"validated by {top.id}" if top else f"follow-up {w.follow_up}"
        return f"gate: waived ({w.order}, {w.scope}): run no long gate; {by}"
    covers = validated_ids(d, c)
    if covers:
        return f"gate: this CR's long gate validates the stack ({', '.join([*covers, c.id])})"
    return None


def _carried_from(
    wt: Path,
    events: list[EventRecord],
    head: str,
    mine: Base | None,
    key: str,
) -> tuple[str, EventRecord | None]:
    """The head the pass or the verdict (`key`) carries to `head` from, and the `carry` event that
    says so (None when git proves it now, as the hand-back does); ("", None) when none does."""
    if done := carry_at(events, head, key):
        return str(getattr(done, key)), done
    gate = key == "gate_from"
    j = judged_gate(events) if gate else judged_verdict(events)
    if j is None or carry_reason(wt, j, head, mine, "pass" if gate else "verdict") is not None:
        return "", None
    return j.origin, None


def _gate_box(d: BatchRecord, c: CrEntry, origin: str, base: str, across: Across) -> str:
    """The long gate's box for a carried pass: open when `c` owes the run over what it crossed."""
    sha = short_head(origin)
    if across and owes_run(d, c):
        owed = f"carried from {sha}; run owed {across.words()}"
        return f"  [ ] long gate passed ({owed if across.crs else across.carried_words(sha)})"
    crossed = f", {across.words()}" if across else ""
    return f"  [x] long gate passed carried from {sha} (clean rebase onto {base}){crossed}"


def _carried_lines(
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord]
) -> tuple[str, str]:
    """For a head with no pass or verdict of its own that one at an older head carries to: the long
    gate's box, and the verdict's `carried from <sha7> (clean rebase onto <base>)`; else an empty
    string. Read only."""
    head = c.head
    wt = place.holding(repo, c, head) if head else None
    if head is None or wt is None:
        return "", ""
    mine = head_base(repo, d, c, wt, head)
    base = mine.branch if mine else stack_base(d, c, repo)
    gate = verdict = ""
    if not gate_passed(events, head):
        origin, done = _carried_from(wt, events, head, mine, "gate_from")
        if origin:
            across = across_of(done) if done else carried_across(repo, d, c, wt, origin, head)
            gate = _gate_box(d, c, origin, base, across)
    if last_verdict(events, head) != "VERIFIED":
        origin, _ = _carried_from(wt, events, head, mine, "verdict_from")
        if origin:
            verdict = f"carried from {short_head(origin)} (clean rebase onto {base})"
    return gate, verdict


def gate_lines(repo: Repo, batch: str, d: BatchRecord, c: CrEntry) -> list[str]:
    """The `gate:` line of a waiver, then the gates due before the hand-back ready, each ticked or
    open at the CR's head."""
    events = cr_events(repo, batch, c.id)
    head = c.head
    verdict = last_verdict(events, head)
    waiver = _waiver_line(d, c)
    waived = waived_gate(d, c) is not None
    gate = load_long_gate(repo)
    named = " ".join(gate.commands) if gate.commands and not gate.problems else ""
    form = (
        f"gate {c.id} {named} --lease <n>"
        if named
        else f"gate {c.id} <name> --lease <n> (none in chantier.yaml: ask the steering session)"
    )
    long_gate = (
        [
            f"  [{'x' if gate_passed(events, head) else ' '}] long gate passed ({form}; none in "
            f'the project\'s rules: handback {c.id} ready --no-gate "<rule>")'
        ]
        if not waived
        else ["  [-] long gate waived (see the gate: line)"]
    )
    carried = _carried_lines(repo, d, c, events)
    if carried[0] and not waived:
        long_gate = [carried[0]]
    verdict_box = (
        f"  [x] verdict VERIFIED {carried[1]}"
        if carried[1]
        else f"  [{'x' if verdict == 'VERIFIED' else ' '}] verdict "
        f"{verdict if verdict == 'NOT VERIFIED' else 'VERIFIED'}"
    )
    return [
        *([waiver] if waiver else []),
        f"gates before handback ready, at the PR's head {head or 'not shipped yet'} "
        "(full SHA: gate log's first line):",
        *long_gate,
        f'{verdict_box} (the Verifier: verdict {c.id} VERIFIED|"NOT VERIFIED")',
    ]
