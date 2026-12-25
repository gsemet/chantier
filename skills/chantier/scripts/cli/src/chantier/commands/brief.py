"""`chantier brief`: one role's whole start brief, written in the repository's git folder, and the
short prompt that points at it. It reads the record, the planning folder, the retro critic's
`--points` file and, for a Driver's `Team:` line, the review steps of the project's `chantier`
section: it records nothing and runs no git write, except a worker's step, note and lease when the
Driver passes `--lease`, recorded as `phase` records them once the brief is written.
It writes, besides the brief, only copies in a CR's `work/scratch/` (never published): for an
inspector, the diff under review (`inspector-diff-<n>.patch`, untracked files included); for a
verifier's description pass, the checked description (`pr-body.checked-<n>.md`), which `ship` and
`handback` compare with `pr-body.md`. A repeat pass of the inspector or the verifier gets a delta
block (`brief_once.py`), and `brief verifier` takes `--pass normal|matrix|description|image`. The
roles it knows are
data, read from `roles.yaml` (`roles_data`); the facts come from the builders `take`,
`take stack`, `order qa` and `handoff` use. With no `--project`, it warns on stderr when the
project's instructions declare a planning surface (`declared_surface.py`)."""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass, field
from pathlib import Path

from chantier.board.projects import project_name
from chantier.commands.brief_closing import closing as closing  # noqa: PLC0414 - re-exported
from chantier.commands.brief_facts import check_words, option_lines
from chantier.commands.brief_folder import cr_folder
from chantier.commands.brief_issue import issue_facts
from chantier.commands.brief_once import check_pass_args, review_lines
from chantier.commands.brief_parts import (
    card_files,
    check_lease,
    host_rows,
    read_text,
    take_note,
)
from chantier.commands.brief_parts import refuse as _refuse
from chantier.commands.brief_points import CRITIC, check_points_word, points_section
from chantier.commands.brief_researcher import RESEARCHER, researcher_facts
from chantier.commands.brief_start import MARK, own_contract, start_block, worker_options
from chantier.commands.crs import batch_cr
from chantier.commands.declared_surface import warn_surface
from chantier.commands.driver import _cr_driver_block
from chantier.commands.driver_notes import (
    check_step,
    check_step_words,
    record_step,
    records_step,
)
from chantier.commands.facts import cr_facts, unit_facts, worker_writes
from chantier.commands.holder import first_step, holder_of, put_brief
from chantier.commands.orders import qa_block, qa_default_branch
from chantier.commands.session_title import chief_title, foreman_title, session_title
from chantier.commands.take_stack import stack_block
from chantier.core import leases, observation, places
from chantier.core.batch import read_batch, resolve_batch
from chantier.core.errors import ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.no_pr import refuse_recorded_study
from chantier.core.records import BatchRecord, read_events
from chantier.core.repo import Repo
from chantier.driver_prompt import (
    DriverBlock,
    DriverRow,
    driver_prompt_lines,
    driver_row,
    needs_line,
)
from chantier.lifecycle.stages import cr_directory
from chantier.playbook.lines import team_lines, timing_lines
from chantier.plugin_files import (
    chief_prompt_lines,
    cli_command,
    detect_host,
    project_instructions,
    recorded_timing,
    review_steps,
)
from chantier.plugin_lists import read_starts
from chantier.role_wrappers import first_line_template, role_contract_lines
from chantier.roles_data import Role, load_roles
from chantier.stack_final import shape
from chantier.status.views import shown_title

STEERING_ROLES = ("foreman", "chief-of-staff")
DRIVERS = ("cr-driver", "release-driver", "stack-driver", "qa-driver", "pruning-driver")
ORDER, STACK, FOLDER, NONE = "order", "stack", "folder", "none"


@dataclass
class Facts:
    """A brief's facts and what its short prompt draws from them: the first line's fills, the
    `writes:` value and the `worktree:` line, when the role and the unit have them."""

    lines: list[str]
    fill: dict[str, str] = field(default_factory=dict)
    writes: str | None = None
    worktree: str | None = None
    titles: list[str] = field(default_factory=list)  # the `session title` lines of the prompt
    first: str | None = None  # the last line of the prompt, when it is not `Read <brief>`
    served: bool = False  # the brief goes to the machine that holds the CR


