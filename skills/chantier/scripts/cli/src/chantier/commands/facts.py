"""The facts of a CR for any agent: `chantier handoff`, and its events: `chantier log`."""

from __future__ import annotations

import argparse
from pathlib import Path

from chantier.board.crs import link_of
from chantier.commands import wait_view
from chantier.commands.carry import carry_reason, head_base
from chantier.commands.crs import (
    batch_cr,
    carry_at,
    cr_events,
    cr_worktree,
    grant_line,
    judged_gate,
    judged_verdict,
    last_verdict,
    short_head,
    work,
)
from chantier.commands.forge_base import is_stacked, stacked_read
from chantier.commands.stack_rows import branch_ref, shown_pr
from chantier.commands.stack_rows import stack_label as stack_label  # noqa: PLC0414 - re-exported
from chantier.commands.stack_rows import stack_lines as stack_lines  # noqa: PLC0414 - re-exported
from chantier.core import leases, no_pr
from chantier.core.batch import stale_epoch
from chantier.core.heads import gate_passed
from chantier.core.records import BatchRecord, CrEntry, EventRecord, round_limit
from chantier.core.releases import fix_apart, grant_of
from chantier.core.repo import Repo
from chantier.hub import journal
from chantier.lifecycle.stages import cr_directory
from chantier.playbook.lines import ci_lines, team_lines, timing_lines
from chantier.playbook.long_gate import load_long_gate
from chantier.plugin_files import (
    archive_path,
    cli_command,
    project_instructions,
    recorded_timing,
)
from chantier.rails import ENDED
from chantier.roles_data import load_roles
from chantier.stack_parts import validated_ids, validating_cr, waived_gate
from chantier.stack_words import state_word
from chantier.stacks import stack_base, start_base
from chantier.status.views import shown_title


def _place_base(
    d: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str] = frozenset()
) -> str:
    """The branch of the CR's place: in a stack batch, for a CR of the chain (the release too, a
    fix not), the base its row in `stack` prints (`stack_base`, planned); any other CR,
    `start_base`."""
    if is_stacked(d, c):
        return stack_base(d, c, repo, planned=True, landed=landed)
    return start_base(d, c, repo, landed)


def _base_of(d: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str]) -> str:
    """The `base <ref>` a CR's `worktree:` line ends with: the ref of the CR's place (the remote's
    default branch, or the branch it stands on). For a stacked CR with a PR, the PR's base read
    from the forge follows after `; `: nothing when equal, `PR on <ref>` when it differs, `PR base
    ? (not read from <link>: …)` when the read failed."""
    place = _place_base(d, c, repo, landed)
    line = f"base {branch_ref(repo, place)}"
    read = stacked_read(d, c)
    if read is None:
        return line
    branch, unread = read
    if branch is None:
        return f"{line}; PR {unread}"
    return line if branch == place else f"{line}; PR on {branch_ref(repo, branch)}"


def _record_alone(d: BatchRecord, c: CrEntry, landed: frozenset[str]) -> CrEntry:
    """The CR the record alone gives its start base from: a placed CR, or one taken (not placed)
    whose `start_on` owner is in `landed` or ended in the record, as it is; any other CR as a
    take gives it from the record, a queued copy with no `start_on`."""
    owner = next((x for x in d.crs if x.branch == c.start_on), None) if c.start_on else None
    gone = owner is not None and (owner.id in landed or owner.status in ENDED)
    if c.stacked or (c.status != "queued" and gone):
        return c
    return c.model_copy(update={"status": "queued", "start_on": None})


def _landed_line(d: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str]) -> list[str]:
    """The `base:` line, only when the CRs the forge shows merged changed the CR's start base: the
    branch the record alone gives is no base, its PR is merged, not recorded yet."""
    if not landed:
        return []
    # the record alone: a start base `take` fixed from the record is looked at again too
    plain = _place_base(d, _record_alone(d, c, landed), repo)
    if plain == _place_base(d, c, repo, landed):
        return []
    owner = next((x for x in d.crs if x.branch == plain), None)
    if owner is None or owner.id not in landed:
        return []
    return [
        f"base: not {owner.id}'s branch: the forge shows its PR {link_of(owner.pr)} merged, "
        f"not recorded yet (order merged {owner.id})"
    ]


def cr_facts(
    repo: Repo,
    batch: str,
    d: BatchRecord,
    c: CrEntry,
    landed: frozenset[str] | None = None,
) -> list[str]:
    """Everything an agent needs to work on a CR, on one screen (`unit_facts`), ended by the line
    naming the command that gives each of a Driver's agents its start."""
    facts = unit_facts(repo, batch, d, c, landed)
    at = next((i + 1 for i, x in enumerate(facts) if x.startswith("archive: ")), len(facts))
    return [
        *facts[:at],
        *_archive_rule(facts[at - 1 : at], c),
        *facts[at:],
        _workers_line(batch, c),
    ]


