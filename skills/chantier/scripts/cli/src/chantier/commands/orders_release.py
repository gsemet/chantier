"""The orders of a release CR and of its fixes."""

from __future__ import annotations

from chantier.commands.joining import check_joins, join_cr
from chantier.commands.opening import declare_dependencies
from chantier.commands.release_waits import leave_waits, new_waits, release_back
from chantier.core.batch import Batch
from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.core.records import CrEntry
from chantier.core.release_records import ReleaseGrant
from chantier.core.releases import find, is_open_release, open_releases
from chantier.rails import alone


def release_cr(b: Batch, kind: str, cr_id: str) -> CrEntry:
    """The release CR an order names: any release of the batch that has not ended."""
    found = find(b.record.crs, cr_id)
    if found is None or not is_open_release(found):
        names = ", ".join(r.id for r in open_releases(b.record.crs)) or "none"
        raise ChantierError(
            f"order {kind} names a release CR of {b.id} that has not ended (open: {names})",
            EXIT_USAGE,
        )
    return found


def refused(usage: str, value: str, wanted: str) -> ChantierError:
    why = f"{value!r} is not {wanted}" if value.strip() else f"no value given: {wanted}"
    return ChantierError(f"{usage}: {why}", EXIT_USAGE)


def add_release(b: Batch, note: str) -> list[str]:
    """`order add --release`: a release CR joins, with the default grant, waiting for every other
    CR; the grant and the approvals are the user's word after (`order grant`, `approve`)."""
    check_joins(b.repo, [note], kinds=["release"])
    c, joined = join_cr(b, note, kind="release")
    c.grant = ReleaseGrant(autonomous=0, fixes=False, published=0)
    leave_waits(b, c.id)
    declare_dependencies(b, [c])
    release_back(b, c)
    new_waits(b, c)
    waits = f", after {', '.join(c.after)}" if c.after else ""
    word = (
        ""
        if alone(b.record.crs, c)
        else (
            "; it starts once the CRs it waits for are handed back ready (stack, series) or "
            "merged (parallel), and its PR is the user's to merge unless a grant allows the "
            "merge (`order grant` then says what you merge)"
        )
    )
    return [
        f"added {c.id} (release), queued{waits}; each irreversible action waits for the "
        f"merge of the release PR (`order grant` changes it){word}",
        *([joined] if joined else []),
    ]
