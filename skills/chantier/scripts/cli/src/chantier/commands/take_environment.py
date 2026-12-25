"""`take <cr> --environment <name>`: the CR's Driver runs on a machine that logged in under that
name. The refusals come before anything is written; the move records the machine and its paths,
and says what stays on the machine the CR leaves (nothing is deleted there).

Once environments are described (`environment_slots`), a take elsewhere gives its reason
(`--why`), needs a free slot there, and `--later` records that the CR waits for a machine."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from chantier.core import environment_slots, environments, places, surface_slots
from chantier.core.batch import Batch, check_epoch, find_cr_batch
from chantier.core.clock import hm, now
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.git import git
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock
from chantier.playbook.environments_check import Described

KINDS = ("change", "fix")
WHY_FORM = 'take <cr> --environment <name> --why "<reason>" --epoch <n>'
LATER_FORM = 'take <cr> --environment <name> --later --why "<reason>" --epoch <n>'
ONLY_A_CR = (
    "only a CR Driver goes elsewhere: --environment goes with `take <cr>`, for a change or a fix"
)


def refuse_elsewhere(name: str | None) -> None:
    """For what never goes elsewhere (`take stack`, every order)."""
    if name is not None:
        raise ChantierError(ONLY_A_CR, EXIT_PRECONDITION)


class _Left(NamedTuple):
    """A worktree the CR leaves: its head, what is uncommitted, whether it is pushed, and when
    that was seen."""

    head: str
    changed: int
    pushed: bool
    at: str


def _here(repo: Repo, c: CrEntry) -> _Left | None:
    """The main machine's worktree as it stands; None when there is none."""
    if not c.worktree or not Path(c.worktree).is_dir():
        return None
    head = git("rev-parse", "--verify", "--quiet", "HEAD", cwd=c.worktree, check=False)
    if not head:
        return None
    lines = git("status", "--porcelain", "--untracked-files=normal", cwd=c.worktree, check=False)
    ref = f"refs/remotes/{repo.config['remote']}/{c.branch}"
    pushed = git("rev-parse", "--verify", "--quiet", ref, cwd=c.worktree, check=False)
    return _Left(head, len(lines.splitlines()), pushed == head, now())


def _there(c: CrEntry) -> _Left | None:
    """The last thing the machine that holds the CR said of its worktree."""
    place = c.places.get(c.environment or "")
    if place is None or place.seen is None:
        return None
    seen = place.seen
    head = str(seen["head"])
    return _Left(head, int(seen.get("changed", 0)), seen.get("pushed") == head, str(seen["at"]))


def _left_behind(repo: Repo, c: CrEntry) -> list[str]:
    """What `take` says of the machine the CR leaves."""
    holder = c.environment
    left = _there(c) if holder else _here(repo, c)
    moved = f"moved from {holder or places.MAIN}:"
    if left is None:
        return [f"{moved} not seen yet on {holder}; what is there stays"] if holder else []
    head, seen = left.head[:7], f"seen {hm(left.at)}"
    if not left.changed and left.pushed:
        return [f"{moved} its worktree there is clean and pushed (head {head}, {seen}); it stays"]
    files = f"{left.changed} file{'' if left.changed == 1 else 's'} changed"
    return [
        f"{moved} its worktree there holds work not pushed (head {head}, {files}, {seen}); "
        "it stays there"
    ]


class Move(NamedTuple):
    """Where this `take` sends the CR (None: the main machine)."""

    to: environments.Environment | None
    taken: bool  # a Driver had the CR before

    def apply(self, repo: Repo, b: Batch, c: CrEntry) -> list[str]:
        """Record the CR's machine and its paths there; the line of what stays behind, when a
        Driver had the CR on another machine."""
        stays = places.same(c.environment, self.to.name if self.to else None)
        lines = _left_behind(repo, c) if self.taken and not stays else []
        if self.to is None:
            if c.environment:
                c.unset("environment")
            return lines
        folder = f"{self.to.worktrees}/{b.id}-{c.id}"
        kept = c.places.get(self.to.name) if stays else None
        place = places.Place(worktree=folder, files=f"{folder}-files")
        if kept:
            place.seen, place.left = kept.seen, kept.left
        elif own := _here(repo, c):
            place.left = own.head
        c.environment = self.to.name
        c.places = {**c.places, self.to.name: place}
        return lines


