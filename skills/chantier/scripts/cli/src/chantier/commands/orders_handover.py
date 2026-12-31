"""`order handover` and `order return`: the user takes a CR from its Driver, works on it in its
worktree, and gives it back. Both read the worktree and git, and write neither."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chantier import host_rows
from chantier.commands.carry import head_base
from chantier.commands.crs import dirty_files, short_head, work
from chantier.commands.msg import NOT_DELIVERED, delivered, steering_of, tell
from chantier.commands.orders_word import Word, target
from chantier.core import handover as handed
from chantier.core import places
from chantier.core.batch import Batch
from chantier.core.clock import now
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.handover_record import Handover
from chantier.core.records import BatchRecord, CrEntry, read_events
from chantier.core.repo import Repo
from chantier.core.rounds import round_limit
from chantier.core.waits import open_counted, what
from chantier.lifecycle.stages import cr_directory
from chantier.plugin_files import cli_command, detect_host
from chantier.rails import is_held, is_parked
from chantier.rails_round import worktree_print
from chantier.status.handover_words import RETURNED

PAUSED_DRIVER = "message-paused-driver"  # the host row: how the user's session reaches the Driver
NOTE_GLOB = "handover-*.md"


def _refuse(word: str, cr_id: str, text: str) -> ChantierError:
    return ChantierError(f"order {word}: {cr_id} {text}", EXIT_PRECONDITION)


def _no_worktree_here(c: CrEntry) -> str:
    """Why the user cannot work in the CR's worktree on this machine; empty when they can."""
    if places.away(c):  # its worktree is on the other machine: not while that Driver has it
        return f"is with a Driver on {c.environment}: a CR held elsewhere is not handed over"
    if not c.worktree or not Path(c.worktree).is_dir():
        return "has no worktree yet: nothing to take over yet"
    return ""


def _check_takeable(c: CrEntry) -> None:
    """The refusals of `order handover`, each naming the way out; nothing written."""
    h = c.handover
    why = ""
    if c.kind == "release":
        why = "is a release CR: none: its irreversible steps keep their own approvals"
    elif h is not None:
        why = f"is already handed over (order {h.order}): `order return {c.id}` gives it back"
    elif is_held(c):
        why = f"is held (order {c.held}): `order unhold {c.id}` first"
    elif is_parked(c):
        why = "is parked: clear its wait first (`wait clear`, then `take`)"
    elif c.status == "queued":
        why = "is queued: nothing to take over yet"
    elif c.status == "ready":
        why = f'is ready: take it back first (`take {c.id} --note "..."`)'
    elif c.status not in ("working", "blocked"):
        why = f"is {c.status}: nothing to take over"
    else:
        why = _no_worktree_here(c)
    if why:
        raise _refuse("handover", c.id, why)


def _spec_sha(repo: Repo, c: CrEntry) -> str:
    try:
        data = (cr_directory(repo, c) / c.specification).read_bytes()
    except OSError:
        return ""
    return hashlib.sha256(data).hexdigest()[:16]


def _notes(repo: Repo, c: CrEntry) -> list[str]:
    return sorted(p.name for p in work(repo, c).glob(NOTE_GLOB))


def _last_agent(b: Batch, c: CrEntry) -> str | None:
    """The CR's Driver, the last one the events name when the steering session cleared it."""
    if c.agent:
        return c.agent
    events = read_events(b.repo.store, b.dir)
    found = (e.agent for e in reversed(events) if e.kind == "agent" and e.cr == c.id and e.agent)
    return next(found, None)


def handover(w: Word) -> list[str]:
    """`order handover <cr>`: from `working` the pause is asked of the Driver and given by `order
    done`; a `blocked` CR has no Driver at work and is given at once. `--unreachable` adds its
    mark to the open handover and records no order."""
    b, c = w.b, target(w)
    if w.unreachable:
        return _unreachable(w, c)
    _check_takeable(c)
    asked = c.status == "working"
    record = Handover(
        order=w.order_id,
        t=now(),
        from_status=c.status,
        from_reason=c.blocked_reason,
        **worktree_print(Path(c.worktree)),
        spec_sha=_spec_sha(b.repo, c),
        agent=_last_agent(b, c),
        given=None if asked else now(),
        notes=_notes(b.repo, c),
    )
    c.handover = record
    handed.suspend(c, w.order_id)
    b.touch(c, status="blocked", blocked_reason=f"handover: {w.order_id}")
    c.clear_phase()
    b.log("handover", c.id, order=w.order_id, **{"from": record.from_status})
    w.pending = asked
    state = (
        f"requested: the CR is given once its Driver has paused and `order done {w.order_id}` is "
        "recorded"
        if asked
        else "given at once: no Driver is at work on it"
    )
    send = (
        f"for the steering session: [foreman→driver {c.id}] pause handover: {w.order_id}, then "
        f"`order done {w.order_id} --epoch <n>` on its `paused:` answer"
    )
    return [
        f"{c.id} handed over to the user (order {w.order_id}), {state}",
        *([send] if asked else []),
        *_block(b, c, record),
    ]


