"""The planning surface a project's instructions declare (`- planning: <url>, projects/<name>` in
their `## chantier` section), when no `--project` was given: `open` refuses on an empty planning
folder, `preflight` and `brief` warn. Read-only and local: the instructions, the folders beside
the main checkout and their `origin`; no fetch, no clone, no forge call."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import NamedTuple

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.origin import normalize_origin, origin_of_folder
from chantier.core.repo import RECORDS, Repo
from chantier.lifecycle.stages import cr_folders, stage_layout
from chantier.plugin_files import cli_command, project_instructions, section_entries

PROJECT_NAME = r"\w[\w.-]*"  # a project's folder in a surface's `projects/`
# the documented form only: a URL (`scheme://…` or `user@host:path`), then `projects/<name>`
DECLARATION = re.compile(
    r"(?P<url>(?:[a-z][a-z0-9+.-]*://|[\w.-]+@[\w.-]+:)[^\s,]+), *"
    rf"projects/(?P<name>{PROJECT_NAME})",
    re.I,
)


class Declared(NamedTuple):
    url: str  # as the instructions write it
    name: str  # the project's folder in the surface's `projects/`
    instructions: str  # the file that says it, relative to the main checkout


def declared_surface(repo: Repo) -> Declared | None:
    """The surface the project's instructions declare; None when the project found is in a
    surface already (nothing is read then), or they declare none."""
    if repo.external:
        return None
    found = project_instructions(repo)
    if found is None or (said := declaration(found)) is None:
        return None
    return Declared(said["url"], said["name"], found.relative_to(repo.root).as_posix())


def declaration(instructions: Path) -> re.Match[str] | None:
    """The `planning:` entry an instructions file holds in the documented form (`url`, `name`),
    None with none."""
    for name, text in section_entries(instructions):
        if name == "planning" and (m := DECLARATION.fullmatch(text)):
            return m
    return None


def _clones(repo: Repo, surface: Declared) -> list[Path]:
    """The declared project's folder in each local clone of the surface: the folders beside the
    main checkout that hold `projects/<name>/`, whose `origin` is the declared URL."""
    try:
        beside = sorted(repo.root.parent.iterdir())
    except OSError:
        return []
    wanted = normalize_origin(surface.url)
    return [
        folder / "projects" / surface.name
        for folder in beside
        if folder != repo.root
        # `os.path.isdir` answers False for a folder that may not be read
        and os.path.isdir(folder / "projects" / surface.name)
        and origin_of_folder(folder) == wanted
    ]


def _way_out(repo: Repo, surface: Declared, command: str) -> str:
    """How the text ends: the command to run, the clones to choose from, or what to do with
    none."""
    found = _clones(repo, surface)
    if len(found) == 1:
        there = Repo.find(project=str(found[0]), readonly=True)
        return f"use: {cli_command(there)} {command}"
    if found:
        options = ", ".join(f'--project "{f.as_posix()}"' for f in found)
        return f"several local clones, choose one: {options}"
    return (
        f"no local clone beside {repo.root.as_posix()}: clone it or find its checkout, then pass "
        f'--project "<its folder>/projects/{surface.name}"'
    )


def _says(surface: Declared) -> str:
    return (
        f"this project plans in the surface {surface.url}, projects/{surface.name} "
        f"({surface.instructions})"
    )


def surface_warning(repo: Repo, command: str) -> str | None:
    """`preflight`'s and `brief`'s text; `command` ends the command line it may print."""
    surface = declared_surface(repo)
    if surface is None:
        return None
    return f"{_says(surface)}, and no --project was given; {_way_out(repo, surface, command)}"


def _empty(repo: Repo) -> bool:
    """Whether the planning folder holds no CR folder, in any stage but `6-trash`, and no trace of
    a batch; the files the CLI leaves by itself and the empty stage folders are no content."""
    if repo.batch_folders() or repo.store.is_file(".batch-number"):
        return False
    if repo.store.glob(RECORDS.as_posix(), "batch-*"):
        return False
    paths = stage_layout(repo)
    records = paths["archives"] / RECORDS.name
    return all(f == records for f in cr_folders(repo.store, paths, include_archives=True))


def surface_folder_line(repo: Repo, role: str) -> str | None:
    """Why a role that works on a whole surface does not start in this checkout, naming the
    surface's folder; None when the project declares no surface."""
    surface = declared_surface(repo)
    if surface is None:
        return None
    found = [clone.parent.parent for clone in _clones(repo, surface)]
    if len(found) == 1:
        where = f"start /chantier:{role} in {found[0].as_posix()}"
    elif found:
        options = ", ".join(f.as_posix() for f in found)
        where = f"several local clones: start /chantier:{role} in one of {options}"
    else:
        where = (
            f"no local clone beside {repo.root.as_posix()}: clone it or find its checkout, then "
            f"start /chantier:{role} there"
        )
    return f"{_says(surface)}: {where}"


def refuse_declared_surface(repo: Repo) -> None:
    """`open`'s refusal: a surface is declared and the in-project planning folder is empty.
    Writes nothing."""
    surface = declared_surface(repo)
    if surface is None or not _empty(repo):
        return
    raise ChantierError(
        f"open: {_says(surface)}, and its own .agents/changes/ is empty: no batch is opened "
        f"there; {_way_out(repo, surface, 'open')}",
        EXIT_PRECONDITION,
    )


def warn_surface(repo: Repo, role: str, unit: str | None) -> None:
    """`brief`'s warning, on stderr only: the parent copies stdout as the agent's prompt."""
    said = f'"{unit}"' if unit and " " in unit else unit
    command = " ".join(filter(None, ("brief", role, said)))
    if warned := surface_warning(repo, command):
        print(f"warning: {warned}", file=sys.stderr)
