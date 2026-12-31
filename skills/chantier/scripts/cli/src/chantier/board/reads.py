"""What the routes and the API's ops read in common: a project's state with its fingerprint, the
project lookup and the whole board's payload. No `Request`, no `Reply`: plain data."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chantier.board import costs, plansync_api
from chantier.board.address import local_url
from chantier.board.context import Context
from chantier.board.projects import Project
from chantier.board.state import origin_of, project_line, project_paths, project_state
from chantier.core import clock
from chantier.core.files import rel_in
from chantier.core.origin import normalize_origin
from chantier.forge import journal as forge_journal

if TYPE_CHECKING:
    from chantier.store import PlanStore

UNREADABLE = "the record could not be read just now"


def local_link(ctx: Context, read_only: bool = False) -> str | None:
    """The 127.0.0.1 link of a board that listens on every address (the key as it is now); with
    `read_only`, the public key's."""
    key = ctx.key.read_current() if read_only else ctx.key.current()
    return local_url(*ctx.bound, key) if ctx.bound else None


def for_read_key(ctx: Context, data: dict[str, Any]) -> dict[str, Any]:
    """The board's data as the public read-only key sees it: its `local_url` holds the public
    key, never the private one, and an ask's event holds no text (it may name a local path)."""
    if "projects" in data:
        data = {**data, "projects": [_untold(line) for line in data["projects"]]}
    return {**data, "local_url": local_link(ctx, read_only=True)} if "local_url" in data else data


def _untold(line: dict[str, Any]) -> dict[str, Any]:
    events = line.get("surface_events") or []
    kept = [{k: v for k, v in e.items() if k != "text"} for e in events]
    return {**line, "surface_events": kept}


def shown_state(state: dict[str, Any]) -> dict[str, Any]:
    """A project's state as its page reads it: the surface watch's events go on the project's
    line of the board alone."""
    return {k: v for k, v in state.items() if k != "surface_events"}


def state_of(ctx: Context, project: Project, ask: bool) -> tuple[dict[str, Any], str]:
    """The project's state and its rev: the settled fingerprint (`ctx.rev`, no walk) with the live
    cost's mark. `ask`: a page looks, so the 5-minute rule runs."""
    live = ctx.live(project)
    last = ctx.cache.peek(project.id)
    running = bool(last and last["batch"] and last["batch"]["state"] == "running")
    if ask:
        live.ask(running)
    print_ = hashlib.sha256(f"{ctx.rev(project)}\n{live.mark()}".encode()).hexdigest()
    state = ctx.cache.get(
        project.id,
        print_,
        lambda: project_state(project.id, project.repo, ctx.projects.surface_mode, live.snapshot()),
    )
    if ask and not last:
        live.ask(bool(state["batch"] and state["batch"]["state"] == "running"))
    return state, print_


def journal_entries(ctx: Context, store: PlanStore, changes: Path) -> list[dict[str, Any]]:
    """The forge journal's lines, read again only when the file's size or time moved."""
    path = changes / forge_journal.FILE
    mark = store.stat(rel_in(store.root, path))
    if mark is None:
        return []
    kept = ctx.journal_seen.get(path)
    if kept is None or kept[0] != mark:
        kept = ctx.journal_seen[path] = (mark, forge_journal.read(store, changes)[0])
    return kept[1]


def found(ctx: Context, project_id: str) -> Project | None:
    ctx.projects.refresh()
    return ctx.projects.get(project_id)


def board_data(ctx: Context) -> dict[str, Any]:
    """The whole board: its identity, the projects' lines, the seats and the planning sync."""
    ctx.projects.refresh()
    lines = [
        {**project_line(p.id, state_of(ctx, p, ask=False)[0]), **project_paths(p.repo)}
        for p in ctx.projects.all()
    ]
    return {
        "board": True,
        "version": ctx.version,
        "surface": ctx.projects.surface_mode,
        "pid": os.getpid(),
        "served": ctx.projects.served.as_posix(),
        "served_origin": origin_of(ctx.projects.served),
        "origin": normalize_origin(origin_of(ctx.projects.served)),
        "home": ctx.projects.home_id,
        "local_url": local_link(ctx),
        "seats": ctx.seats.count(),
        "projects": lines,
        "plansync": plansync_api.payload(ctx),
        "protocols": [1],
        "now": clock.now(),
    }


def costs_data(ctx: Context, project: Project) -> dict[str, Any]:
    """The recorded figures, the live one and the instant (the 5-minute rule runs)."""
    data, _ = state_of(ctx, project, ask=True)
    return {
        "recorded": costs.recorded(data),
        "live": ctx.live(project).snapshot(),
        "now": clock.now(),
    }


def state_data(ctx: Context, project: Project) -> tuple[dict[str, Any], str]:
    """The state a client is shown (the 5-minute rule runs), with its `rev` and the instant, and
    that `rev` (the fingerprint, as the ETag was)."""
    data, print_ = state_of(ctx, project, ask=True)
    return {**shown_state(data), "rev": print_, "now": clock.now()}, print_
