"""What the surface watch has told, one file a session (`<git>/chantier/surface-watch/`), and the
lines of what it has not: the Board's "All projects" data in, each new occurrence out once."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.board import surface_events, surface_links
from chantier.core.files import read_json, write_json
from chantier.rails import usd_text

Line = dict[str, Any]  # a project's line of the Board's data

NEEDS = {
    "blocked": "is blocked and waits for you",
    "question": "has a question waiting for you",
    "approval": "waits for your approval",
    "merge": "is ready to merge",
}
# The keys kept once their event is gone: an end holds its CRs, so it is the same from the pause
# to the close, and an ask's id is never used again. Another key that comes back is new.
KEPT = (f"{surface_events.END}:", f"{surface_events.ASK}:")


class Told:
    """The keys told, by project. `news` marks what it returns; `save` writes it all, so a watch
    that stops before its lines are printed tells them again."""

    def __init__(self, path: Path) -> None:
        self.path = path
        try:
            data = read_json(path)
            self.projects = {name: set(keys) for name, keys in data["projects"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.projects = {}

    def save(self) -> None:
        kept = {name: sorted(keys) for name, keys in self.projects.items()}
        write_json(self.path, {"projects": kept})

    def news(self, lines: list[Line], base: str | None) -> list[str]:
        """The new events of each project's line, as the lines to print. A project seen for the
        first time tells what is open now, and keeps quiet on its closed batches and on the asks
        already read."""
        out: list[str] = []
        for line in lines:
            first = line["id"] not in self.projects
            told = self.projects.setdefault(line["id"], set())
            needs = line.get("needs_you") or []
            events = line.get("surface_events") or []
            open_now = {e["key"] for e in [*needs, *events]}
            told &= open_now | {k for k in told if k.startswith(KEPT)}
            for entry in needs:
                if entry["key"] not in told:
                    out.append(_needs(line, entry, base))
            for event in events:
                if event["key"] not in told and not _quiet(event, first):
                    out.append(_event(line, event, base))
            told |= open_now
        return out


class Awaited:
    """The batches a relayed go is to open (`--await-batch`), in a file of its own: the run that
    records one may not be the watch that waits for it. Each entry ends once what its project runs
    changes (a batch opens where none ran, or the one that ran pauses, closes or gives way), or at
    its time, which no restart of the watch moves."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read(self) -> dict[str, Any]:
        try:
            data = read_json(self.path)
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def add(self, project: str, running: str | None, until: float) -> None:
        write_json(self.path, {**self._read(), project: {"batch": running, "until": until}})

    def pending(self, lines: list[Line], now: float) -> bool:
        """Whether a batch is still awaited at `now`, given the Board's lines; the others go."""
        held = self._read()
        if not held:
            return False
        running = {x["id"]: _batch(x) for x in lines if x.get("running")}
        left = {
            project: entry
            for project, entry in held.items()
            if now < entry["until"] and running.get(project) == entry["batch"]
        }
        if left != held:
            write_json(self.path, left)
        return bool(left)


def _quiet(event: dict[str, Any], first: bool) -> bool:
    if event.get("repeat") or event.get("over"):
        return True
    return first and bool(event.get("closed") or event.get("read"))


def _batch(line: Line) -> str | None:
    return (line.get("batch") or {}).get("id")


def _row(line: Line, cr: str | None) -> dict[str, Any]:
    rows = [*line.get("to_review", []), *line.get("working", []), *line.get("blocked", [])]
    return next((r for r in rows if r["cr"] == cr), {})


def _title(title: str | None) -> str:
    return f' "{title}"' if title else ""


def _needs(line: Line, n: dict[str, Any], base: str | None) -> str:
    project, planning = line["id"], f"{line.get('plan_path')}/changes"
    folder = f"{planning}/{n['folder']}" if n.get("folder") else planning
    cr = n.get("cr")
    what = cr or f"inbox item {n.get('item')}"
    batch = _batch(line) if cr else None
    url = surface_links.link(n.get("forge_page"), base, project, batch, folder)
    place = ""
    if n["kind"] == "merge" and n.get("merge_total"):
        place = f" ({n.get('merge_place')} of {n['merge_total']} in the merge order)"
    seat = f" (Site Manager: {n['session']})" if n.get("session") else ""
    words = NEEDS.get(n["kind"], n["kind"])
    return f"watch: {project}: {what}{_title(n.get('title'))} {words}{place}: {url}{seat}"


def _event(line: Line, e: dict[str, Any], base: str | None) -> str:
    project, batch = line["id"], e["batch"]
    stage = f"5-archives/batches/{batch}.md" if e.get("closed") else "4-batch"
    folder = f"{line.get('plan_path')}/changes/{stage}"
    row = _row(line, e.get("cr"))
    url = surface_links.link(e.get("forge_page"), base, project, batch, folder)
    cr = f"{e['cr']}{_title(row.get('title'))}" if e.get("cr") else None
    if e["kind"] == surface_events.END:
        said = f"{batch} ended, every CR of it"
    elif e["kind"] == surface_events.BUDGET:
        figures = f"({usd_text(e['spent'], None)} of {usd_text(e['amount'], None)})"
        over = f"the release {cr} of {batch} spent its own amount" if cr else None
        said = f"{over or f'{batch} exceeded its budget'} {figures}"
    else:
        about = f" on {cr}" if cr else ""
        text = f": {e['text']}" if e.get("text") else ""
        said = f"{batch} has a new ask for you{about} ({e['ask']}){text}"
    return f"watch: {project}: {said}: {url}"
