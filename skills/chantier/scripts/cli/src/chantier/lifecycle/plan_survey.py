"""What a planning folder holds, read from disk for a move from one folder to another: its CR
folders, its batch records, what a move leaves behind and the links, none of which is entered."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from chantier.core.batch import RESTORED_NUMBER_FILE
from chantier.core.files import entry_is_link, is_link
from chantier.core.git import git
from chantier.core.repo import DEFAULT_CONFIG, RECORDS, Repo
from chantier.forge.issues_file import FILE as ISSUES_FILE
from chantier.lifecycle.filing import stage_folders
from chantier.lifecycle.stages import PRIORITIES, STATE_FOLDERS
from chantier.store.base import is_published

BATCHES = RECORDS.as_posix()
# This machine's state, at the planning folder's root and in `4-batch/`: not moved, deleted with
# the folder. A file of these names inside a CR folder belongs to the CR and moves.
STATE = (
    "seat.json",
    "STATUS.*",
    ".lock",
    ".lifecycle.lock",
    ".long-gate*",
    ".lease-hold.*.run",
    ".closing-*",
    "forge-journal.jsonl",
    "board-journal.jsonl",
    "board-seen.jsonl",
    "arrivals-told.json",
)
ROOT_STATE = (*STATE, ".gitignore")  # the CLI keeps its own `.gitignore` in the target
BATCH_STATE = (*STATE, "batch.json", "events.jsonl", "brief.md")
_STATE_IN = {"": ROOT_STATE, "4-batch": BATCH_STATE}  # by the folder that holds the entry
# The files at the planning folder's root that move and are no surprise.
ROOT_FILES = (RESTORED_NUMBER_FILE, ".batch-number", ISSUES_FILE, "next-batch.json")
# The planning folder and what chantier lays out in it, parents first.
STRUCTURE = (
    "",
    "1-inbox",
    "2-backlog",
    *(f"2-backlog/{p}" for p in PRIORITIES),
    "3-ready",
    "4-batch",
    *(f"4-batch/{s}" for s in STATE_FOLDERS),
    "4-batch/batch.json",
    "5-archives",
    BATCHES,
    "6-trash",
)


@dataclass
class Survey:
    """A planning folder's content, each path relative to it. A link is never entered."""

    folders: list[str] = field(default_factory=list)  # top-down, empty ones too
    files: list[str] = field(default_factory=list)
    state: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)  # what moves that chantier does not know
    crs: list[str] = field(default_factory=list)  # the CR folders of every stage, trash included
    records: list[str] = field(default_factory=list)  # `5-archives/batches/batch-NN.json`
    repositories: list[str] = field(default_factory=list)  # git repositories the sync would see


class _Layout:
    """The folders chantier lays out in a planning folder: the stages, which hold CR folders, and
    the containers, which hold those."""

    def __init__(self, repo: Repo) -> None:
        base = repo.changes.resolve()  # by text below it: a linked stage folder stays in place
        stages = {f.relative_to(base).as_posix() for f in stage_folders(repo)}
        stages -= {"2-backlog"}  # CRs: by priority
        self.stages = stages | {f"2-backlog/{p}" for p in PRIORITIES}
        self.containers = {BATCHES, *self.stages, *(s.rpartition("/")[0] for s in self.stages)}

    def knows(self, parent: str, name: str, folder: bool) -> bool:
        """Whether an entry of a container is one chantier writes there."""
        if parent == BATCHES:
            return not folder and bool(re.fullmatch(r"batch-\d+\.(json|md)", name))
        if parent in self.stages:
            return folder
        if folder:
            return (f"{parent}/{name}" if parent else name) in self.containers
        return not parent and name in ROOT_FILES


def linked_structure(repo: Repo) -> list[Path]:
    """The entries of `STRUCTURE` that are links: what is behind one is not part of the folder."""
    paths = (repo.changes / rel for rel in STRUCTURE)
    return [p for p in paths if os.path.lexists(p) and is_link(os.lstat(p))]


def survey(repo: Repo) -> Survey:
    """What `repo`'s planning folder holds; empty with no folder."""
    found = Survey()
    if repo.changes.is_dir():  # direct: links are read here, which the store's listing hides
        _walk(found, _Layout(repo), repo.changes, "")
    return found


def _walk(found: Survey, layout: _Layout, path: Path, parent: str) -> None:
    with os.scandir(path) as listed:
        entries = sorted(listed, key=lambda e: e.name)
    for entry in entries:
        name = entry.name
        here = f"{parent}/{name}" if parent else name
        if entry_is_link(entry):
            found.links.append(here)
            continue
        folder = entry.is_dir(follow_symlinks=False)
        said = f"{here}/" if folder else here
        if any(fnmatchcase(name, p) for p in _STATE_IN.get(parent, ())):
            found.state.append(said)
            continue
        if name == ".git" and is_published(f"{parent}/"):
            found.repositories.append(parent or ".")
        if parent in layout.containers and not layout.knows(parent, name, folder):
            found.unknown.append(said)
        if folder and parent in layout.stages and here not in layout.containers:
            found.crs.append(here)
        if parent == BATCHES and re.fullmatch(r"batch-\d+\.json", name):
            found.records.append(here)
        if folder:
            found.folders.append(here)
            _walk(found, layout, Path(entry.path), here)
        else:
            found.files.append(here)


def traces(repo: Repo, found: Survey) -> list[str]:
    """What shows that `repo`'s planning folder holds a plan already: its CRs, its batch records,
    a batch's state, the batch counter."""
    marks = (".batch-number", "4-batch/batch.json")
    there = [m for m in marks if (repo.changes / m).is_file()]  # direct: beside the survey
    return [*found.crs, *found.records, *there]


def in_project(clone: Path) -> Repo:
    """The clone read as a project that plans in its own folder, whatever `--project` says."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=clone)
    return Repo(clone, Path(common).resolve(), json.loads(json.dumps(DEFAULT_CONFIG)))
