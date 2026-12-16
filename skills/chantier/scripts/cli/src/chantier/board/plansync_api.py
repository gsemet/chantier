"""The board's view of the planning sync: the `plansync` entry of `board.get`, and the one
action, the `plansync.sync` op (behind the key like every write): it touches
`board-sync.wake`. No start, stop or approve: the planning sync lives as long as the board does."""

from __future__ import annotations

from typing import Any

from chantier.board.context import Context
from chantier.core import clock
from chantier.forge import lock
from chantier.plansync import lines, record


def payload(ctx: Context) -> dict[str, Any]:
    """The `plansync` entry as read, `{"state": "off"}` with none (project mode included)."""
    home = ctx.projects.home
    return record.read(home.git_dir) if home.external else {"state": record.OFF}


def sync_data(ctx: Context) -> tuple[dict[str, Any], int]:
    """Ask the planning sync for a cycle at once; 409 with the refusal's text when none is
    running."""
    home = ctx.projects.home
    shown = payload(ctx)
    if not home.external or shown.get("state") in (record.OFF, record.STOPPED):
        refusal = lines.refusal("sync now", home.git_dir)
        return {"error": refusal, "code": "off", "plansync": shown}, 409
    lock.wake(home.git_dir)
    return {"plansync": shown, "now": clock.now()}, 200