def _archive_rule(fact: list[str], c: CrEntry) -> list[str]:
    """The Driver's line under its `archive:` fact: what to do with the archive, said where it
    applies (a worker's brief holds the fact alone)."""
    if any(x.startswith("archive: in the PR at ") for x in fact):
        return [
            f"archive rule: before each `handback {c.id} ready`, commit at that path, with the "
            "change, `intake/`, `evidence/`, `01-intent.md`, `02-answers.md`, "
            "`03-change-spec.md`, `delivery.md` (what the PR delivers, from the body's summary, "
            "with the PR link once known) and `STATUS.md` as it stands; no `work/`, no log; "
            "current each round; a prototype: `help pr-extras`"
        ]
    if "archive: not in the PR" in fact:
        return [
            "archive rule: no archive in the worktree, no `.agents/changes/` path in the "
            "diff, no `delivery.md`"
        ]
    return []


def unit_facts(
    repo: Repo,
    batch: str,
    d: BatchRecord,
    c: CrEntry,
    landed: frozenset[str] | None = None,
) -> list[str]:
    """The facts of a CR that a worker's own brief holds. `landed`: the CRs the forge hub saw
    merged, from the journal (read here when the caller passes none)."""
    return (
        _cr_facts_head(repo, batch, d, c, landed)
        + team_lines(d)
        + ci_lines(d.playbook)
        + timing_lines(recorded_timing(d), d.host)
    )


def _workers_line(batch: str, c: CrEntry) -> str:
    """The `brief` command for the roles `roles.yaml` says a Driver starts, in the file's order."""
    started = ", ".join(r.name for r in load_roles() if "driver" in r.started_by)
    return f"workers: $CHANTIER brief <role> {c.id} --batch {batch} (roles: {started})"


def worker_writes(c: CrEntry, folder: Path) -> str:
    """A worker's `writes:` line: the CR's worktree, then its folder, both absolute."""
    return f"writes: {Path(c.worktree).as_posix()}; {folder.as_posix()}"


def _cr_facts_head(
    repo: Repo, batch: str, d: BatchRecord, c: CrEntry, landed: frozenset[str] | None
) -> list[str]:
    """The facts of a CR before the team, CI and timing lines: its title line to its gate log."""
    if landed is None:
        landed = journal.seen_merged(journal.read(repo.store, repo.changes)[0], d)
    folder = cr_directory(repo, c)
    found = project_instructions(repo)
    made = Path(c.worktree).is_dir()
    title = shown_title(repo.store, c.title, folder)
    lines = [
        f'{c.id} "{title}" ({c.kind}) {state_word(d, c, repo)} in batch {batch} ({d.mode})',
        f"cli: {cli_command(repo)} <command> --batch {batch}",
        "brief: `brief <role> <cr>` gives each role its card, the floor and its facts; the "
        "project's rules rank above them: `rules`",
        f"project instructions: {found.as_posix() if found else 'none'}",
        f"specification: {(folder / c.specification).as_posix()}",
        f"folder: {folder.as_posix()} (work/, evidence/)",
        f"work: {work(repo, c).as_posix()}",
        f"scratch: {(folder / 'work' / 'scratch').as_posix()}",
        f"worktree: {c.worktree} branch {c.branch} {_base_of(d, c, repo, landed)}"
        + ("" if made else "; not created yet: a Driver creates it first"),
        *_landed_line(d, c, repo, landed),
        *_external_lines(repo, c),
        f"PR: {shown_pr(c)}; head {short_head(c.head) or '-'}",
        f"rounds: {c.round} of {round_limit(d, c)}",
    ]
    lines += _status_lines(d, c)
    if wait_text := wait_view.wait_line(repo, d, c):
        lines.append(wait_text)
    if c.kind != "release":
        lines += _gate_lines(repo, batch, d, c)
    lines += _gate_log(folder)
    return lines


def _external_lines(repo: Repo, c: CrEntry) -> list[str]:
    """The clone and the archive, which only an external planning surface has."""
    if not repo.external:
        return []
    path = archive_path(repo, c)
    return [
        f"clone: {repo.clone.as_posix()} (`git -C` it to create the worktree)",
        f"archive: in the PR at {path}" if path else "archive: not in the PR",
    ]


