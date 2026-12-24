"""A prepared CR joins the batch: its folder moves into `1-pending`, its entry is added (or, for
a CR that came back to its own batch, reopened)."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from chantier.commands.came_back import (
    Formerly,
    came_back,
    came_back_line,
    check_former,
    holds,
    reopen,
)
from chantier.core import waits
from chantier.core.batch import Batch, next_cr_number
from chantier.core.clock import now
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.no_pr import PRUNING, STUDY, marked_kind, study_join_refusal
from chantier.core.records import CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.filing import slugify
from chantier.lifecycle.running_batch import mark_path
from chantier.lifecycle.stages import PreparedCR, ensure_unclaimed, prepared_cr, stage_layout


def new_entry(b: Batch, cr_id: str, title: str, kind: str) -> CrEntry:
    return CrEntry(
        id=cr_id,
        title=title,
        kind=kind,
        status="queued",
        order=max((x.order for x in b.record.crs), default=0) + 1,
        round=0,
        agent=None,
        pr=None,
        branch=f"chantier/{b.id}/{cr_id.lower()}-{slugify(title)}",
        worktree=str(b.repo.worktrees / f"{b.id}-{cr_id}"),
        notes=[],
        updated=now(),
    )


def refuse_pruning_join(cr_id: str, kind: str) -> ChantierError:
    """A pruning campaign joins as its own kind only: never a release, never a fix."""
    return ChantierError(
        f"refused: {cr_id} is a {PRUNING} (kind: {PRUNING} in its specification); it cannot join "
        f"as a {kind}",
        EXIT_PRECONDITION,
    )


def _joined_kind(prepared: PreparedCR, cr_id: str, kind: str) -> str:
    """The kind the entry records: `pruning` for a specification marked one, which joins as no
    other; one marked a study joins no batch."""
    marked = prepared.marked
    if marked == STUDY:
        raise study_join_refusal(prepared.directory.name)
    if not marked:
        return kind
    if kind != "change":
        raise refuse_pruning_join(cr_id, kind)
    return marked


def _numbered(repo: Repo, directories: list[Path]) -> Iterator[tuple[Path, Formerly | None, int]]:
    """Each prepared folder, with its `formerly.json` and the number `join_cr` will give it."""
    paths = stage_layout(repo)
    roots = (paths["archives"], paths["trash"], paths["pending"], paths["actives"], paths["done"])
    previous = next_cr_number(repo, roots) - 1
    for directory in directories:
        came = came_back(directory)
        previous = max(previous, int(came.cr[3:])) if came else previous + 1
        yield directory, came, int(came.cr[3:]) if came else previous


def check_study_file(repo: Repo, source: Path, folder: Path) -> None:
    """Refuse a release's fix file marked a study or a pruning campaign, before it is filed in
    the inbox folder `folder`."""
    text = repo.store.read_text(repo.rel(source), errors="replace")
    marked = marked_kind(text)
    if marked == STUDY:
        raise study_join_refusal(folder.name)
    if marked:
        _, _, number = next(iter(_numbered(repo, [folder])))
        raise refuse_pruning_join(f"CR-{number}", "fix")


def join_paths(repo: Repo, directories: list[Path]) -> list[Path]:
    """Every published path that joining these prepared folders, in order, touches: each source,
    its target in `1-pending` (numbered as `join_cr` will, one after the other), the
    `formerly.json` of a CR that came back and the `waits.json` of one that waits. Read-only: a
    command passes it to `check_publish` once, before the first move."""
    paths = stage_layout(repo)
    touched: list[Path] = []
    for directory, came, number in _numbered(repo, directories):
        slug = re.sub(r"^(?:CR-)?\d+-", "", directory.name, flags=re.I)
        cdir = paths["pending"] / f"{number:03d}-{slugify(slug)}"
        touched += [
            directory,
            cdir,
            *([cdir / "formerly.json"] if came else []),
            *([cdir / waits.FILE] if (directory / waits.FILE).exists() else []),
            *([mark_path(cdir)] if mark_path(directory).is_file() else []),
        ]
    return touched


def check_joins(
    repo: Repo,
    items: list[str],
    extra: tuple[Path, ...] = (),
    kinds: Sequence[str] = (),
) -> None:
    """`check_publish` on every path joining these items touches, before the first move; with the
    kind each joins as, a study, a pruning campaign given another kind and a former release that
    does not come back as one are refused first."""
    prepared = [prepared_cr(repo, item, stage_layout(repo)) for item in items]
    directories = [p.directory for p in prepared]
    for p, (directory, came, number), kind in zip(
        prepared, _numbered(repo, directories), kinds, strict=False
    ):
        _joined_kind(p, f"CR-{number}", kind)
        if came:
            check_former(repo.rel(directory), came, kind)
    repo.check_publish([*extra, *join_paths(repo, directories)])


def _waits_of(repo: Repo, directory: Path, cr_id: str) -> list[dict[str, Any]] | None:
    """The waits of the prepared folder's `waits.json`; None with no file; a file that is not
    valid refuses the join, before anything moves."""
    try:
        return waits.read_file(repo.store, directory)
    except waits.WaitsInvalid as e:
        raise ChantierError(
            f"{cr_id}: {waits.FILE} is not valid: {e}; fix it or remove it, then open again",
            EXIT_PRECONDITION,
        ) from e


def join_cr(b: Batch, item: str, kind: str = "change") -> tuple[CrEntry, str | None]:
    """`add_cr`, and the line a CR that came back (`formerly.json`) adds: it keeps its number,
    and its branch and PR while its branch exists. The folder's `waits.json` (a CR that waited in
    the backlog) is carried into the entry and consumed, on the never-batched path too."""
    repo = b.repo
    paths = stage_layout(repo)
    prepared = prepared_cr(repo, item, paths)
    ensure_unclaimed(repo, prepared.directory)
    came = came_back(prepared.directory)
    held = holds(b, came, prepared.directory) if came else None
    if came:
        cr_id, number = came.cr, int(came.cr[3:])
    else:
        number = next_cr_number(
            repo,
            (paths["archives"], paths["trash"], paths["pending"], paths["actives"], paths["done"]),
        )
        cr_id = f"CR-{number}"
    kind = _joined_kind(prepared, cr_id, kind)
    if came:
        check_former(repo.rel(prepared.directory), came, kind, held)
    slug = re.sub(r"^(?:CR-)?\d+-", "", prepared.directory.name, flags=re.I)
    cdir = paths["pending"] / f"{number:03d}-{slugify(slug)}"
    origin = repo.rel(prepared.directory)
    found = _waits_of(repo, prepared.directory, cr_id)
    b.move(prepared.directory, cdir)
    title = prepared.title
    spec = prepared.specification.relative_to(prepared.directory).as_posix()
    if held is not None:
        reopen(b, held)
        c = held
        b.touch(c, title=title, kind=kind, path=repo.rel(cdir), specification=spec)
    else:
        c = new_entry(b, cr_id, title, kind)
        c.path, c.specification = repo.rel(cdir), spec
        b.record.append("crs", c)
    if c.study_pr:  # it came back as a change: no study now
        c.study_pr = False
    if found is not None:
        c.waits = waits.carried(c.waits if held is not None else None, found)
        b.consume(cdir / waits.FILE)
    if mark_path(cdir).is_file():  # it joined: its mark for the running batch is spent
        b.consume(mark_path(cdir))
    if not came:
        b.log("add", cr_id, title=title, path=c.path, origin=origin)
        return c, None
    line = came_back_line(b, c, came, title)
    b.consume(cdir / "formerly.json")
    b.log("add", cr_id, title=title, path=c.path, origin=origin, came_back=True)
    return c, line


def add_cr(b: Batch, item: str, kind: str = "change") -> CrEntry:
    """Move a prepared CR into `1-pending` and name its branch and worktree: the Driver creates
    them, on the fresh default branch, as its first step."""
    return join_cr(b, item, kind)[0]