def _role(name: str) -> Role:
    table = {r.name: r for r in load_roles()}
    if name not in table:
        raise _refuse(f"unknown role '{name}'; roles: {', '.join(table)}")
    return table[name]


def _check_words(role: Role, args: argparse.Namespace) -> None:
    """The refusals that need no state: a unit, a lease or an epoch the role does not take."""
    unit = args.unit
    if args.epoch is not None and role.name not in STEERING_ROLES:
        raise _refuse(f"--epoch is for {' and '.join(STEERING_ROLES)} only, not {role.name}")
    if unit and role.unit == NONE:
        raise _refuse(f"{role.name} has no unit: give none (got '{unit}')")
    driver = role.name in DRIVERS
    check_step_words(role, args, driver=driver)
    if driver and args.lease is not None and not unit:
        raise _refuse(f"--lease needs the {role.name}'s unit")
    if driver and unit and args.lease is None:
        raise _refuse(f"{role.name} {unit} needs --lease <n>, the Driver's lease on its unit")


def _named_batch(repo: Repo, args: argparse.Namespace) -> str | None:
    """The batch `--batch` or `CHANTIER_BATCH` names, else the only open or paused one, else
    none: a brief with no batch is a role-only brief."""
    if args.batch or os.environ.get("CHANTIER_BATCH"):
        return resolve_batch(repo, args.batch, paused=True)
    if repo.open_batches() or repo.paused_batches():
        return resolve_batch(repo, None, paused=True)
    return None


def _cli(repo: Repo, batch: str | None) -> str:
    return f"CLI ($CHANTIER): {cli_command(repo)} <command>" + (
        f" --batch {batch}" if batch else ""
    )


def _base(repo: Repo, batch: str | None) -> list[str]:
    return [_cli(repo, batch), f"Repository: {repo.root.as_posix()}"]


def _cr_roles(
    repo: Repo, role: Role, args: argparse.Namespace, host: str | None
) -> tuple[Facts, str, str, BatchRecord]:
    """A CR's Driver or worker: `(facts, batch, host, record)`."""
    try:
        batch, d, c = batch_cr(repo, args.unit, args.batch)
    except ChantierError as e:
        raise _refuse(str(e)) from e
    refuse_recorded_study(c)
    if observation.environment():
        places.refuse_other(c)
    host = d.host or host or detect_host()
    folder = cr_directory(repo, c)
    if role.name in DRIVERS:
        row = driver_row(host, "take <cr>", c.kind)
        if row.role != role.name:
            raise _refuse(f"{c.id} is a {c.kind} CR: its Driver is the {row.role}, not {role.name}")
        lease = leases.lease_of(d, c.id)
        check_lease(d, c.id, args.lease)
        assert lease is not None
        told = worker_options(repo, role.name, (host, batch), (args.offered, args.provider))
        facts = cr_facts(repo, batch, d, c, told=told)
        block = _cr_driver_block(repo, batch, c, facts)
        block.team, block.reviews = team_lines(d), review_steps(repo, host)
        block.lease, block.number = leases.driver_line(c.id, lease), lease.n
        block.note = take_note(repo, batch, c.id, lease.n)
        found = _driver_facts(repo, d, (row, block), facts[0])
        found.first = first_step(repo, batch, c, role.name, lease.n)
        found.served = places.served_to(c)
        return found, batch, host, d
    head = unit_facts(repo, batch, d, c)
    writes = worker_writes(repo, c, folder)
    lines = [*head, *role_contract_lines(host, role.name, read_starts(repo, host, d)[0]), writes]
    lines += review_lines(repo, batch, d, c, args)
    title = shown_title(repo.store, c.title, folder)
    held = holder_of(repo, c)
    root = held.clone if held else repo.root.as_posix()
    fill = {"<cr>": c.id, "<title>": title, "<batch>": batch, "<root>": root}
    found = Facts(lines, fill, writes.removeprefix("writes: "), _worktree(head))
    found.served = places.served_to(c)
    return found, batch, host, d


def _worktree(lines: list[str]) -> str | None:
    return next((ln for ln in lines if ln.startswith("worktree: ")), None)


def _driver_facts(
    repo: Repo, d: BatchRecord, given: tuple[DriverRow, DriverBlock], head: str | None = None
) -> Facts:
    """A Driver's facts (`given`: its row and block): `head`, if any, then its prompt's lines."""
    row, block = given
    starts = read_starts(repo, d.host, d)[0]
    lines = [*([head] if head else []), *driver_prompt_lines(row, d, block, starts)]
    return Facts(lines, block.fill, block.writes if row.writes else None, _worktree(block.middle))


