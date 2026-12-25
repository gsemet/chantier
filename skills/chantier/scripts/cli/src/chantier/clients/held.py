"""The Driver's machine's side of a CR held there: what the Board gives beside a command's output
is written here. The CR's files go in `<worktrees folder>/<batch>-<CR>-files/`, outside the clone
and its git folder, where agents can write; the brief in the clone's git folder; and what was
received, per CR, in `chantier/elsewhere/<CR>.json` there. `rules` runs here, on the clone."""

from __future__ import annotations

import base64
import hashlib
import sys
from pathlib import Path
from typing import Any

from chantier.clients.profiles import Profile
from chantier.commands.rules import rules_of
from chantier.core import review_copies
from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.core.files import read_json, write_bytes, write_file, write_json
from chantier.core.git import git
from chantier.core.repo import Repo
from chantier.plugin_files import INSTRUCTIONS

WORK, GUARDED = "work/", ("evidence/", "delivery.md")


def state_folder(clone: Path) -> Path:
    """`chantier/` of the clone's git folder."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=clone)
    return Path(common) / "chantier"


def files_folder(profile: Profile, batch: str, cr: str) -> Path:
    return Path(profile.worktrees) / f"{batch}-{cr}-files"


def _inside(folder: Path, rel: str) -> Path:
    path = folder / rel
    if (
        Path(rel).is_absolute()
        or ".." in Path(rel).parts
        or not path.resolve().is_relative_to(folder.resolve())
    ):
        raise ChantierError(
            f"remote: the Board named a file outside {folder}: {rel}", EXIT_EXTERNAL
        )
    return path


def sha(data: bytes) -> str:
    """The content's name, as git names a blob."""
    head = f"blob {len(data)}\0".encode()
    return hashlib.sha1(head + data, usedforsecurity=False).hexdigest()


def _takes(rel: str, have: str | None, last: str | None, moved: bool) -> bool:
    """Whether the Board's copy replaces this machine's (`have`; `last`: what was last received).
    `work/` is this machine's own, filled only when the CR arrives here; `evidence/` and
    `delivery.md` are left when changed here."""
    if rel.startswith(WORK):
        return moved and (have is None or have == last)
    if rel.startswith(GUARDED):
        return have == last
    return True


def _keep_files(profile: Profile, record: dict[str, Any], given: dict[str, Any]) -> None:
    folder = files_folder(profile, given["batch"], given["cr"])
    (folder / "work").mkdir(parents=True, exist_ok=True)
    moved = record.get("lease") != given["lease"]
    received: dict[str, str] = record.setdefault("files", {})
    for rel, text in given["files"].items():
        path, data = _inside(folder, rel), base64.b64decode(text)
        have = sha(path.read_bytes()) if path.is_file() else None
        new = sha(data)
        if have != new and _takes(rel, have, received.get(rel), moved):
            write_bytes(path, data)
            have = new
        if have == new:
            received[rel] = new


def _keep(profile: Profile, given: dict[str, Any]) -> str | None:
    """Write the CR's files; the line saying the specification changed, when this command says
    it."""
    record_at = state_folder(Path(profile.clone)) / "elsewhere" / f"{given['cr']}.json"
    record: dict[str, Any] = read_json(record_at) if record_at.is_file() else {}
    if record.get("batch") != given["batch"]:
        record = {}
    record["batch"] = given["batch"]
    _keep_files(profile, record, given)
    record["lease"] = given["lease"]
    line = None
    spec = given["files"].get(given["specification"])
    if given["said"] and spec is not None:
        new, last = sha(base64.b64decode(spec)), record.get("specification")
        if last and last != new:
            line = (
                f"specification changed since your last copy ({last[:7]} -> {new[:7]}): read it "
                "again"
            )
        record["specification"] = new
    write_json(record_at, record)
    return line


def _write_brief(profile: Profile, given: dict[str, Any], forms: tuple[str, str]) -> str:
    """Write the brief the Board gave, with this machine's launch form and its own review lines;
    its path."""
    brief, files = given["brief"], given["files"]
    folder = state_folder(Path(profile.clone)) / "briefs"
    path = _inside(folder, brief["name"])
    text = brief["text"]
    if review := given.get("review"):
        wt = Path(profile.worktrees) / f"{files['batch']}-{files['cr']}"
        work = files_folder(profile, files["batch"], files["cr"]) / "work"
        lines = review_copies.lines(review, wt if wt.is_dir() else None, work)
        text = text.replace(review_copies.MARK + "\n", "".join(f"{x}\n" for x in lines))
    theirs, own = forms
    write_file(path, text.replace(theirs, own) if theirs else text)
    return path.as_posix()


def receive(
    profile: Profile, cmd: str, given: dict[str, Any], out: str, forms: tuple[str, str]
) -> str:
    """Write what the Board gave (`forms`: its launch form and this machine's) and give back the
    command's output, the brief's path in it this machine's."""
    changed = _keep(profile, given["files"]) if "files" in given else None
    if "brief" in given:
        out = out.replace("{brief}", _write_brief(profile, given, forms))
    if changed and cmd == "brief":  # its output is the prompt to copy
        print(changed, file=sys.stderr)
    elif changed:
        out = f"{out}{changed}\n"
    return out


def rules(profile: Profile) -> int:
    """`rules` on this machine's clone, with the surface's instructions the last CR's files
    hold."""
    repo = Repo.find(cwd=Path(profile.clone), readonly=True)
    found = [
        p for name in INSTRUCTIONS for p in Path(profile.worktrees).glob(f"*-files/surface/{name}")
    ]
    outer = max(found, key=lambda p: p.stat().st_mtime) if found else None
    print("\n".join(rules_of(repo, outer)))
    return 0
