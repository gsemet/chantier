"""The Driver's `note` and `phase`: what it records in its CR's state between rounds, and the one
function by which a command that starts a step records its phase."""

from __future__ import annotations

import argparse
from pathlib import Path

from chantier.commands import carried, place
from chantier.commands.brief_parts import refuse
from chantier.commands.chain_check import chain_base_lines, off_chain_lines
from chantier.commands.context_size import driver_context_line
from chantier.commands.crs import batch_cr
from chantier.commands.leases import hold_claimed, refuse_hold
from chantier.core import handover, leases, observation, places
from chantier.core.batch import Batch, check_epoch, find_cr_batch
from chantier.core.clock import now
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.phases import PHASE_DETAIL_MAX, PHASES
from chantier.core.records import LIVE, CrEntry, Lease
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch
from chantier.roles_data import Role


def note(args: argparse.Namespace) -> list[str]:
    """A Driver's or worker's line in the CR's state: what was done or found, shown in its
    STATUS.md. `--draft <path>` names a file the user reviews and edits in place."""
    repo = Repo.find()
    text = " ".join(args.text).strip()
    if not text and not args.draft:
        raise ChantierError("note <cr> <text> | note <cr> --draft <path>", EXIT_USAGE)
    held = []
    if args.draft and observation.environment() is not None:  # a Driver elsewhere sends the file
        held = carried.prepare(repo, args, f"note {args.cr}", pushed=False, draft=True)
    with RenderedBatch(repo, find_cr_batch(repo, args.cr, args.batch), actor="driver") as b:
        check_epoch(b, args.epoch)
        c = b.cr(args.cr)
        handover.refuse(c)
        leases.claim(b, c.id, args.lease, what=f"note {c.id}", required=False)
        if args.draft:
            path = held[0] if held else Path(args.draft).expanduser()
            if not path.is_file():
                raise ChantierError(
                    f"note --draft <path of an existing file>, not {args.draft!r}", EXIT_USAGE
                )
            draft = path.resolve().as_posix()
            if draft not in c.drafts:
                c.append("drafts", draft)
            text = text or f"draft: {draft}"
        _record_note(b, c, args.cr, text)
        context = driver_context_line(repo, b.record, c.agent, c)
    return ["ok", *off_chain_lines(repo, b.record, c), context]


def _record_note(b: Batch, c: CrEntry, cr: str, text: str) -> None:
    c.append("notes", text)
    b.touch(c)
    b.log("note", cr, note=text)


def _record_phase(
    b: Batch, c: CrEntry, phase: str, detail: str, state: dict[str, str] | None = None
) -> None:
    keeps = phase in {"review", "gate", "release"}
    b.touch(c, phase=phase, phase_at=now())
    if keeps and detail:
        c.phase_detail = detail
    else:
        c.unset("phase_detail")
    b.log("phase", c.id, phase=phase, note=detail or None, **(state or {}))


def record_own_phase(  # noqa: PLR0913 - the command's claim and what it starts
    b: Batch,
    cr: str,
    claimed: Lease | None,
    phase: str,
    detail: str = "",
    *,
    hold: int | None = None,
) -> None:
    """The phase of the step a command starts (`gate`, `push`, `ship`): only when the command's
    session claimed the CR's own lease (`claimed`), and the CR is live. `hold`: the command's
    `--hold`, applied after it."""
    c = b.cr(cr)
    if claimed is not None and c.status in LIVE:
        _record_phase(b, c, phase, detail[:PHASE_DETAIL_MAX])
    hold_claimed(b, cr, claimed, hold)


def _refuse_no_driver(c: CrEntry) -> None:
    handover.refuse(c)
    if c.status not in LIVE:
        raise ChantierError(f"{c.id} is {c.status}: no Driver to record a step", EXIT_PRECONDITION)


def records_step(role: Role) -> bool:
    """A role a Driver starts whose name is a step: its `brief --lease` records that step."""
    return "driver" in role.started_by and role.name in PHASES


def check_step_words(role: Role, args: argparse.Namespace, *, driver: bool) -> None:
    """A worker's step: `--hold` and `--note` are its own, they and `--lease` need its CR, and they
    need `--lease`; an empty note and a hold out of range are refused. `driver`: a Driver's role,
    whose `--lease` is its own unit's."""
    words = (("--lease", args.lease), ("--hold", args.hold), ("--note", args.note))
    given = [word for word, value in words if value is not None]
    if not records_step(role):
        if "--lease" in given and not driver:
            said = "--lease is for a Driver's unit or a worker it starts only"
            raise refuse(f"{said}, not {role.name}")
        if own := [word for word in given if word != "--lease"]:
            raise refuse(f"{own[0]} is for a worker a Driver starts only, not {role.name}")
        return
    if not given:
        return
    if not args.unit:
        raise refuse(f"{given[0]} needs the {role.name}'s unit")
    cr = normalize_cr(args.unit)
    if args.lease is None:
        raise refuse(
            f"{given[0]} needs --lease <n> (the number take printed); `lease {cr}` prints it"
        )
    if args.note is not None and not args.note.strip():
        raise ChantierError(f"brief {role.name} <cr> --lease <n> --note <text>", EXIT_USAGE)
    refuse_hold(cr, f"brief {role.name} {cr}", args.lease, args.hold)