def _stack_driver(
    repo: Repo, role: Role, args: argparse.Namespace
) -> tuple[Facts, str, str, BatchRecord]:
    batch = resolve_batch(repo, args.batch, paused=True)
    d = read_batch(repo, batch)
    if d.mode != "stack":
        raise _refuse(f"batch {batch} is not a stack: it has no stack driver")
    check_lease(d, "stack", args.lease)
    row = driver_row(d.host, "take stack")
    note = take_note(repo, batch, None, args.lease)
    block, _ = stack_block(repo, batch, d, args.lease, note)
    return _driver_facts(repo, d, (row, block)), batch, d.host, d


def _qa_driver(
    repo: Repo, role: Role, args: argparse.Namespace
) -> tuple[Facts, str, str, BatchRecord]:
    batch = resolve_batch(repo, args.batch, paused=True)
    d = read_batch(repo, batch)
    order = next((o for o in d.orders if o.id == args.unit), None)
    if order is None or order.kind != "qa" or order.done:
        raise _refuse(f"{args.unit} is not an open QA order of {batch}")
    check_lease(d, order.id, args.lease)
    row = driver_row(d.host, "order qa")
    branch = qa_default_branch(repo)
    block = qa_block(repo, batch, (order.id, order.cr), branch, args.lease, order.note)
    return _driver_facts(repo, d, (row, block)), batch, d.host, d


def _spec_role(repo: Repo, args: argparse.Namespace) -> tuple[Facts, Path]:
    folder = cr_folder(repo, args.unit)
    spec = folder / "03-change-spec.md"
    lines = [
        *_base(repo, None),
        f"CR folder: {folder.as_posix()}",
        *([f"Specification: {spec.as_posix()}"] if spec.is_file() else []),
    ]
    return Facts(lines, {"<root>": repo.root.as_posix()}), folder


def _issue_role(repo: Repo, args: argparse.Namespace) -> tuple[Facts, Path]:
    found = issue_facts(repo, args.unit)
    lines = [*_base(repo, None), *found.lines]
    fill = {"<root>": repo.root.as_posix()}
    titles = [f"session title: {found.title}"]
    return Facts(lines, fill, found.folder.as_posix(), titles=titles), found.folder


def _foreman_titles(repo: Repo, batch: str, d: BatchRecord) -> list[str]:
    """The Foreman's title; in direct mode the reader may be the Chief of Staff steering the
    batch or about to start a Foreman, so both are labelled."""
    foreman = foreman_title(repo, batch)
    if d.steering != "direct":
        return [f"session title: {foreman}"]
    return [
        f"session title (the Chief of Staff, steering): {chief_title(repo)}",
        f"session title (a Foreman you start): {foreman}",
    ]


def _foreman_lines(repo: Repo, batch: str, d: BatchRecord, epoch: int | None) -> list[str]:
    return [
        *_base(repo, batch),
        "project rules (above this card): $CHANTIER rules",
        f"batch: {batch}",
        f"epoch: {epoch if epoch is not None else d.foreman_epoch}",
        *shape(d, read_events(repo.store, repo.batch_dir(batch))),
        *team_lines(d),
        *timing_lines(recorded_timing(d), d.host),
        *(ln.strip() for ln in needs_line(d.playbook, "foreman")),
    ]


def _chief_lines(repo: Repo, host: str) -> list[str]:
    found = project_instructions(repo)
    return [
        *_base(repo, None),
        f"planning folder: {repo.changes.as_posix()}",
        f"project instructions: {found.as_posix() if found else 'none'}",
        f"host: {host}",
        *chief_prompt_lines(host, repo.root.as_posix(), None, read_starts(repo, host)[0]),
    ]


