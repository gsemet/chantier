"""The statuses of a CR that ended: one definition, for every reader."""

from __future__ import annotations

ABANDONED = "abandoned"  # a release that acted, and that the user declared abandoned
# merged (a release: released), cancelled (it left the batch) or abandoned: nothing is left to do
ENDED = frozenset({"merged", "cancelled", ABANDONED})
