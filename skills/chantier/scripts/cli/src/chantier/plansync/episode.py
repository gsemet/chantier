"""A precondition's episode (the spec's C.6): one `sync-blocked@1` when it starts, whatever its
reason becomes, and one `sync-resumed@1` when it ends. An episode that held a path unmerged
(CR-571) ends its line only once a cycle completes, and one that goes on from the stash conflict's
own failed step is that step's episode: no second line, and its end is that step's
`sync-resumed@1`, told by `_finish`."""

from __future__ import annotations

from typing import Any

from chantier.plansync import record as rec
from chantier.plansync.blocking import UNMERGED
from chantier.plansync.failing import FAILED_STEPS, Failing


class Episode(Failing):
    """A mixin of `PlanSync`, which sets these."""

    episode: str | None  # the blocked reason the precondition episode started with
    unmerged_seen: bool  # the episode held a path unmerged
    unmerged_over: bool  # an unmerged episode ended: its line waits for a completed cycle
    stash_told: tuple[Any, ...] | None  # `told` of the stash conflict's failed step

    def _episode_starts(self, reason: str, text: str, where: list[str]) -> None:
        """A precondition blocks the cycle: its line, once per episode."""
        if reason == UNMERGED:
            self.unmerged_seen = True
        if self.episode is not None:
            return
        self.episode = reason
        if reason == UNMERGED and (self.unmerged_over or self._joined()):
            self.unmerged_over = False  # the same episode goes on: no second line
            return
        audience = self._holding(where) or None
        self._tell({"type": "sync-blocked@1", "reason": reason, "text": rec.cut(text)}, audience)

    def _episode_ends(self) -> None:
        """Every precondition passes. An unmerged episode's line waits for a completed cycle
        (`_episode_resumed`), or is its stash conflict's, told by `_finish`; the others' is told
        now, as before."""
        if self.episode is None:
            return
        self.episode = None
        if self.unmerged_seen:
            self.unmerged_seen = False
            self.unmerged_over = not self._joined()
        elif self.record["state"] == rec.BLOCKED and self.record["reason"] not in FAILED_STEPS:
            self._tell({"type": "sync-resumed@1", "after": "blocked"})

    def _episode_resumed(self) -> None:
        """A cycle completed: the line of an unmerged episode that ended before it."""
        if self.unmerged_over:
            self.unmerged_over = False
            self._tell({"type": "sync-resumed@1", "after": "blocked"})

    def _joined(self) -> bool:
        """The told failed step is the stash conflict's own (the cycle whose autostash git could
        not reapply ends `blocked (git-error)`): its unmerged paths are the same episode."""
        return self.told is not None and self.told == self.stash_told
