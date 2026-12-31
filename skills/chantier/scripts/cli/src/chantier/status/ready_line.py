"""The two lines `status` adds for the steering session: one `handed back:` line for each CR
handed back ready, and the `batch:` line with the batch's state. Both are read from the record,
the events and the host's view of the Drivers; the agent copies them and judges nothing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.commands.batch_status_orders import ended_unrecorded
from chantier.commands.crs import Across
from chantier.core import no_pr, observation
from chantier.core.ended import ENDED
from chantier.core.heads import carry_at, last_verdict
from chantier.core.records import (
    BatchRecord,
    CrEntry,
    EventRecord,
)
from chantier.core.releases import grant_of, releases
from chantier.core.repo import Repo
from chantier.core.rounds import ESCALATED_ROUNDS, max_rounds, rounds_cap
from chantier.lifecycle.stages import cr_slug
from chantier.plugin_files import skill_dir
from chantier.rails import held, spent_text
from chantier.stack_parts import grant_told
from chantier.stack_read import gaps
from chantier.stack_words import PR_IN_DRAFT, do_not_merge, held_reason, ready_word
from chantier.status.gate import gate_view, owes_local_run
from chantier.status.words import READY_ICON, shape_word, steering_word

OPEN_GATE = ("none", "queued", "running", "failed")
GRANT = "; under the grant: the release/fix PR of {} (steering session)"


def _steering(d: BatchRecord) -> str:
    return "the Site Manager" if d.steering == "direct" else "the Foreman"


def _driver_live(repo: Repo, d: BatchRecord, c: CrEntry, stopped: set[str]) -> bool:
    """The CR's Driver is shown live: an agent is recorded, the host reports it neither stopped
    nor ended. Copilot cannot read either, so no Driver is shown live there."""
    if not c.agent or d.host in ("copilot", "t3code") or c.agent in stopped:
        return False
    return not ended_unrecorded(repo, d, c.agent)


def _carried_result(g: dict[str, Any]) -> str:
    """A carried pass: `passed`, unless it came across CRs it did not hold."""
    across = Across(tuple(g["owed_across"]), g["across_unread"] or "")
    if g["owes_run"]:
        return f"not run ({across.carried_words(g['head'])})"
    return str(g["text"]) if across else f"passed (carried from {g['head']})"


def _result(g: dict[str, Any]) -> str:
    state = g["state"]
    if state == "passed":
        return "passed"
    if state == "carried":
        return _carried_result(g)
    if state == "failed":
        return "failed"
    if state == "exempt":
        return f"exempt: {g['waiver']}"
    if state == "waived":
        return str(g["text"])
    return "not run" + {"queued": " (queued)", "running": " (running)"}.get(state, "")


def gate_owed(
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord], stopped: set[str]
) -> str | None:
    """`<who>` of a ready CR whose long gate at its head is open, owed over what its carried pass
    crossed, or left to a local run by `--no-gate`, else None (none for a CR handed back with no
    PR: nothing is delivered)."""
    if c.status != "ready" or not c.head or no_pr.findings_ready(c):
        return None
    g = gate_view(repo, d, c, events)
    open_gate = g["state"] in OPEN_GATE or g["owes_run"]
    if not (open_gate or owes_local_run(repo, d, c, events)):
        return None
    return "its Driver" if _driver_live(repo, d, c, stopped) else _steering(d)


def verdict_owed(c: CrEntry, events: list[EventRecord]) -> bool:
    """A ready CR's head has no verdict VERIFIED: neither the last verdict recorded there is
    VERIFIED nor a verdict was carried to it (the test `next` makes). A release CR with a PR
    needs none, nor a CR handed back with no PR (its hand-back's verdict is shown, never owed).
    Read from the events only: no git, no forge."""
    if (
        c.status != "ready"
        or not c.head
        or (c.kind == "release" and c.pr)
        or no_pr.findings_ready(c)
    ):
        return False
    mine = [e for e in events if e.cr == c.id]
    if last_verdict(mine, c.head) == "VERIFIED":
        return False
    return carry_at(mine, c.head, "verdict_from") is None


def owed(  # noqa: PLR0913, PLR0917 - the record, the events, the host's view and the ask's cut
    repo: Repo,
    d: BatchRecord,
    c: CrEntry,
    events: list[EventRecord],
    stopped: set[str],
    local_run: bool = True,
) -> list[str]:
    """What a ready CR owes before its merge; without `local_run`, not the local run a
    `--no-gate` hand-back leaves owed (an ask words it only when the project's rules ask one)."""
    items = []
    if c.head and owes_local_run(repo, d, c, events):
        if local_run:
            items.append(
                f"its local run at {c.head[:7]}, if the project's rules ask one "
                "(handed back --no-gate)"
            )
    elif (who := gate_owed(repo, d, c, events, stopped)) and c.head:
        items.append(f"its long gate passes at {c.head[:7]} ({who})")
    if verdict_owed(c, events) and c.head:
        items.append(f"no verdict VERIFIED at {c.head[:7]}")
    items += [
        f"{o.id} {o.kind} is applied ({_steering(d)})"
        for o in d.orders
        if o.cr == c.id and not o.done and not o.applied
    ]
    return items


def findings_line(d: BatchRecord, c: CrEntry) -> str:
    """The `handed back:` line of a CR handed back with no PR: where its findings are, the
    verdict, the number of its own commits, the CRs above that hold them, the PR, and the order
    that accepts it."""
    name = f"{c.id} {cr_slug(Path(c.path or '').name)}".rstrip()
    word = no_pr.findings_words(c)
    seen = c.no_pr
    findings = f" | findings: {seen.findings}" if seen and seen.findings else ""
    items = [
        f"{o.id} {o.kind} is applied ({_steering(d)})"
        for o in d.orders
        if o.cr == c.id and not o.done and not o.applied
    ]
    owes = f" | owed before the acceptance: {'; '.join(items)}" if items else ""
    shown = "each warning" if no_pr.is_study(c) else "the verdict and each warning"
    return (
        f"handed back: {READY_ICON[no_pr.FINDINGS_READY]} {word} {name} no PR{findings} | "
        f"{no_pr.summary(c)}{owes} | show the user {shown}, then "
        f'`order accept {c.id} --note "<the user\'s words>"` (`help no-pr-accept`)'
    )


def _line(
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord], stopped: set[str]
) -> str:
    if no_pr.findings_ready(c):
        return findings_line(d, c)
    word = ready_word(d, c, repo) or PR_IN_DRAFT
    name = f"{c.id} {cr_slug(Path(c.path or '').name)}".rstrip()
    line = f"handed back: {READY_ICON.get(word, '🟤')} {word} {name} {c.shown_pr() or 'no PR yet'}"
    if word == PR_IN_DRAFT:
        line += f" | do not merge: {do_not_merge(d, c, repo)}"
    elif reason := held_reason(d, c):
        line += f" | do not merge: {reason}"
    elif c.kind == "release" and (told := grant_told(d, c)):
        line += f" | {told}"
    if found := gaps(events, c):
        line += f" | gaps: {found}"
    if items := owed(repo, d, c, events, stopped):
        line += f" | owed before the merge: {'; '.join(items)}"
    if c.head:
        line += f" | long gate {c.id} at {c.head[:7]}: {_result(gate_view(repo, d, c, events))}"
    return line + " | `help merge`"


def ready_line(
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord], stopped: set[str]
) -> str:
    """The `handed back:` line of one CR handed back ready (`status --since`)."""
    return _line(repo, d, c, events, stopped)


