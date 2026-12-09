"""The statuses of a CR that ended: one definition, for every reader."""

from __future__ import annotations

ABANDONED = "abandoned"  # a release that acted, and that the user declared abandoned
DONE = "done"  # handed back with no PR (`--no-pr`) and accepted by the user (`order accept`)
# merged (a release: released), done, cancelled (it left the batch) or abandoned: nothing is left
# to do
ENDED = frozenset({"merged", DONE, "cancelled", ABANDONED})
