"""The batch's record saved and its STATUS files rewritten: what every command that changes it
uses."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Callable
from types import TracebackType
from typing import Any

from chantier.core.batch import Batch
from chantier.lifecycle.stages import stage_layout
from chantier.rails import held
from chantier.status.write import write_batch, write_dashboard


def _told(repo: Any, count: int, freed_by: str) -> Any:
    """Reserve the freed slots and tell the entitled project (`commands/surface_told.py`, loaded
    here by name, not at the start: it holds the journal, which this module cannot import)."""
    if not repo.external:
        return None
    told = importlib.import_module("chantier.commands.surface_told")
    return told.freed(repo, count, freed_by)


ON_FREED: list[Callable[[Any, int, str], Any]] = [_told]


class RenderedBatch(Batch):
    """A `Batch` that rewrites its STATUS files and the dashboard after each saved change, and,
    when a surface limit is set and the change lowered the workers it holds, reserves the freed
    slot (once the batch's lock is released; the save is never undone)."""

    def _load(self) -> None:
        super()._load()
        self._held_before = len(held(self.record))

    def after_save(self) -> None:
        write_batch(self.repo, self.record, self.dir)
        write_dashboard(self.repo, stage_layout(self.repo))

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        saved = exc_type is None and bool(self._events)
        before = getattr(self, "_held_before", 0)
        super().__exit__(exc_type, exc, tb)
        if not saved:
            return
        fell = before - len(held(self.record))
        if fell <= 0:
            return
        by = self._events[0].cr or self._events[0].kind
        try:
            for hook in ON_FREED:
                hook(self.repo, fell, by)
        except Exception as e:  # the state is saved: the slot is simply not reserved
            print(f"warning: surface slot not reserved: {e}", file=sys.stderr)
