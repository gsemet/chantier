"""The facts only some roles take, declared in `roles.yaml` as the role's `brief_options`: what
`brief` accepts for them (`--kind`, `--crs`, `--commit`, `--record-cr`), its refusals, and the
lines it prints in the role's facts. The CLI names no role here: the data says which role takes
which option. `brief` records nothing and creates nothing: the output folder is only named."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from chantier.commands.brief_parts import refuse
from chantier.core.git import git
from chantier.core.ids import normalize_cr
from chantier.core.repo import Repo
from chantier.lifecycle.stages import cr_folders, stage_layout
from chantier.roles_data import Role, load_roles

KINDS = ("stack", "batch", "asked")
OPTIONS = {"kind": "kind", "crs": "shown_crs", "commit": "commit", "record-cr": "record_cr"}
OUTPUT = "work/demo"  # the output folder, in the folder of the CR that carries the record
_NUMBER = re.compile(r"^(?:\d{6}-\d{4}-)?0*(\d+)-")  # `<number>-<slug>`, archived: a stamp first
_SPLIT = re.compile(r"[,\s]+")


def _given(args: argparse.Namespace) -> list[str]:
    return [name for name, dest in OPTIONS.items() if getattr(args, dest, None) is not None]


def _takers(name: str) -> str:
    return ", ".join(r.name for r in load_roles() if name in r.brief_options)


def check_words(role: Role, args: argparse.Namespace) -> None:
    """The refusals that need no state: an option for a role that does not take it, and an option
    the role takes and was not given."""
    given = _given(args)
    for name in given:
        if name not in role.brief_options:
            raise refuse(f"--{name} is for {_takers(name)} only, not {role.name}")
    missing = [f"--{n}" for n in role.brief_options if n not in given]
    if missing:
        raise refuse(f"{role.name} needs {', '.join(missing)}: {', '.join(missing)} not given")


def _folders(repo: Repo) -> dict[int, list[Path]]:
    """Every CR folder of the planning folder but the trash's, by the CR's number."""
    found: dict[int, list[Path]] = {}
    for folder in cr_folders(repo.store, stage_layout(repo), include_archives=True):
        if m := _NUMBER.match(folder.name):
            found.setdefault(int(m[1]), []).append(folder)
    return found


def _folder(cr: str, held: dict[int, list[Path]]) -> Path:
    """The one folder of a CR, in whatever stage it is now (the batch's, or `5-archives/`)."""
    number = re.fullmatch(r"CR-(\d+)", cr)
    found = held.get(int(number[1]), []) if number else []
    if not found:
        raise refuse(f"{cr} is not found: no CR folder of that number in the planning folder")
    if len(found) > 1:
        names = ", ".join(p.as_posix() for p in found)
        raise refuse(f"{cr} names several CR folders: {names}")
    return found[0]


def _crs(value: str) -> list[str]:
    found = [normalize_cr(w) for w in _SPLIT.split(value.strip()) if w]
    if not found:
        raise refuse("--crs names no CR")
    return list(dict.fromkeys(found))


def _commit(repo: Repo, rev: str) -> str:
    """The full SHA of the commit `rev` names in the repository; refused when it names none."""
    sha = git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}", cwd=repo.root, check=False)
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise refuse(f"--commit {rev} is not a commit of {repo.root.as_posix()}")
    return sha


def option_lines(repo: Repo, role: Role, args: argparse.Namespace) -> list[str]:
    """The facts lines of a role that takes options: the kind, the CRs, the full SHA, the CR that
    carries the record with its folder now, and the output folder in it. A CR not found, a
    commit that is none and a CR number that is not one are refused."""
    if not role.brief_options:
        return []
    held = _folders(repo)
    crs = _crs(args.shown_crs)
    for cr in crs:
        _folder(cr, held)
    record = normalize_cr(args.record_cr)
    folder = _folder(record, held)
    return [
        f"kind: {args.kind}",
        f"CRs: {', '.join(crs)}",
        f"commit: {_commit(repo, args.commit)}",
        f"record CR: {record}",
        f"CR folder: {folder.as_posix()}",
        f"output folder: {(folder / OUTPUT).as_posix()}",
        f"planning folder: {repo.changes.as_posix()}",
    ]
