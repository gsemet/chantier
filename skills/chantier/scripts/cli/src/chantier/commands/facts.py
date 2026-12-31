"""The facts of a CR for any agent: `chantier handoff`, and its events: `chantier log`."""

from __future__ import annotations

import argparse
from pathlib import Path

from chantier.board.crs import link_of
from chantier.commands import wait_view
from chantier.commands.crs import batch_cr, cr_events, grant_line, short_head
from chantier.commands.facts_gate import gate_lines
from chantier.commands.forge_base import is_stacked, stacked_read
from chantier.commands.holder import Holder, holder_of
from chantier.commands.stack_rows import branch_ref, shown_pr
from chantier.commands.stack_rows import stack_label as stack_label  # noqa: PLC0414 - re-exported
from chantier.commands.stack_rows import stack_lines as stack_lines  # noqa: PLC0414 - re-exported
from chantier.core import leases, no_pr, places
from chantier.core.batch import stale_epoch
from chantier.core.lease_line import lease_line
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import fix_apart, grant_of
from chantier.core.repo import Repo
from chantier.core.rounds import round_limit
from chantier.core.steering import shown_actor
from chantier.forge import journal
from chantier.lifecycle.stages import cr_directory
from chantier.playbook.lines import ci_lines, team_lines, timing_lines
from chantier.playbook.models import OPEN_MODEL_HOSTS
from chantier.plugin_files import (
    archive_path,
    cli_command,
    project_instructions,
    recorded_timing,
)
from chantier.pr_template import project_pr_template
from chantier.rails import ENDED
from chantier.roles_data import load_roles
from chantier.stack_words import state_word
from chantier.stacks import stack_base, start_base
from chantier.status import handover_words
from chantier.status.views import shown_title

UNTOLD = "--provider <provider> --offered <provider>/<model>"
UNTOLD_WHERE = "; provider and offered: your brief's `workers:` line, else `$CHANTIER host models`"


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