def ready_lines(
    repo: Repo, d: BatchRecord, events: list[EventRecord], stopped: set[str]
) -> list[str]:
    """One `handed back:` line for each CR whose record status is `ready`, in the rows' order."""
    ready = sorted((c for c in d.crs if c.status == "ready"), key=lambda c: c.order)
    return [_line(repo, d, c, events, stopped) for c in ready]


def _grant_clause(d: BatchRecord) -> str:
    """The unfinished releases that carry a grant, and what the user is told about each whose
    release PR it lets the steering session merge."""
    found = [
        (r, g)
        for r in releases(d.crs)
        if r.status not in ENDED and (g := grant_of(d, r)) and (g.autonomous > 0 or g.fixes)
    ]
    if not found:
        return ""
    under = GRANT.format(", ".join(r.id for r, _ in found))
    return under + "".join(f"; {told}" for r, _ in found if (told := grant_told(d, r)))


def batch_line(repo: Repo, d: BatchRecord, events: list[EventRecord], stopped: set[str]) -> str:
    """The `batch:` line: the shape, the slots, who steers, the limits, the budget, who owes the
    long gate and who merges."""
    crs = sorted(d.crs, key=lambda c: c.order)
    own = ", ".join(f"{c.id} {c.rounds}" for c in crs if (c.rounds or 0) > rounds_cap(d))
    rounds = f"rounds {max_rounds(d)} + {ESCALATED_ROUNDS} escalated" + (f" ({own})" if own else "")
    spent = spent_text(d)
    budget = (
        f"budget {spent} of ${d.budget_usd:g}" if d.budget_usd else f"budget none (spent {spent})"
    )
    owes = [f"{c.id} ({w})" for c in crs if (w := gate_owed(repo, d, c, events, stopped))]
    under = _grant_clause(d)
    # another machine can read no path of this one, and its brief holds the floor whole
    floor = (
        "in your brief"
        if observation.environment()
        else f"{skill_dir().as_posix()}/references/floor.md"
    )
    return (
        f"batch: shape {shape_word(d.mode)}; slots {len(held(d))}/{d.slots}; "
        f"steering {steering_word(d.steering)}; {rounds}; {budget}; "
        f"long gate owed: {', '.join(owes) or 'none'}; merges: the user{under}"
        f"; floor: {floor} (after a compaction, run your brief again)"
    )