def _unreachable(w: Word, c: CrEntry) -> list[str]:
    h = c.handover
    if h is None:
        raise _refuse("handover", c.id, f"has no open handover: `order handover {c.id}` first")
    why = w.note.strip() or "no answer"
    h.unreachable = why
    w.b.touch(c)
    w.b.log("unreachable", c.id, order=h.order, note=why)
    w.unchanged = True
    return [f"{c.id}: Driver unreachable, recorded on handover {h.order}: {why}"]


def _reach(b: Batch, c: CrEntry, h: Handover) -> str:
    """How the user's session reaches the paused Driver on the batch's host."""
    read = f"read `handoff {c.id}` and `log`"
    if h.agent is None:
        return f"no Driver to ask: {read}"
    rows = host_rows.load_rows(b.record.host or detect_host())
    row = next((r for r in rows if r.capability == PAUSED_DRIVER), None)
    return f"{h.agent}; {' '.join(row.means)}" if row else f"{h.agent}, not reachable: {read}"


def _block(b: Batch, c: CrEntry, h: Handover) -> list[str]:
    """What the user pastes into the session where they will work."""
    repo = b.repo
    folder = cr_directory(repo, c)
    return [
        "Paste this into the session where you will work:",
        f"You take over {c.id} {c.title!r} (chantier handover {h.order}).",
        f"worktree: {Path(c.worktree).as_posix()}, branch {c.branch}",
        f"CR folder: {folder.as_posix()}",
        f"specification: {(folder / c.specification).as_posix()}",
        f"Driver: {_reach(b, c, h)}",
        f"CLI ($CHANTIER): {cli_command(repo)} <command> --batch {b.id}",
        f"Read `$CHANTIER help cr-handover` first, and write only once `handoff {c.id}` says the "
        "CR is given.",
    ]


def given(b: Batch, c: CrEntry) -> str:
    """`order done` of a handover: the Driver has paused. The worktree's print is read again, so
    what the Driver left is what the return compares."""
    h = c.handover
    assert h is not None
    h.given = now()
    seen = worktree_print(Path(c.worktree))
    h.wt_head, h.wt_state = seen.get("wt_head"), seen.get("wt_state")
    b.touch(c)
    return f"{c.id} is given to the user: the Driver has paused"


@dataclass
class _Found:
    """What `order return` read of the worktree and git."""

    head: str | None = None
    commits: list[str] = field(default_factory=list)
    pushed: str | None = None
    note: str | None = None
    not_checked: str = ""


def _read_work(repo: Repo, d: BatchRecord, c: CrEntry, h: Handover) -> _Found:
    """The refusals of `order return` that git answers, then the commits between."""
    wt = Path(c.worktree) if c.worktree else None
    if wt is None or not wt.is_dir():
        return _Found(not_checked="not checked: the worktree is not on this machine")
    seen = worktree_print(wt)
    if dirty_files(wt) and seen["wt_state"] != h.wt_state:
        raise _refuse(
            "return", c.id, "has uncommitted work in its worktree: commit or remove it first"
        )
    head = seen["wt_head"]
    ref = f"refs/remotes/{repo.config['remote']}/{c.branch}"
    pushed = git("rev-parse", "--verify", "--quiet", ref, cwd=wt, check=False) or None
    fresh = [n for n in _notes(repo, c) if n not in h.notes]
    note = (work(repo, c) / fresh[-1]).as_posix() if fresh else None
    found = _Found(head=head, pushed=pushed, note=note)
    if head == h.wt_head:
        return found
    if pushed != head:
        raise _refuse(
            "return",
            c.id,
            f"head {short_head(head)} is not the pushed head of {c.branch}: push it first "
            "(`git push`, `--force-with-lease` after a rebase)",
        )
    if note is None:
        path = work(repo, c).as_posix()
        raise _refuse(
            "return",
            c.id,
            f"head moved and no handover note was written since the handover: write "
            f"{path}/handover-<YYYYMMDD-HHMM>.md (what you added or changed, why, and where it "
            "departs from the specification)",
        )
    base = head_base(repo, d, c, wt, head)
    out = ["--not", base.sha] if base else []
    log = git("log", "--format=%h %s", f"{h.wt_head}..{head}", *out, cwd=wt, check=False)
    found.commits = log.splitlines()
    return found


