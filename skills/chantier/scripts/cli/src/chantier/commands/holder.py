"""A CR whose Driver runs on another machine, as `brief` names it: every path that machine's, as
it gave them at its login and `take` recorded them. The Board gives that machine the brief's text
and the CR's files beside the command's output (`observation.give`); `clients/held.py` writes them
there."""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
from pathlib import Path

from chantier.commands.crs import batch_cr
from chantier.commands.rules import linked
from chantier.core import environments, observation, places
from chantier.core.errors import ChantierError
from chantier.core.files import write_file
from chantier.core.ids import normalize_cr
from chantier.core.records import CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.stages import cr_directory
from chantier.plugin_files import surface_instructions

SHOWN_PATH = "{brief}"  # the brief's path on the machine it is given to
REFRESHES = ("brief", "round", "handback")
NAMED = ("01-intent.md", "02-answers.md", "STATUS.md", "delivery.md")
TREES = ("intake", "evidence", "prototypes")
SEEDS = ("work/pr-body.md", "work/verify.md")  # what a machine a CR moves to starts from


@dataclass(frozen=True)
class Holder:
    """The machine a CR's Driver runs on, and the paths there, with forward slashes."""

    name: str
    clone: str
    worktree: str
    files: str
    launch: str

    def inside_clone(self, repo: Repo, path: Path) -> str:
        """A file of the project's repository, as the machine's clone holds it."""
        return f"{self.clone}/{path.relative_to(repo.root).as_posix()}"


def holder_of(repo: Repo, c: CrEntry) -> Holder | None:
    """Where the CR's paths are. None for a CR of this machine, and for the main machine's own
    commands once no Driver holds it (its own folder and worktree are the ones it works in)."""
    if not c.environment:
        return None
    if observation.environment() is None and (c.lease is None or c.lease.ended):
        return None
    env = environments.find(repo, c.environment)
    place = c.places.get(c.environment) or places.Place()
    return Holder(
        c.environment,
        env.clone if env else f"({c.environment} is not logged in)",
        place.worktree,
        place.files,
        env.launch if env else "chantier",
    )


def first_step(repo: Repo, batch: str, c: CrEntry, role: str, lease: int) -> str | None:
    """The last line of a Driver's short prompt the main machine prints for a CR held elsewhere:
    the command that gives that machine its brief. None when the brief is read where it is."""
    held = holder_of(repo, c)
    if held is None or observation.environment() is not None:
        return None
    return (
        "Run this first, then read whole the file it names: "
        f"{held.launch} brief {role} {c.id} --lease {lease} --batch {batch}"
    )


def put_brief(path: Path, text: str, served: bool) -> str:
    """Write the brief and give the path to name; `served`: to the machine that holds the CR,
    which writes it in its own clone's git folder."""
    if not served:
        write_file(path, text)
        return path.as_posix()
    observation.give("brief", {"name": "/".join(path.parts[-3:]), "text": text})
    return SHOWN_PATH


def _files(repo: Repo, c: CrEntry) -> dict[str, str]:
    """The CR's files the Driver's machine keeps a copy of, by their place in the CR's folder."""
    folder = cr_directory(repo, c)
    paths = [folder / n for n in (*NAMED, c.specification, *SEEDS)]
    for tree in TREES:
        paths += sorted((folder / tree).rglob("*"))
    found = {
        p.relative_to(folder).as_posix(): p for p in paths if p.is_file() and not p.is_symlink()
    }
    if outer := surface_instructions(repo):  # and the files `rules` lists with it
        root, seen = repo.surface_root.resolve(), [outer.resolve()]
        linked(seen[0], root, seen, 2)
        found.update({f"surface/{p.relative_to(root).as_posix()}": p for p in seen})
    return {rel: base64.b64encode(p.read_bytes()).decode("ascii") for rel, p in found.items()}


def answer(args: argparse.Namespace) -> None:
    """After `brief`, `round` or `handback` from the machine that holds the CR: its files."""
    unit = getattr(args, "unit", None) or getattr(args, "cr", None)
    if args.cmd not in REFRESHES or not unit or observation.environment() is None:
        return
    repo = Repo.find()
    try:
        batch, _, c = batch_cr(repo, normalize_cr(unit), args.batch)
    except ChantierError:  # not a CR's brief
        return
    if not places.served_to(c):
        return
    observation.give(
        "files",
        {
            "cr": c.id,
            "batch": batch,
            "lease": c.lease.n if c.lease else 0,
            "specification": c.specification,
            "said": args.cmd != "handback",  # `brief` and `round` say a changed specification
            "files": _files(repo, c),
        },
    )