def plan(repo: Repo, c: CrEntry, name: str | None) -> Move:
    """The move `--environment <name>` asks for, refused (exit 2) for a CR that stays on the main
    machine and for a name that has not logged in for the project."""
    taken = c.lease is not None
    if name is None:
        return Move(None, taken)
    if c.kind not in KINDS:
        refuse_elsewhere(name)
    found = environments.find(repo, name)
    if found is None:
        project = environments.project_id(repo)
        names = ", ".join(e.name for e in environments.logged_in(repo)) or "none"
        raise ChantierError(
            f"{name} has not logged in for {project} (logged in: {names}): on it, in its clone, "
            f"run chantier login <link> --environment {name} --project {project}",
            EXIT_PRECONDITION,
        )
    return Move(found, taken)


class Choice(NamedTuple):
    """Where a `take` sends the CR, as the description reads it."""

    found: list[Described]  # none described: the name is taken as it is
    name: str | None  # None: the main machine, named or not
    why: str | None  # the reason of a take elsewhere, once environments are described


def _one_line(why: str | None) -> str | None:
    return " ".join((why or "").split()) or None


def choose(repo: Repo, c: CrEntry, name: str | None, why: str | None) -> Choice:
    """The `--environment` and `--why` of a `take`: a name not described is refused, the main
    machine's name is the main machine, and a take elsewhere gives its reason."""
    found = environment_slots.described(repo)
    if not found or name is None:
        return Choice(found, name, None)
    entry = environment_slots.entry_of(found, name)
    if entry is None:
        raise environment_slots.undescribed(repo, name)
    if entry.main:
        return Choice(found, None, None)
    if c.kind not in KINDS:
        refuse_elsewhere(name)
    if (said := _one_line(why)) is None:
        raise ChantierError(f"a take elsewhere gives its reason: `{WHY_FORM}`", EXIT_USAGE)
    return Choice(found, entry.name, said)


def check_slot(repo: Repo, d: BatchRecord, c: CrEntry, choice: Choice) -> None:
    """A free slot on the machine the CR goes to; a new Driver for a CR already working there
    holds the slot it has."""
    if not choice.found:
        return
    entry = environment_slots.entry_of
    stays = entry(choice.found, c.environment) == entry(choice.found, choice.name)
    if not (c.status == "working" and stays):
        environment_slots.check(repo, d, choice.found, choice.name, c.id)


def check_qa(repo: Repo, d: BatchRecord) -> None:
    """An `order qa` needs a slot of the surface and one of the main machine."""
    surface_slots.check(repo, d, "a QA driver")
    environment_slots.check(repo, d, environment_slots.described(repo), None, "a QA driver")


def later(repo: Repo, args: argparse.Namespace) -> list[str]:
    """`take <cr> --environment <name> --later`: the CR waits for that machine. Nothing starts
    and no slot is taken; the record keeps the wait until a `take` of the CR."""
    why = _one_line(args.why)
    if args.cr == "stack" or args.environment is None or why is None:
        raise ChantierError(
            f"--later goes with a CR, its machine and why: `{LATER_FORM}`", EXIT_USAGE
        )
    batch = find_cr_batch(repo, args.cr, args.batch)
    with changes_lock(repo), RenderedBatch(repo, batch, actor="foreman") as b:
        check_epoch(b, args.epoch)
        c = b.cr(args.cr)
        found = environment_slots.described(repo)
        if not found:
            raise ChantierError(
                "--later: no environment is described: add the key environments to "
                f"{environment_slots.where(repo)} (name, slots)"
            )
        entry = environment_slots.entry_of(found, args.environment)
        if entry is None:
            raise environment_slots.undescribed(repo, args.environment)
        if not entry.main and c.kind not in KINDS:
            refuse_elsewhere(args.environment)
        if c.status not in {"queued", "blocked"}:
            raise ChantierError(f"{c.id} is {c.status}: only a queued or blocked CR waits")
        row = next(r for r in environment_slots.rows(repo, b.record, found) if r.entry == entry)
        wait = {"environment": entry.name, "why": why, "full": not row.free}
        b.touch(c, environment_wait=wait)
        b.log("environment-wait", c.id, environment=entry.name, why=why)
    return [f"{c.id} waits for {entry.name}: {why}"]