def give_back(w: Word) -> list[str]:
    """`order return <cr>`: the suspended lease ends, the CR reads blocked and is taken again
    by a new Driver; every proof is owed again."""
    b, c = w.b, target(w)
    h = c.handover
    if h is None:
        raise _refuse(
            "return", c.id, f"is not handed over: nothing to give back (`order handover {c.id}`)"
        )
    found = _read_work(b.repo, b.record, c, h)
    changed = _spec_sha(b.repo, c) != h.spec_sha
    handed.close(b.record, c)
    waived = c.gate_waiver is not None and _number(c.gate_waiver.order) < _number(h.order)
    if waived:
        c.unset("gate_waiver")
    cleared = _clear_waits(b, c, w.order_id)
    b.touch(c, status="blocked", blocked_reason=f"{RETURNED} order {w.order_id}")
    c.clear_phase()
    extra: dict[str, Any] = {"not_checked": found.not_checked} if found.not_checked else {}
    b.log(
        "return",
        c.id,
        order=w.order_id,
        handover=h.order,
        head_before=h.wt_head,
        head_after=found.head,
        commits=found.commits,
        pushed=found.pushed,
        handover_note=found.note,
        spec_changed=changed,
        **extra,
    )
    return [*_returned_lines(b, c, w, h, found, changed, waived), *cleared]


def _number(order: str) -> int:
    """`O-12` is 12: orders are numbered as they are given."""
    return int(order.removeprefix("O-"))


def _clear_waits(b: Batch, c: CrEntry, order: str) -> list[str]:
    """A returned CR is takeable at once: no wait of before stays open on it."""
    found = open_counted(c)
    for wait in found:
        wait["cleared_at"], wait["cleared_by"] = now(), f"return {order}"
        b.log("wait", c.id, action="clear", wait=wait["id"])
    if found:
        c.waits = [*c.waits]
    return [f"wait cleared by the return: {what(wait)}" for wait in found]


def _returned_lines(  # noqa: PLR0913, PLR0917 - the order, the handover and what was read
    b: Batch, c: CrEntry, w: Word, h: Handover, found: _Found, changed: bool, waived: bool
) -> list[str]:
    out = [
        f"{c.id} returned (order {w.order_id}): handover {h.order} is over; it reads blocked, "
        f"`returned: order {w.order_id}`, takeable at once, a slot permitting"
    ]
    if found.not_checked:
        out.append(found.not_checked)
    elif found.head != h.wt_head:
        out.append(f"head {short_head(h.wt_head)} -> {short_head(found.head)}")
        out += [f"  {line}" for line in found.commits]
        out.append(f"handover note: {found.note}")
        if not changed:
            out.append(
                "the specification is unchanged though the head moved: are the note's additions "
                "in it?"
            )
    out.append("proofs: the long gate, the verdict and the reviews are all owed again")
    if waived:
        out.append("the gate waiver of before the handover is dropped: the gate is owed")
    limit = round_limit(b.record, c)
    if c.round >= limit:
        out.append(
            f"rounds: {c.round} of {limit} used: `order rounds {c.id} --note <n>` before a new "
            "Driver can start one"
        )
    out.append(
        f"steering: stop the old Driver if it still runs, `agents set {c.id} - --epoch <n>`, then "
        f'`take {c.id} --note "resume: handover {h.order} returned" --epoch <n>`'
    )
    return out


def told(repo: Repo, d: BatchRecord, kind: str, c: CrEntry, oid: str) -> list[str]:
    """After the locks: the line to the steering session, and the word to send it by hand when no
    watcher carries it."""
    if kind == "return":
        text = f"order {oid}: the user gives {c.id} back; take it again with a new Driver"
    elif c.handover is not None and c.handover.given:
        text = f"order {oid}: the user takes {c.id} over; no Driver is at work on it"
    else:
        text = (
            f"order {oid}: the user takes {c.id} over; send `pause handover: {oid}` to its "
            f"Driver, then `order done {oid}`"
        )
    tell(repo, d, c.id, kind, text)
    if delivered(repo, steering_of(d)[1]):
        return []
    return [NOT_DELIVERED, f"send by hand: [site-manager→foreman] order {oid}: {kind} {c.id}"]