def cr_facts(  # noqa: PLR0913, PLR0917 - the CR, its batch and what only one caller knows
    repo: Repo,
    batch: str,
    d: BatchRecord,
    c: CrEntry,
    landed: frozenset[str] | None = None,
    told: str | None = None,
) -> list[str]:
    """Everything an agent needs to work on a CR, on one screen (`unit_facts`), ended by the line
    naming the command that gives each of a Driver's agents its start (`told`: its `--provider`
    and `--offered` words, known only to a Driver's brief)."""
    facts = unit_facts(repo, batch, d, c, landed)
    at = next((i + 1 for i, x in enumerate(facts) if x.startswith("archive: ")), len(facts))
    return [
        *facts[:at],
        *_archive_rule(facts[at - 1 : at], c),
        *facts[at:],
        *_elsewhere_line(c),
        *_template_line(repo, c),
        # nothing starts a study
        *([] if no_pr.is_study(c) else [_workers_line(batch, d, c, told)]),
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


def _elsewhere_line(c: CrEntry) -> list[str]:
    """The `elsewhere:` line of a CR whose Driver runs on another machine: it names the page
    that holds that Driver's rules."""
    if not c.environment:
        return []
    return [f"elsewhere: its Driver runs on {c.environment} (help remote-driver)"]


def _template_line(repo: Repo, c: CrEntry) -> list[str]:
    """The Driver's `template:` line: the PR template to use, for a CR that opens a PR (a
    release's PR keeps its own form)."""
    if c.kind == "release" or c.no_pr is not None or not no_pr.opens_pr(c):
        return []
    found = project_pr_template(repo)
    if found is None:
        return ["template: shipped (help pr-template pr-template-body)"]
    held = holder_of(repo, c)
    return [f"template: {held.inside_clone(repo, found) if held else found.as_posix()}"]


def unit_facts(
    repo: Repo,
    batch: str,
    d: BatchRecord,
    c: CrEntry,
    landed: frozenset[str] | None = None,
) -> list[str]:
    """The facts of a CR that a worker's own brief holds. `landed`: the CRs the forge reader saw
    merged, from the journal (read here when the caller passes none)."""
    return (
        _cr_facts_head(repo, batch, d, c, landed)
        + team_lines(d)
        + ci_lines(d.playbook)
        + timing_lines(recorded_timing(d), d.host)
    )


def worker_roles() -> list[str]:
    """The roles `roles.yaml` says a Driver starts, in the file's order."""
    return [r.name for r in load_roles() if "driver" in r.started_by]


def _workers_line(batch: str, d: BatchRecord, c: CrEntry, told: str | None) -> str:
    """The `brief` command a Driver copies for each of its workers, filling `<role>` alone: with
    the CR's live lease it records the worker's step, and on a host whose sessions say what they
    offer it carries those values, as placeholders when they are not known here."""
    words = f"$CHANTIER brief <role> {c.id} --batch {batch}"
    if c.lease is not None and not c.lease.ended:
        words += f" --lease {c.lease.n} --hold"
    where = ""
    if d.host in OPEN_MODEL_HOSTS:
        words += f" {told or UNTOLD}"
        where = "" if told else UNTOLD_WHERE
    return f"workers: {words} (roles: {', '.join(worker_roles())}{where})"


def worker_writes(repo: Repo, c: CrEntry, folder: Path) -> str:
    """A worker's `writes:` line: the CR's worktree, then its folder, both absolute."""
    if held := holder_of(repo, c):
        return f"writes: {held.worktree}; {held.files}"
    return f"writes: {Path(c.worktree).as_posix()}; {folder.as_posix()}"


def _cr_facts_head(
    repo: Repo, batch: str, d: BatchRecord, c: CrEntry, landed: frozenset[str] | None
) -> list[str]:
    """The facts of a CR before the team, CI and timing lines: its title line to its gate log."""
    if landed is None:
        landed = journal.seen_merged(journal.read(repo.store, repo.changes)[0], d)
    folder = cr_directory(repo, c)
    found = project_instructions(repo)
    held = holder_of(repo, c)
    at = held.files if held else folder.as_posix()
    rules = (held.inside_clone(repo, found) if held else found.as_posix()) if found else "none"
    title = shown_title(repo.store, c.title, folder)
    lines = [
        f'{c.id} "{title}" ({c.kind}) {state_word(d, c, repo)} in batch {batch} ({d.mode})',
        f"cli: {cli_command(repo)} <command> --batch {batch}",
        "brief: `brief <role> <cr>` gives each role its card, the floor and its facts; the "
        "project's rules rank above them: `rules`",
        f"project instructions: {rules}",
        f"specification: {at}/{c.specification}",
        f"folder: {at} (work/, evidence/)",
        f"work: {at}/work",
        f"scratch: {at}/work/scratch",
        _worktree_line(d, c, repo, landed),
        *_landed_line(d, c, repo, landed),
        *_external_lines(repo, c, held),
        f"PR: {shown_pr(c)}; head {short_head(c.head) or '-'}",
        f"rounds: {c.round} of {round_limit(d, c)}",
    ]
    lines += _status_lines(d, c)
    lines += handover_words.handoff_lines(c, cr_events(repo, batch, c.id))
    if wait_text := wait_view.wait_line(repo, d, c):
        lines.append(wait_text)
    if c.kind != "release" and no_pr.opens_pr(c):
        lines += gate_lines(repo, batch, d, c)
    if held is None:  # this machine's logs are not the Driver's
        lines += _gate_log(folder)
    return lines


def _worktree_line(d: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str]) -> str:
    """The CR's `worktree:` line: its branch and base; a recorded study with no PR had a detached
    worktree, with no branch."""
    if not no_pr.opens_pr(c):
        return f"worktree: {c.worktree} (detached: a study has no branch)"
    away = places.away(c)
    path, tail = (places.worktree_of(c), places.tail(c)) if away else (c.worktree, "")
    line = f"worktree: {path} branch {c.branch} {_base_of(d, c, repo, landed)}{tail}"
    made = places.seen(c) is not None if away else Path(c.worktree).is_dir()
    if made:
        return line
    if places.unknown(c):
        return f"{line}; {places.not_seen(c)}"
    return f"{line}; not created yet: a Driver creates it first"


def _external_lines(repo: Repo, c: CrEntry, held: Holder | None) -> list[str]:
    """The clone and the archive, which only an external planning surface has."""
    if not repo.external:
        return []
    folder = held.clone if held else repo.clone.as_posix()
    clone = f"clone: {folder} (`git -C` it to create the worktree)"
    if not no_pr.opens_pr(c):
        return [clone]  # no PR, so no archive
    path = archive_path(repo, c)
    return [clone, f"archive: in the PR at {path}" if path else "archive: not in the PR"]


def _status_lines(d: BatchRecord, c: CrEntry) -> list[str]:
    """What sets the CR apart: blocked, release grant, dependencies, fix, drafts, orders, notes."""
    lines = []
    if c.status == "blocked" and c.handover is None:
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
        lines.append(lease_line(repo, d, c.id, c.lease))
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
            f"{e.t} {shown_actor(e.actor)} {e.kind}"
            + (" " + " ".join(f"{k}={v}" for k, v in rest.items()) if rest else "")
        )
    return lines or [f"no event for {c.id}"]
