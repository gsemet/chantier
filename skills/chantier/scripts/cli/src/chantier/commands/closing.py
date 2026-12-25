"""`chantier pause` and `chantier close`."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import TYPE_CHECKING

from chantier.commands import tidy
from chantier.commands.batch_status import record_costs
from chantier.commands.close_archive import Closing, archive_and_delete, batch_files
from chantier.commands.close_cost import close_cost
from chantier.commands.cost.breakdown import cost_groups, cost_summary
from chantier.commands.cost.chief import chief_line
from chantier.commands.cost.pricing import TO_DATE
from chantier.commands.cost.sessions import cost_rows, foreman_uuid
from chantier.commands.leftover import left, way_back, way_out
from chantier.core import leases, places
from chantier.core.batch import check_epoch, require_epoch, resolve_batch
from chantier.core.batch_records import check_closable, number_of, read_retro
from chantier.core.clock import now
from chantier.core.ended import ABANDONED, DONE
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.git import branch_exists
from chantier.core.ids import normalize_batch
from chantier.core.records import LIVE, BatchRecord, CrEntry, read_batch_json, read_events
from chantier.core.repo import Repo
from chantier.history import unpriced_line
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock, cr_directory, stage_layout
from chantier.rails_idle import check_idle, close_command
from chantier.status.write import write_dashboard

if TYPE_CHECKING:
    from chantier.costs.endings import Ending


def record_pause(repo: Repo, b: RenderedBatch, trigger: str) -> list[str]:
    """The one place a pause is recorded, whoever pauses (`pause --epoch <n>`, or the end of the
    batch's last CR): the cost to date computed and recorded, the record set `paused`, a `pause`
    event naming its trigger. Returns the cost summary."""
    paused = now()
    try:
        rows = cost_rows(repo, b.record, b.record.host, foreman_uuid(b.record))
        record_costs(repo, b, rows)
        summary = [
            *cost_summary(
                b.record,
                rows,
                cost_groups(repo, b.id, rows, "cr"),
                cost_groups(repo, b.id, rows, "driver"),
                chief_line(repo, b.record),
            ),
            TO_DATE,
        ]
    except ChantierError as e:  # never a false $0.00
        summary = [f"Spent: unknown ({e})"]
    b.record.status = "paused"
    b.record.paused = paused
    b.record.summary = summary
    b.record.heartbeat_stopped = paused
    b.log("pause", None, trigger=trigger)
    return summary


def record_born_paused(b: RenderedBatch) -> None:
    """A batch opened with no CR is born paused: nothing to price, no steering transcript yet, so
    its spend stays unset (shown `none yet`, never $0.00)."""
    paused = now()
    b.record.status = "paused"
    b.record.paused = paused
    b.record.heartbeat_stopped = paused
    b.record.summary = ["Spent: none yet (no CR)"]
    b.log("pause", None, trigger="open, no CR")


def _pause_refusals(b: RenderedBatch, epoch: int | None) -> None:
    """What refuses a pause: a stale epoch, a batch already paused, or anything left in it (live,
    queued, not merged, an order pending, a stack driver recorded)."""
    check_epoch(b, epoch)
    batch = b.id
    if b.record.status == "paused":
        raise ChantierError(
            f"{batch} is already paused (at {b.record.paused}): "
            "`order add` adds work, the first `take` sets it running again, "
            "then `pause --epoch <n>` runs again"
        )
    live_ids = [c.id for c in b.record.crs if c.status in LIVE]
    pending = [o.id for o in b.record.orders if not o.done]
    queued = [c.id for c in b.record.crs if c.status == "queued"]
    open_ = [c.id for c in b.record.crs if c.status in {"ready", "blocked"}]
    if live_ids or pending or queued or open_ or b.record.stack_agent:
        raise ChantierError(
            f"cannot pause {batch}: live {', '.join(live_ids) or '-'}, "
            f"queued {', '.join(queued) or '-'}, "
            f"not merged {', '.join(open_) or '-'}, orders pending "
            f"{', '.join(pending) or '-'} (the Foreman ends each with "
            "`order done <O-k> --epoch <n>`), "
            f"stack driver {b.record.stack_agent or 'none'}"
        )


def pause(args: argparse.Namespace) -> list[str]:
    """The batch's end of work: its merged CRs' worktrees and branches are removed (outside the
    batch lock, as at the end of its last CR), then it is paused, and the cost to date is
    computed and printed; `close` prices the final one. A paused batch is not paused again:
    `order add` adds work, the first `take` sets it running, then `pause` runs again."""
    require_epoch(args.epoch, "pause --epoch <n>")
    repo = Repo.find()
    batch = resolve_batch(repo, args.batch)
    with RenderedBatch(repo, batch, actor="foreman") as b:
        _pause_refusals(b, args.epoch)
        seen = b.record  # the CR entries as checked; the lock writes nothing here
    lines, kept = tidy.clean_merged(repo, seen)
    with RenderedBatch(repo, batch, actor="foreman") as b:
        try:  # it may have changed while we cleaned
            _pause_refusals(b, args.epoch)
        except ChantierError as e:
            raise ChantierError("\n".join([*lines, str(e)]), e.code) from e
        summary = record_pause(repo, b, "pause --epoch")
    return [
        *lines,
        *kept,
        f"paused {batch}: cost to date below",
        f"report: {b.dir / 'STATUS.md'}",
        *summary,
    ]


def _close_target(
    repo: Repo, batch: str | None, stopped: list[str], unpriced: bool
) -> tuple[str, Path, BatchRecord]:
    """The batch `close` acts on: the project's one batch, named or not. One that is not paused is
    refused with what runs in it (less the agents `--stopped` declares), or with "`pause` first"."""
    folders = repo.batch_folders()
    batch = normalize_batch(batch) if batch else batch
    datas = {d: read_batch_json(repo.store, d / "batch.json") for d in folders}
    pick = [d for d in folders if not batch or datas[d].id == batch]
    if len(pick) != 1:
        raise ChantierError(
            f"close names one batch; batches: {', '.join(d.id for d in datas.values()) or 'none'}",
            EXIT_USAGE,
        )
    d = datas[pick[0]]
    if d.status != "paused":
        if rest := left(d):  # before `check_idle`: it counts these CRs among what runs
            out = way_out(d, rest, read_events(repo.store, pick[0]))
            raise ChantierError(
                f"cannot close {d.id}: {'; '.join(way_back(d, c) for c in rest)}; or send it out "
                f"({out}). Nothing was deleted.",
                EXIT_PRECONDITION,
            )
        check_idle(repo, d, stopped, unpriced)
        raise ChantierError(
            f"cannot close {d.id}: it is {d.status}, not paused; "
            "`pause --epoch <n>` comes first. Nothing was deleted.",
            EXIT_PRECONDITION,
        )
    return d.id, pick[0], d


def _held(batch: str, folder: Path) -> None:
    held = [
        f"{stage}/{p.name}"
        for stage in ("1-pending", "2-actives")
        for p in sorted((folder / stage).iterdir() if (folder / stage).is_dir() else [])
        if p.is_dir()
    ]
    if held:
        raise ChantierError(
            f"{batch} still holds {', '.join(held)} in 4-batch: nothing was deleted"
        )


def _apart_lines(batch: str, apart: list[Ending]) -> list[str]:
    """The other transcripts that run or cannot be read: a heading and one line each, none when
    there are none."""
    if not apart:
        return []
    head = (
        f"not agents of {batch}, not judged (no word needed; their calls are counted only "
        f"up to now): {len(apart)}"
    )
    return [head, *[f"- {e.text()}" for e in apart]]


def _here(c: CrEntry) -> str:
    """A dropped CR's `worktree <path> ` to remove; of one held elsewhere, only when this machine
    has it too."""
    if c.environment and not (c.worktree and Path(c.worktree).exists()):
        return ""
    return f"worktree {c.worktree} "


def _elsewhere(d: BatchRecord) -> list[str]:
    """What the close leaves on other machines: it reaches none of them."""
    held = [f"{c.id} on {c.environment}" for c in d.crs if c.environment]
    if not held:
        return []
    return [f"on other machines, nothing there was removed or stopped: {', '.join(held)}"]


def _to_remove(repo: Repo, d: BatchRecord) -> list[str]:
    """The dropped CRs' worktrees and branches, and what still exists of the merged and done
    CRs', never a done CR's kept with commits of its own (`_done_kept` names those)."""
    clone = repo.clone if repo.external else repo.root
    dropped = [
        f"{c.id} (dropped) {_here(c)}branch {c.branch}"
        for c in d.crs
        if c.status == "cancelled" and not c.moved_to()
    ]
    for c in d.crs:  # a merged CR's leftovers: the worktree folder, the branch, what still exists
        if c.status not in {"merged", DONE} or tidy.done_kept(repo, c):
            continue
        left = [
            *([f"worktree {c.worktree}"] if c.worktree and Path(c.worktree).exists() else []),
            *([f"branch {c.branch}"] if branch_exists(c.branch, clone) else []),
        ]
        if left:
            dropped.append(f"{c.id} ({c.status}) {' '.join(left)}")
    return dropped


def _done_kept(repo: Repo, d: BatchRecord) -> list[str]:
    """The done CRs whose worktree and branch stay (`tidy.done_kept`): named on a line of their
    own, never among the leftovers to remove."""
    kept = [
        f"{c.id} worktree {places.shown(c) or 'none'} branch {c.branch or 'none'} ({why})"
        for c in d.crs
        if (why := tidy.done_kept(repo, c))
    ]
    return [f"kept, done with commits of their own: {'; '.join(kept)}"] if kept else []


def _kept(repo: Repo, d: BatchRecord) -> list[str]:
    """The CRs `order drop` moved to the backlog or the next batch (`3-ready`): they keep their
    work, nothing on their line is removed. A folder that has moved on since (triaged, added
    again) says so."""
    kept = []
    for c in d.crs:
        to = c.moved_to()
        if not to:
            continue
        here = bool(c.path) and repo.planning_path(str(c.path), "recorded CR path").is_dir()
        folder = f"{c.path}" if here else f"moved since from {to}"
        pr = c.shown_pr() or "none"
        kept.append(f"{c.id} ({folder}) worktree {places.shown(c)} branch {c.branch} PR {pr}")
    return kept


def _abandoned(d: BatchRecord) -> list[str]:
    """The abandoned releases keep their branch and worktree: nothing of theirs is removed."""
    kept = [
        f"{c.id} worktree {places.shown(c) or 'none'} branch {c.branch or 'none'} "
        f"PR {c.shown_pr() or 'none'}"
        for c in d.crs
        if c.status == ABANDONED
    ]
    return [f"kept, abandoned releases: {'; '.join(kept)}"] if kept else []


def _live_lease_lines(repo: Repo, d: BatchRecord) -> list[str]:
    """On Claude Code the transcripts judge what runs; a live lease is shown beside them, never a
    cause."""
    if d.host in ("copilot", "t3code"):
        return []
    units = [(c.id, c.lease) for c in d.crs] + [(o.id, o.lease) for o in d.orders]
    units.append(("stack", d.stack_lease))
    lines = [
        leases.line(repo, unit, lease)
        for unit, lease in units
        if lease is not None and leases.liveness(repo, unit, lease).state == leases.LIVE
    ]
    return [f"live leases, beside the transcripts: {'; '.join(lines)}"] if lines else []


def _closing(
    repo: Repo,
    batch: str,
    folder: Path,
    d: BatchRecord,
    how: tuple[list[Ending], list[Ending], argparse.Namespace],
) -> tuple[Closing, list[str]]:
    """What `close` acts on, and the lines it prints after those of the `Closing`; `how`: the
    transcripts declared stopped, the other transcripts that run or cannot be read, listed apart
    and never judged, and the command's own words (`--unpriced`, `--stopped`)."""
    stopped, apart, args = how
    done = stage_layout(repo)["done"]
    archived = [
        (c, cr_directory(repo, c)) for c in d.crs if c.path and cr_directory(repo, c).parent == done
    ]
    dropped = _to_remove(repo, d)
    check_closable(repo, number_of(batch))
    rows, summary, receipt, unknown, meta = close_cost(repo, batch, d, stopped, args)
    k = Closing(
        repo,
        batch,
        folder,
        d,
        rows,
        archived,
        batch_files(folder),
        read_retro(repo.store, folder),
        summary,
        stopped,
        receipt,
        unknown,
        meta,
    )
    tail = [
        "the trashed CRs and the merged and done CRs' leftovers, to remove on the same word where "
        f"they still exist (`git {'-C ' + repo.clone.as_posix() + ' ' if repo.external else ''}"
        "worktree remove --force`, `git branch -D`; for a folder git no longer knows, "
        f"`git worktree prune` once it is deleted): {'; '.join(dropped) or 'none'}",
        f"kept, moved out with their work: {'; '.join(_kept(repo, d)) or 'none'}",
        *_elsewhere(d),
        *_abandoned(d),
        *_done_kept(repo, d),
        *_apart_lines(batch, apart),
        *_live_lease_lines(repo, d),
        "final cost, up to now (nothing runs):",
        *summary,
    ]
    return k, tail


def _yes_command(args: argparse.Namespace) -> str:
    flags = ["--unpriced"] if args.unpriced else []
    return close_command(args.stopped or [], *flags, "--yes")


def close(args: argparse.Namespace) -> tuple[list[str], int]:
    """The batch's own files go, its `retro.md` after it is kept in the batch's record
    (`5-archives/batches/batch-NN.md`, with the Completion table and the final cost, beside
    `batch-NN.json`), and its merged CRs move from `3-done` to `5-archives`: the Chief
    of Staff shows the user what would happen, with the dropped CRs' worktrees and branches it
    removes itself on the same word, and passes `--yes`. Without it, nothing is touched. It
    refuses while anything runs or `1-pending` or `2-actives` holds a CR, with or without `--yes`,
    and it prices the batch up to now: this is the final cost, printed either way. On every host
    it refuses when the final cost cannot be priced (`final_rows`), naming the cause and what to
    do; calls of a model with no price make it a floor, printed with them. `--unpriced`, on the
    user's yes only, passes that refusal, and the stop on a subagent's `.meta.json` that cannot
    be read, and closes with the cost unknown (`close_cost`, `closed_unpriced` in the record;
    only the Chief of Staff's line unknown when the rest can be priced); it is refused on a
    batch whose cost can be priced.

    Whether anything runs is read from the batch's record and from the end of the Claude
    transcripts of the agents the batch holds (the current Foreman, and each id `agents set`
    recorded and did not clear), never from a file's age: an agent that handed back has ended, one
    that waits on a tool call or has a step under way runs, and a transcript that cannot be read
    (a held id with no transcript included) refuses; each refusal names the agent and the file.
    The session's other subagents (grill, spec, critics, Drivers already replaced, a Driver's own
    subagents) and the replaced Foremans never block: those still running or unreadable are
    listed apart before the final cost, which counts their calls only up to now. An agent held
    that stopped without its hand-back (an app restart, the user's stop) reads as running, and
    its transcript may be gone or unreadable: `--stopped NAME` (repeatable), on the user's word
    only, passes it, but not one that cannot be read while its unit holds a live lease. It is
    refused for a name that is no held agent, or one that ended. Nothing else is passed. With
    `--yes` the declaration is kept in the batch's record (`stopped_agents` in `batch-NN.json`,
    a line under Cost in `batch-NN.md`), with no path when a declared transcript cannot be read
    or a `.meta.json` was passed; the listed transcripts are never recorded."""
    repo = Repo.find()
    stopped = args.stopped or []
    with changes_lock(repo):
        named = args.batch or os.environ.get("CHANTIER_BATCH")
        batch, folder, d = _close_target(repo, named, stopped, args.unpriced)
        declared, apart = check_idle(repo, d, stopped, args.unpriced)
        _held(batch, folder)
        k, tail = _closing(repo, batch, folder, d, (declared, apart, args))
        if not args.yes:
            return [*k.preview(), *tail, f"ask the user, then `{_yes_command(args)}`"], 0
        archive_and_delete(k)
        write_dashboard(repo, stage_layout(repo))
    return [
        f"closed {batch}: its files are deleted, {len(k.archived)} CRs archived",
        *k.done_lines()[1:],
        *tail,
        *([unpriced_line(k.unknown)] if k.unknown else []),
    ], 0
