"""What `close --yes` does: the CRs archived, the batch's record completed, its files removed;
and the refusal of a final cost that cannot be priced, which `close --unpriced` alone passes."""

from __future__ import annotations

import contextlib
import shutil
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from chantier.commands.cost.breakdown import cost_groups
from chantier.commands.cost.pricing import sum_unpriced
from chantier.commands.cost.sessions import cost_rows, foreman_uuid
from chantier.core.batch import move_directory
from chantier.core.batch_records import (
    Rec,
    check_closable,
    number_of,
    record_path,
    report_path,
    undo_close,
    write_close,
)
from chantier.core.clock import now
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, CrEntry, read_events
from chantier.core.repo import Repo
from chantier.core.steering import never_steered
from chantier.history import (
    close_markdown,
    close_record,
    closed_unpriced,
    release_retro_line,
    stopped_agents,
)
from chantier.lifecycle.filing import shown
from chantier.lifecycle.stages import STATE_FOLDERS, archive_name, stage_layout
from chantier.rails import group_usd
from chantier.rails_idle import close_command
from chantier.status.views import shown_title
from chantier.status.write import write_final_pages

if TYPE_CHECKING:
    from chantier.costs.endings import Ending


@dataclass
class Closing:
    """What `close --yes` acts on: the batch, its priced rows, the CRs to archive, the files that
    go, the retro's text and the cost lines that `batch-NN.md` keeps."""

    repo: Repo
    batch: str
    folder: Path
    d: BatchRecord
    rows: list[Rec]
    archived: list[tuple[CrEntry, Path]]
    own: list[Path]
    retro: str | None
    summary: list[str]
    stopped: list[Ending] = field(default_factory=list["Ending"])  # declared by `--stopped`
    receipt: Rec | None = None  # the receipt's figures, kept in the record as `cost_receipt`
    unknown: str | None = None  # `close --unpriced`: why the cost cannot be priced, `cost_cause`
    unread_meta: bool = False  # `close --unpriced` passed a `.meta.json` that cannot be read

    def preview(self) -> list[str]:
        """The lines `close` prints about what it does: the files that go, the CRs archived,
        the retro and the record."""
        r, number = self.repo, number_of(self.batch)
        report, record = report_path(r, number), record_path(r, number)
        retro = (
            f"retro: {shown(r, self.folder / 'retro.md')} goes into {shown(r, report)}"
            if self.retro is not None
            else "retro: no retro"
        )
        declared = [_declared_line(e) for e in self.stopped]
        return [
            f"close {self.batch} deletes its files in {shown(r, self.folder)}: "
            f"{', '.join(p.name for p in self.own) or 'none'}",
            f"{len(self.archived)} CRs move from 3-done to 5-archives: "
            f"{', '.join(c.id for c, _ in self.archived) or 'none'}",
            retro,
            f"record: {shown(r, record)} and {report.name}",
            *declared,
        ]

    def done_lines(self) -> list[str]:
        """The same lines once `--yes` has run: where the retro and the record are kept."""
        r, number = self.repo, number_of(self.batch)
        lines = self.preview()
        if self.retro is not None:
            lines[2] = f"retro: kept in {shown(r, report_path(r, number))}"
        lines[3] = f"record: {shown(r, record_path(r, number))} closed"
        return lines


def _declared_line(e: Ending) -> str:
    """The session's line for one transcript declared stopped: why, and the file."""
    why = e.cause if e.state == "running" else f"its transcript cannot be read: {e.cause}"
    where = "" if e.missing else f" ({e.path})"
    return f"declared stopped on the user's word: {e.name}: {why}{where}"


def batch_files(folder: Path) -> list[Path]:
    """What `close` deletes: everything in `4-batch/` but the three state folders, `retro.md`
    included (its text goes into the batch's record first)."""
    return sorted(p for p in folder.iterdir() if p.name not in STATE_FOLDERS)


def _unpriced_way(stopped: Sequence[str]) -> str:
    """What the refusal of an unpriced cost says to do, each command keeping `--stopped`."""
    return (
        f"Fix that cause and run `{close_command(stopped)}` again. Only on the user's yes, close "
        f"it with its cost unknown: `{close_command(stopped, '--unpriced')}` shows what goes, "
        f"then `{close_command(stopped, '--unpriced', '--yes')}`."
    )


# a cause with no `public` text of its own: it names no part, as it does not know which failed
UNREAD = "a read the final cost needs failed"


class Unpriceable(ChantierError):
    """The batch's final cost cannot be priced: the refusal, with the pricing error whole, and
    `cause`, what failed and whose transcript it was, with no path, id or helper output: the
    text a published record and the `Spent:` lines keep after `close --unpriced --yes`."""

    def __init__(self, batch: str, e: ChantierError, stopped: Sequence[str] = ()):
        super().__init__(
            f"cannot close {batch}: its final cost cannot be priced ({e}). Nothing was deleted.\n"
            + _unpriced_way(stopped),
            EXIT_PRECONDITION,
        )
        self.cause = e.public or UNREAD


def unpriced_refused(batch: str, stopped: Sequence[str] = ()) -> ChantierError:
    """`--unpriced` on a batch whose final cost can be priced (a floor included) or that has
    nothing to price."""
    return ChantierError(
        f"cannot close {batch} with --unpriced: the flag covers only a batch whose final cost "
        "cannot be priced, and this one's can (or it has nothing to price); run "
        f"`{close_command(stopped)}` without it. Nothing was deleted.",
        EXIT_PRECONDITION,
    )


