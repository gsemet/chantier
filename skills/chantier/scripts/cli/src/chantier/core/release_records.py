"""The records of a release: its grant; and the mark a CR above a CR that goes carries."""

from __future__ import annotations

from pydantic import Field

from chantier.core.record_base import Record


class ReleaseGrant(Record):
    """What the user allowed one release CR to do without asking, and the amount it and its fixes
    run within. `cr` is set only on the single grant an older record keeps in `release`."""

    autonomous: int = 0
    fixes: bool = False
    published: int = 0
    cr: str | None = None
    budget_usd: float | None = None


class Carry(Record):
    """A CR stands on a CR that left the batch unmerged, or a release that was abandoned: it
    carries that CR's changes, the commits of its recorded heads, until a head without them is
    shipped. The key stays `release`, whatever the kind of the CR it names."""

    release: str
    heads: list[str] = Field(default=[])
