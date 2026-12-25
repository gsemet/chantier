"""The Board's side of `verdict`, `ship`, `handback ready` and `note --draft` for a CR whose Driver
runs on another machine, before anything is recorded: the machine and its lease, the head on the
remote (fetched into the main clone when it lacks it) and the files carried with the command,
saved in the same place of the CR's folder."""

from __future__ import annotations

import argparse
import base64
import binascii
from pathlib import Path

from chantier.commands.crs import batch_cr, short_head
from chantier.commands.tree import main_clone
from chantier.core import handover, leases, observation, places
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.files import write_bytes
from chantier.core.git import git, run
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.stages import cr_directory

NAMED = ("work/verify.md", "work/pr-body.md", "delivery.md")  # with what is under evidence/


def prepare(
    repo: Repo, args: argparse.Namespace, what: str, *, pushed: bool = True, draft: bool = False
) -> list[Path]:
    """Refuse, or save what the command carries and give where. `pushed`: the command needs the
    head on the remote. `draft`: the one file is a `note --draft`, also taken from `work/`. A
    command of the main machine on a CR held elsewhere is refused: it runs there."""
    try:
        _, d, c = batch_cr(repo, args.cr, args.batch)
    except ChantierError:  # the command says it itself
        return []
    if observation.environment() is None:
        if places.away(c):
            raise ChantierError(f"{what}: held on {c.environment}: run it there", EXIT_PRECONDITION)
        return []
    places.refuse_other(c)
    handover.refuse(c)
    _refuse_old_lease(repo, d, c, args.lease, what)
    if pushed:
        _on_remote(repo, c, what)
    return _save(repo, c, observation.carried(), draft=draft)


def _refuse_old_lease(
    repo: Repo, d: BatchRecord, c: CrEntry, number: int | None, what: str
) -> None:
    """A number that is no claim saves no file. A blocked CR's lease ended with its hand-back:
    its `handback ready` needs none."""
    if number is None or c.status == "blocked":
        return
    unit = leases.unit_for(d, c.id, number)
    lease = leases.lease_of(d, unit)
    if lease is not None and (lease.n != number or lease.ended):
        raise leases.refusal(repo, d, unit, number, lease, what=what)


def _on_remote(repo: Repo, c: CrEntry, what: str) -> None:
    """The head the machine says is on the CR's branch, there and then in the main clone."""
    told = places.told_by_holder(c)
    if told.branch != c.branch:
        place = c.places.get(c.environment or "")
        raise ChantierError(
            f"{what}: check out {c.branch} in {place.worktree if place else '?'} "
            f"(HEAD is {told.branch or 'detached'})",
            EXIT_PRECONDITION,
        )
    remote, clone = str(repo.config["remote"]), main_clone(repo)
    number = c.lease.n if c.lease and not c.lease.ended else "<n>"
    absent = ChantierError(
        f"{c.id}: head {short_head(told.head)} is not on {remote}: push it (chantier push "
        f"{c.id} --lease {number}), then run this again",
        EXIT_PRECONDITION,
    )
    if told.pushed != told.head:
        raise absent
    if _has(clone, told.head):
        return
    _fetch(clone, remote, str(c.branch), what)
    if not _has(clone, told.head):
        raise absent


def _has(clone: Path, head: str) -> bool:
    return run("cat-file", "-e", f"{head}^{{commit}}", cwd=clone)[0] == 0


def _fetch(clone: Path, remote: str, branch: str, what: str) -> None:
    """The one `git fetch` outside the planning sync (CONSTITUTION.md, "The git exceptions"): the
    CR's recorded `chantier/*` branch to its remote-tracking ref, nothing else."""
    if not branch.startswith("chantier/"):
        raise ChantierError(f"{what}: {branch!r} is not a CR's branch", EXIT_PRECONDITION)
    spec = f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}"
    try:
        git("fetch", "--no-tags", "--no-recurse-submodules", remote, spec, cwd=clone)
    except ChantierError as e:
        raise ChantierError(f"{what}: {e}\nnothing recorded", e.code) from e


def _carries(rel: str, draft: bool) -> bool:
    parts = rel.split("/")
    if "\\" in rel or ":" in rel or any(p in {"", ".", ".."} for p in parts):
        return False
    under = ("evidence", "work") if draft else ("evidence",)
    return rel in NAMED or (len(parts) > 1 and parts[0] in under)


def _linked(folder: Path, path: Path) -> bool:
    """Whether the way from `folder` to `path` goes through a link."""
    steps = [path, *path.parents]
    below = steps[: steps.index(folder)]
    return any(p.is_symlink() for p in below) or not path.resolve().is_relative_to(folder.resolve())


def _save(repo: Repo, c: CrEntry, files: dict[str, str], *, draft: bool) -> list[Path]:
    """Save the carried files, every one checked before the first is written."""
    folder = cr_directory(repo, c)
    found: list[tuple[Path, bytes]] = []
    for rel, text in files.items():
        path = folder / rel
        try:
            if not _carries(rel, draft) or _linked(folder, path) or path.is_dir():
                raise ValueError(rel)
            found.append((path, base64.b64decode(text, validate=True)))
        except (ValueError, binascii.Error) as e:
            raise ChantierError(
                f"{c.id}: {rel!r} is not a file a command carries (work/verify.md, "
                "work/pr-body.md, evidence/, delivery.md; no `..`, absolute path or link): "
                "nothing recorded",
                EXIT_PRECONDITION,
            ) from e
    for path, data in found:
        write_bytes(path, data)
    return [path for path, _ in found]