def final_rows(repo: Repo, batch: str, d: BatchRecord, stopped: Sequence[str] = ()) -> list[Rec]:
    """The batch priced to now, once, before anything is touched. Calls of a model with no price,
    and a Driver's or a worker's thread that cannot be read, do not refuse the close: the cost is
    a floor. On every host it is refused (`Unpriceable`, exit 2) when the final cost cannot be
    priced (no steering transcript recorded, none that can be read, a T3 Code steering thread
    included, no priced call in the whole batch), never closed on a false $0.00: `close
    --unpriced`, on the user's yes, alone closes it with its cost unknown."""
    if never_steered(d):
        return []  # nothing to price: cost stays None (never a false $0.00)
    try:
        return cost_rows(repo, d, d.host, foreman_uuid(d))
    except ChantierError as e:
        raise Unpriceable(batch, e, stopped) from e


def _final_pages(k: Closing, d: BatchRecord) -> None:
    """The archived CR pages outlive the batch: priced to now, they alone say the cost is final;
    after `close --unpriced --yes` they say it is unknown."""
    by_cr = cost_groups(k.repo, k.batch, k.rows, "cr")
    crs = [
        c.model_copy(update={"cost_usd": group_usd(by_cr[c.id]), "cost_unpriced": by_cr[c.id][2]})
        if c.id in by_cr
        else c
        for c in d.crs
    ]
    write_final_pages(k.repo, d.model_copy(update={"crs": crs}), k.folder, bool(k.unknown))


def _close_files(k: Closing, record: BatchRecord) -> tuple[Rec, str]:
    """`batch-NN.json` and `batch-NN.md` as `close` writes them, the CRs at their archives."""
    by_cr = cost_groups(k.repo, k.batch, k.rows, "cr")
    closed = now()
    titled = record.model_copy(
        update={
            "crs": [
                c.model_copy(
                    update={
                        "title": shown_title(
                            k.repo.store, c.title, k.repo.planning_path(c.path) if c.path else None
                        )
                    }
                )
                for c in record.crs
            ]
        }
    )
    final = {
        **close_record(
            titled,
            closed,
            None if never_steered(k.d) or k.unknown else sum(r["usd"] for r in k.rows),
            sum_unpriced(k.rows),
            by_cr,
            read_events(k.repo.store, k.folder),
            k.unknown,
        ),
        "cost_receipt": k.receipt,
        **stopped_agents(k.stopped, closed, k.unread_meta),
        **closed_unpriced(k.unknown, closed),
    }
    return final, close_markdown(final, k.summary, k.retro, release_retro_line(k.repo, record))


def _move_own_files(k: Closing, done: list[tuple[Path, Path]]) -> Path:
    """The batch's own files go by a rename first: a rename fails whole on a file in use, a delete
    would stop halfway."""
    going = k.repo.changes / f".closing-{k.batch}"
    going.mkdir()
    for p in k.own:
        try:
            k.repo.store.move(k.repo.rel(p), k.repo.rel(going / p.name))
        except ChantierError as e:  # the store says a rename it could not do as `cannot move`
            if not isinstance(e.__cause__, OSError):
                raise
            raise ChantierError(
                f"{p.name} of {shown(k.repo, k.folder)} is in use, close what holds "
                f"it and run this again: {e.__cause__}",
                EXIT_EXTERNAL,
            ) from e
        done.append((p, going / p.name))
    return going


def _put_back(k: Closing, done: list[tuple[Path, Path]]) -> None:
    for source, target in reversed(done):
        if target.exists() and not source.exists():
            k.repo.store.move(k.repo.rel(target), k.repo.rel(source))
    with contextlib.suppress(OSError):
        (k.repo.changes / f".closing-{k.batch}").rmdir()


def archive_and_delete(k: Closing) -> None:
    """All or nothing: each `3-done` CR is renamed into `5-archives` (named for its merge time),
    the batch's record is completed (`batch-NN.md`, then `batch-NN.json`, which holds the retro
    and the final cost), the final pages are written where the CRs are now, and the batch's own
    files go by a rename first. Any failure puts every rename back, removes the Markdown and
    puts the JSON as it was."""
    repo, number = k.repo, number_of(k.batch)
    archives = stage_layout(repo)["archives"]
    done: list[tuple[Path, Path]] = []
    path = record_path(repo, number)
    old = path.read_bytes() if path.is_file() else None
    wrote = False
    repo.check_publish(
        [
            *(source for _, source in k.archived),
            *(archives / archive_name(c, source) for c, source in k.archived),
            *k.own,
            path,
            report_path(repo, number),
        ]
    )
    try:
        record = k.d.model_copy(deep=True)
        for c, source in k.archived:
            target = archives / archive_name(c, source)
            move_directory(repo, source, target)
            done.append((source, target))
            next(x for x in record.crs if x.id == c.id).path = repo.rel(target)
        check_closable(repo, number)
        wrote = True
        write_close(repo, *_close_files(k, record))
        _final_pages(k, record)
        going = _move_own_files(k, done)
    except BaseException:
        _put_back(k, done)
        if wrote:
            undo_close(repo, number, old)
        raise
    shutil.rmtree(going)
