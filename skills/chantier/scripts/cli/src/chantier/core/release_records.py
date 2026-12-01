"""The records of a release: its grant, and the mark a CR above it carries when it goes."""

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
    """A CR stands on a release that was abandoned or left the batch unmerged: it carries that
    release's changes, the commits of its recorded heads, until a head without them is shipped."""

    release: str
    heads: list[str] = Field(default=[])
