"""What `take` asks of a CR before it changes anything, written once: `take` and `access` both
call it, so a check added here is answered by both."""

from __future__ import annotations

from chantier.commands.driver_checks import check_release_branch
from chantier.core import handover, leases, surface_slots
from chantier.core.batch import require_epoch
from chantier.core.no_pr import refuse_recorded_study
from chantier.core.records import BatchRecord, CrEntry, Lease
from chantier.core.repo import Repo
from chantier.lifecycle.stages import cr_directory, stage_layout
from chantier.rails import check_take
from chantier.rails_proven import proven_now
from chantier.stack_apart import refuse_parked_waiting
from chantier.stacks import refuse_held


def require_take_epoch(cr: str, epoch: int | None) -> None:
    """`take` is the Foreman's: its epoch, else the way a Driver gets the same facts."""
    way = (
        "" if cr == "stack" else f"; a Driver does not take: `handoff {cr}` prints the take's facts"
    )
    require_epoch(epoch, f"take {cr} --epoch <n>", way)


def check_take_all(
    repo: Repo,
    d: BatchRecord,
    c: CrEntry,
    *,
    note: str | None,
    reclaim: bool,
) -> Lease | None:
    """The checks from a CR held out of the stack to the published paths, in `take`'s order,
    first refusal raised; returns the last lease for `--reclaim` to end. The batch and the
    epoch, checked before it, are `take`'s own (a check added before this one is not answered
    by `access`)."""
    refuse_recorded_study(c)
    handover.refuse(c)
    refuse_held(c)
    refuse_parked_waiting(c)
    check_take(d, c, note, proven_now(repo, d))
    if c.status != "working":
        surface_slots.check(repo, d, c.id)
    old = leases.check_free(repo, d, c.id, reclaim)
    if c.status != "working":
        check_release_branch(repo, d, c)
    paths, here = stage_layout(repo), cr_directory(repo, c)
    there = paths["actives"] / here.name if here.parent == paths["pending"] else here
    repo.check_publish([here, there, there / "work"])
    return old