def _facts(
    repo: Repo, role: Role, args: argparse.Namespace
) -> tuple[Facts, str | None, str, Path | None]:
    """`(facts, batch, host, folder)` for the role and its unit; a role-only brief when no unit
    is given."""
    unit = args.unit
    if role.name == RESEARCHER:  # its folder is optional, and no issue Griller's
        batch = _named_batch(repo, args)
        host = read_batch(repo, batch).host if batch else detect_host()
        lines, titles, folder = researcher_facts(repo, unit, host)
        fill = {"<root>": repo.root.as_posix()}
        return Facts([*_base(repo, None), *lines], fill, titles=titles), batch, host, folder
    if role.unit == FOLDER and unit:
        # a session of its own on a folder is the issue's Griller; an agent is a spec role
        found, folder = (_issue_role if role.kind == "steering" else _spec_role)(repo, args)
        batch = _named_batch(repo, args)
        host = read_batch(repo, batch).host if batch else detect_host()
        return found, batch, host, folder
    if unit and role.unit not in (NONE, FOLDER):
        if role.unit == STACK:
            found, batch, host, _ = _stack_driver(repo, role, args)
        elif role.unit == ORDER:
            found, batch, host, _ = _qa_driver(repo, role, args)
        else:
            args.unit = normalize_cr(unit)
            found, batch, host, _ = _cr_roles(repo, role, args, None)
        return found, batch, host, None
    batch = _named_batch(repo, args)
    d = read_batch(repo, batch) if batch else None
    host = (d.host if d else None) or detect_host()
    fill = {"<root>": repo.root.as_posix(), **({"<batch>": batch} if batch else {})}
    if unit is None and role.unit != NONE:
        return Facts(_base(repo, batch), fill), batch, host, None
    if role.name == "foreman" and d and batch:
        titles = _foreman_titles(repo, batch, d)
        lines = [*_foreman_lines(repo, batch, d, args.epoch), *titles]
        return Facts(lines, fill, titles=titles), batch, host, None
    if role.name in ("chief-of-staff", "griller"):
        griller = role.name == "griller"
        title = session_title(repo, "💬", "Griller") if griller else chief_title(repo)
        lines = [*_chief_lines(repo, host), f"session title: {title}"]
    else:
        lines = [*_base(repo, batch), *([f"batch: {batch}"] if batch else [])]
        lines += [f"planning folder: {repo.changes.as_posix()}"] if role.name == CRITIC else []
        lines += option_lines(repo, role, args)
    return Facts(lines, fill), batch, host, None


def brief(args: argparse.Namespace) -> list[str]:
    role = _role(args.role)
    _check_words(role, args)
    check_points_word(role.name, args.points)
    check_words(role, args)
    check_pass_args(role.name, args)
    records = records_step(role) and args.lease is not None
    repo = Repo.find(readonly=not records)
    warn_surface(repo, role.name, args.unit)
    card, floor = card_files(role, args.cards)
    card_text, floor_text = read_text(card), read_text(floor)
    step_batch = check_step(repo, args) if records else ""  # before anything is written
    facts, batch, host, folder = _facts(repo, role, args)
    start = start_block(repo, role.name, (host, batch), (args.offered, args.provider))
    parts = [
        card_text.rstrip("\n"),
        "=== floor\n" + floor_text.rstrip("\n"),
        "=== facts\n" + "\n".join([*facts.lines, *own_contract(repo, role, host, batch)]),
        *([points_section(args.points, repo.changes)] if args.points is not None else []),
        f"=== host rows: {host}\n" + "\n".join(host_rows(role, host)),
        closing(role.name),
    ]
    name = folder.name if folder else (args.unit or "none")
    path = (
        repo.git_dir
        / "chantier"
        / "briefs"
        / project_name(repo)
        / (batch or "none")
        / f"{name}-{role.name}.md"
    )
    last = facts.first
    if last is None:
        shown = put_brief(path, "\n\n".join(parts) + "\n", facts.served)
        last = f"Read {shown} whole, first."
    # recorded last: a brief refused above records nothing
    said = record_step(repo, step_batch, role.name, args) if records else []
    start = start or ([MARK] if said else [])  # they are never read as part of the prompt
    return [*_short_prompt(role, host, facts, last), *start, *said]


def _short_prompt(role: Role, host: str, facts: Facts, last: str) -> list[str]:
    wrapper = role.hosts[host].wrapper is not None if host in role.hosts else role.first is not None
    template = first_line_template(host, role.name) if wrapper else None
    out: list[str] = []
    if template:
        first = template
        for key, value in facts.fill.items():
            first = first.replace(key, value)
        out.append(first)
    if role.writes != "none" and facts.writes:
        out.append(f"writes: {facts.writes}")
    if facts.worktree:
        out.append(facts.worktree)
    out += facts.titles
    out.append(last)
    return out