def check_step(repo: Repo, args: argparse.Namespace) -> str:
    """The refusals of `brief <role> <cr> --lease`, before it writes anything: a CR with no live
    Driver, a lease number that is not the CR's. Returns the CR's batch."""
    batch, d, c = batch_cr(repo, args.unit, args.batch)
    _refuse_no_driver(c)
    places.refuse_machine(d, c.id, args.lease)  # the claim's refusal, before the brief
    held = leases.lease_of(d, c.id)
    if held is not None and (held.n != args.lease or held.ended):
        raise leases.refusal(repo, d, c.id, args.lease, held, what=f"brief {c.id}")
    return batch


def record_step(repo: Repo, batch: str, step: str, args: argparse.Namespace) -> list[str]:
    """What `brief <step> <cr> --lease` records once the worker's brief is written: the lease
    claimed and renewed, `--note`, the step unless the CR is already at it (its start time kept),
    `--hold`. Returns the lines `brief` prints for it."""
    note_text = None if args.note is None else args.note.strip()
    with RenderedBatch(repo, batch, actor="driver") as b:
        c = b.cr(args.unit)
        _refuse_no_driver(c)
        claimed = leases.claim(b, c.id, args.lease, what=f"brief {c.id}", required=False)
        if note_text is not None:
            _record_note(b, c, c.id, note_text)
        recorded = c.phase != step
        if recorded:
            _record_phase(b, c, step, "matrix probe" if args.pass_kind == "matrix" else "")
        elif claimed is not None and args.hold is None:  # else nothing saves the renewal
            b.log("lease", c.id, lease=claimed.n)
        hold_claimed(b, c.id, claimed, args.hold)
        context = [driver_context_line(repo, b.record, c.agent, c)] if note_text is not None else []
    said = f"step: {step} recorded" if recorded else f"step: {step}, already recorded"
    return [said, *off_chain_lines(repo, b.record, c), *context]


def phase(args: argparse.Namespace) -> list[str]:
    """A Driver records the step its CR is at, shown by the status, the board and the pane.
    `--note` records a note first, as `note` does; `--hold` also holds the lease, as `lease hold`
    does. Prints `ok`, then, for `rebase`, the CR's chain base (`chain_base_lines`), and an
    `off chain:` line when its head is not on the chain; `--note` and `phase <cr> release` add
    the Driver's `context:` line."""
    repo = Repo.find()
    detail = " ".join(args.detail).strip()
    if len(detail) > PHASE_DETAIL_MAX:
        raise ChantierError(
            f"phase: the detail is at most {PHASE_DETAIL_MAX} characters", EXIT_PRECONDITION
        )
    if args.phase == "review" and not detail:
        raise ChantierError("phase <cr> review <the review step's name>", EXIT_PRECONDITION)
    note_text = None if args.note is None else args.note.strip()
    if note_text == "":
        raise ChantierError("phase <cr> <phase> --note <text>", EXIT_USAGE)
    with RenderedBatch(repo, find_cr_batch(repo, args.cr, args.batch), actor="driver") as b:
        c = b.cr(args.cr)
        _refuse_no_driver(c)
        refuse_hold(c.id, f"phase {c.id}", args.lease, args.hold)
        claimed = leases.claim(b, c.id, args.lease, what=f"phase {c.id}", required=False)
        if note_text is not None:
            _record_note(b, c, args.cr, note_text)
        state = {}
        if args.phase == "rebase":
            # the committed head and its base's SHA, for the next move to be compared with
            state = place.move_state_of(repo, b.record, c)
        _record_phase(b, c, args.phase, detail, state)
        hold_claimed(b, c.id, claimed, args.hold)
        # the release Driver, which writes few notes, is measured at its phase too
        measured = args.phase == "release" or note_text is not None
        context = [driver_context_line(repo, b.record, c.agent, c)] if measured else []
    base = chain_base_lines(repo, b.record, c) if args.phase == "rebase" else []
    return ["ok", *base, *off_chain_lines(repo, b.record, c), *context]
