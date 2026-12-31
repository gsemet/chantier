"""`surface read`: every project of the planning surface as "All projects" holds it, with the
surface watch's events, read now from the recorded files, with or without a Board."""

from __future__ import annotations

import argparse
from typing import Any

from chantier.board import surface_events, surface_links
from chantier.board.state import project_line, project_paths, project_state
from chantier.core import surface as surfaces
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.forge import state
from chantier.rails import usd_text

NO_BOARD = "no Chantier Board runs on this surface: links are the forge's pages or folder paths"
# The kinds of `needs_you` that wait on an answer; a block is listed after what runs and queues.
WAITING = ("question", "approval", "merge")
# An ask marked read may still wait for the user: it is listed apart, never dropped.
HEARD = "asks read by the Site Manager, maybe still waiting for you"
RUNNING = ("working", "handover", "ready")


def surface(args: argparse.Namespace) -> list[str]:
    root = surfaces.root_of()
    found = state.live_board(surfaces.home(root).git_dir)
    base = surface_links.base_of(found[0]) if found else None
    out = [f"All projects: {surface_links.all_projects(base)}" if base else NO_BOARD]
    for name, repo in surfaces.projects(root).items():
        out += _project(name, repo, base)
    return out


class _Links:
    """A project's items, each with the link that opens it: forge page, Board page, or folder."""

    def __init__(self, name: str, repo: Repo, base: str | None, batch: dict[str, Any] | None):
        self.name, self.repo, self.base, self.batch = name, repo, base, batch

    def url(self, pr: str | None, folder: str | None, of: str | None) -> str:
        planning = self.repo.changes / folder if folder else self.repo.changes
        return surface_links.link(pr, self.base, self.name, of, planning.as_posix())

    def needed(self, n: dict[str, Any]) -> str:
        what = n.get("cr") or f"inbox item {n.get('item')}"
        of = self.batch["id"] if self.batch and n.get("cr") else None
        seat = f" (session: {n['session']})" if n.get("session") else ""
        link = self.url(n.get("pr"), n.get("folder"), of)
        return f'    {what} "{n.get("title")}" [{n["kind"]}]: {link}{seat}'

    def row(self, c: dict[str, Any]) -> str:
        of = self.batch["id"] if self.batch else None
        link = self.url(c["pr"], c["folder"], of)
        return f'    {c["cr"]} "{c["title"]}" [{c["state"]}]: {link}'


def _head(name: str, batch: dict[str, Any] | None, line: dict[str, Any]) -> str:
    head = f"{name}: no batch"
    if batch:
        spent = usd_text(batch["spent_usd"] or 0, batch["unpriced"])
        budget = f" of {usd_text(batch['budget_usd'], None)}" if batch["budget_usd"] else ""
        head = (
            f"{name}: {batch['id']} {batch['state']} ({batch['mode']}), "
            f"{line['merged']} of {line['total']} merged, spent {spent}{budget}"
        )
    return f"{head}; inbox {line['inbox']}, backlog {line['backlog']}"


def _events(links: _Links, events: list[dict[str, Any]]) -> tuple[list[str], list[str], list[str]]:
    """The events that wait for the user, the asks already read, and the ended batches."""
    waits: list[str] = []
    heard: list[str] = []
    ended: list[str] = []
    by_cr = {c["cr"]: c for c in (links.batch["crs"] if links.batch else [])}
    for e in events:
        closed = e.get("closed")
        stage = f"5-archives/batches/{e['batch']}.md" if closed else "4-batch"
        pr = by_cr.get(e.get("cr") or "", {}).get("pr")
        link = links.url(pr, stage, e["batch"])
        if e["kind"] == surface_events.END:
            ended.append(f"    {e['batch']}{' (closed)' if closed else ''}: {link}")
        elif e["kind"] == surface_events.BUDGET:
            what = f"release {e['cr']}'s own amount" if e.get("cr") else "the budget"
            figures = f"{usd_text(e['spent'], None)} of {usd_text(e['amount'], None)}"
            waits.append(f"    {e['batch']} exceeded {what}: {figures}: {link}")
        elif not (e["repeat"] or e["over"]):
            asks = heard if e["read"] else waits
            asks.append(f"    ask {e['ask']} of {e['batch']}: {e['text']}: {link}")
    return waits, heard, ended


def _project(name: str, repo: Repo, base: str | None) -> list[str]:
    now = project_state(name, repo, True, None)
    line = project_line(name, now)
    line.update(project_paths(repo))
    batch = now["batch"]
    links = _Links(name, repo, base, batch)
    rows = batch["crs"] if batch else []
    needs = line["needs_you"]
    listed = {n["cr"] for n in needs}

    def of_states(*states: str) -> list[str]:
        return [links.row(c) for c in rows if c["state"] in states and c["cr"] not in listed]

    waits, heard, ended = _events(links, line["surface_events"])
    waits = [links.needed(n) for n in needs if n["kind"] in WAITING] + waits
    out = [_head(name, batch, line), f"  {_seat(repo)}"]
    for title, items in (
        ("waits for you", waits),
        (HEARD, heard),
        ("running", of_states(*RUNNING)),
        ("queued", of_states("queued")),
        ("blocked", [links.needed(n) for n in needs if n["kind"] == "blocked"]),
        ("ended batches", ended),
    ):
        if items:
            out += [f"  {title}:", *items]
    return out


def _seat(repo: Repo) -> str:
    try:
        held = read_seat(repo)
    except (ChantierError, OSError, ValueError):
        return "seat: unreadable"
    if held is None or not held.session:
        return "no Site Manager seat recorded"
    link = f", {held.link}" if held.link else ""
    where = f", on {held.env}" if held.env else ""
    return f'seat: "{held.title or "untitled"}", session {held.session}{where}{link}'
