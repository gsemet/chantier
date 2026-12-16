"""The one list of CRs `take` would accept for a free slot (`status/words.takeable`): who is in,
in which order, and who is left out."""

from __future__ import annotations

from typing import Any

import pytest

from chantier.core.records import BatchRecord, CrEntry
from chantier.status.words import next_to_start, takeable


def cr(n: int, status: str = "queued", **kw: Any) -> CrEntry:
    return CrEntry(id=f"CR-{n}", status=status, order=n, **kw)


@pytest.mark.parametrize(
    ("crs", "want"),
    [
        ([cr(1), cr(2)], ["CR-1", "CR-2"]),
        ([cr(1, held="O-1"), cr(2)], ["CR-2"]),
        ([cr(1), cr(2, after=["CR-1"])], ["CR-1"]),
        ([cr(1, "working"), cr(2, after=["CR-1"])], []),
        ([cr(1, "ready"), cr(2, after=["CR-1"])], ["CR-2"]),
        ([cr(1, "working"), cr(2)], ["CR-2"]),
    ],
)
def test_the_takeable_crs_in_order(crs: list[CrEntry], want: list[str]) -> None:
    d = BatchRecord(id="batch-01", mode="parallel", crs=crs)
    assert [t.cr for t in takeable(d, [])] == want
    assert next_to_start(d, []) == (want[0] if want else None)
