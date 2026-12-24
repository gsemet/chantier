"""A CR the user has taken over: what `order handover` records on the CR until `order return`."""

from __future__ import annotations

from pydantic import Field

from chantier.core.record_base import Record


class Handover(Record):
    """Set while the CR is handed over to the user; a return, a drop or a merge takes it away."""

    order: str  # the `order handover`
    t: str  # when
    from_status: str  # `working` or `blocked`
    from_reason: str | None = None  # the block it was taken over from
    wt_head: str | None = None  # the worktree's head and fingerprint, read again once given
    wt_state: str | None = None
    spec_sha: str | None = None  # the specification's checksum
    agent: str | None = None  # the Driver's agent id, the last one the events name once cleared
    given: str | None = None  # when the Driver had paused; None while the pause is only asked
    unreachable: str | None = None  # the Driver could not be reached: the host's words
    notes: list[str] = Field(default=[])  # the `work/handover-*.md` already there
