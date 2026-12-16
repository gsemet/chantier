"""A failed cycle of the planning sync (a failed git step, or any exception a cycle raised):
counted in
the entry's `failure`, with `since`, the first failing cycle of the episode, and told once per
episode by one `sync-blocked@1`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.core import clock
from chantier.plansync import record as rec
from chantier.plansync.surface import Surface

GIT_ERROR = "git-error"
PATH_TOO_LONG = "path-too-long"
FAILED_STEPS = (GIT_ERROR, PATH_TOO_LONG)
PATH_SHOWN = 150
CYCLES_TO_BLOCK = 2
READ_STEPS_DONE = 4  # a step below this one raised before the reads of the cycle were done


def since(failure: dict[str, Any] | None) -> str:
    """The episode's start: the `since` of the failure it replaces, else now."""
    return str((failure or {}).get("since") or clock.now())


class Failing(Surface):
    """A mixin of `PlanSync`, which sets these and `_set`."""

    record: dict[str, Any]
    root: Path
    step: int
    told: tuple[Any, ...] | None

    def _set(self, kind: str, reason: str = "", text: str = "") -> None:
        raise NotImplementedError  # the planning sync's

    def _remember_failure(self, text: str, reason: str = GIT_ERROR, path: str = "") -> None:
        """Count a failed cycle in `failure`; its `since` is the episode's first failing cycle,
        carried over when the step or the text changes, cleared only by `_finish`."""
        r = self.record
        f = r["failure"]
        if f and f["step"] == self.step and f["text"] == text:
            f["cycles"] += 1
        else:
            r["failure"] = {"step": self.step, "text": text, "cycles": 1, "since": since(f)}
            if reason != GIT_ERROR:
                r["failure"].update(reason=reason, path=path)

    def _long_text(self, path: str) -> str:
        """`<n> characters: <path>`: n is the absolute path's length, the path as git names it
        (relative to the surface), whole up to PATH_SHOWN characters, else its start and `...`."""
        shown = path if len(path) <= PATH_SHOWN else path[:PATH_SHOWN] + "..."
        return rec.cut(f"{len(str(self.root / path))} characters: {shown}")

    def _block_git_error(self, failure: dict[str, Any]) -> None:
        """`blocked` with the failure's reason; one `sync-blocked@1` per episode (`told`), to the
        projects holding the path, else those someone reads; none known: the next failure tries."""
        reason = failure.get("reason", GIT_ERROR)
        self._set(rec.BLOCKED, reason, failure["text"])
        key = (failure["step"], failure["text"])
        if self.told != key:
            holders = self._holding([failure["path"]]) if reason == PATH_TOO_LONG else []
            audience = holders or [r for r in self.projects.values() if self._heard(r)]
            if not audience:
                return
            self.told = key
            self._tell(
                {"type": "sync-blocked@1", "reason": reason, "text": failure["text"]}, audience
            )