def _status_lines(d: BatchRecord, c: CrEntry) -> list[str]:
    """What sets the CR apart: blocked, release grant, dependencies, fix, drafts, orders, notes."""
    lines = []
    if c.status == "blocked":
        lines.append(f"blocked: {c.blocked_reason}")
    if c.no_pr is not None:  # handed back with no PR: what its hand-back saw
        lines.append(f"no PR ({c.status}): {no_pr.summary(c)}")
    if c.kind == "release":
        lines.append(
            f"grant: {grant_line(grant_of(d, c))}; attempts {c.attempts}; "
            f"approvals unused: {'; '.join(c.approvals) or 'none'}"
        )
    if c.after:
        lines.append(
            f"after: {', '.join(c.after)} (in an ordered batch a release starts on the "
            "branch of the open CR under it; in a parallel one on the default branch once "
            "these are merged)"
            if c.kind == "release"
            else f"after: {', '.join(c.after)} (the base is the branch of the last one still open)"
        )
    if c.kind == "fix" and c.fix_for:
        lines.append(
            f"fix for {c.fix_for}: the release starts again once this merges"
            if fix_apart(d.crs, c)
            else f"fix for {c.fix_for}, which left the batch or was abandoned: an ordinary CR, "
            "the user merges it"
        )
    if c.drafts:
        lines.append("drafts: " + "; ".join(c.drafts))
    pending = [o for o in d.orders if not o.done and o.cr == c.id]
    if pending:
        lines.append(
            "orders pending: " + "; ".join(f"{o.id} {o.kind} {o.note}".rstrip() for o in pending)
        )
    lines += ["notes:"] + [f"  {n}" for n in c.notes[-10:]] if c.notes else ["notes: none"]
    return lines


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


def _carried_lines(
    repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord]
) -> tuple[str, str]:
    """For the gate box and the verdict box, `carried from <sha7> (clean rebase onto <base>)`
    when the pass or the verdict at an older head carries to this head (proved by git, as the
    hand-back does), else an empty string. Read only."""
    head = c.head
    if not head or not (c.worktree and Path(c.worktree).is_dir()):
        return "", ""
    wt = cr_worktree(c)
    mine = head_base(repo, d, c, wt, head)
    base = mine.branch if mine else stack_base(d, c, repo)
    out = []
    for key, j, have in (
        ("gate_from", judged_gate(events), gate_passed(events, head)),
        ("verdict_from", judged_verdict(events), last_verdict(events, head) == "VERIFIED"),
    ):
        done = carry_at(events, head, key)
        if done and not have:
            out.append(
                f"carried from {short_head(str(getattr(done, key)))} (clean rebase onto {base})"
            )
            continue
        what = "pass" if key == "gate_from" else "verdict"
        ok = j is not None and not have and carry_reason(wt, j, head, mine, what) is None
        out.append(
            f"carried from {short_head(j.origin)} (clean rebase onto {base})" if ok and j else ""
        )
    return out[0], out[1]


def _gate_lines(repo: Repo, batch: str, d: BatchRecord, c: CrEntry) -> list[str]:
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
    if carried[0] and not gate_passed(events, head) and not waived:
        long_gate = [f"  [x] long gate passed {carried[0]}"]
    verdict_box = (
        f"  [x] verdict VERIFIED {carried[1]}"
        if carried[1] and verdict != "VERIFIED"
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


def _gate_log(folder: Path) -> list[str]:
    gates = folder / "work" / "gates"
    logs = sorted(gates.glob("*.log")) if gates.is_dir() else []
    if not logs:
        return []
    tail = logs[-1].read_text(encoding="utf-8", errors="replace").splitlines()[-5:]
    return [f"last gate log {logs[-1].name}:"] + [f"  {ln}" for ln in tail]


def handoff(args: argparse.Namespace) -> list[str]:
    """The CR's facts, for any agent; changes nothing."""
    repo = Repo.find()
    batch, d, c = batch_cr(repo, args.cr, args.batch)
    stale_epoch(batch, d.foreman_epoch, args.epoch)
    if args.lease is not None:
        leases.renew_read(repo, batch, d, c.id, args.lease, what=f"handoff {c.id}")
        batch, d, c = batch_cr(repo, args.cr, args.batch)
    lines = cr_facts(repo, batch, d, c)
    if c.lease is not None:
        lines.append(leases.line(repo, c.id, c.lease))
    return lines


def log(args: argparse.Namespace) -> list[str]:
    """The CR's events, readable: what happened and when."""
    repo = Repo.find()
    batch, d, c = batch_cr(repo, args.cr, args.batch)
    stale_epoch(batch, d.foreman_epoch, args.epoch)
    leases.renew_read(repo, batch, d, c.id, args.lease, what=f"log {c.id}")
    lines = []
    for e in cr_events(repo, batch, c.id):
        rest = {
            k: v
            for k, v in e.to_data().items()
            if k not in {"t", "actor", "kind", "cr"} and v not in (None, "", [])
        }
        lines.append(
            f"{e.t} {e.actor} {e.kind}"
            + (" " + " ".join(f"{k}={v}" for k, v in rest.items()) if rest else "")
        )
    return lines or [f"no event for {c.id}"]
