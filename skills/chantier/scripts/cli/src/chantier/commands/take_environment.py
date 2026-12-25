"""`take <cr> --environment <name>`: the CR's Driver runs on a machine that logged in under that
name. The refusals come before anything is written; the move records the machine and its paths,
and says what stays on the machine the CR leaves (nothing is deleted there)."""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from chantier.core import environments, places
from chantier.core.batch import Batch
from chantier.core.clock import hm, now
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.records import CrEntry
from chantier.core.repo import Repo

KINDS = ("change", "fix")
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
