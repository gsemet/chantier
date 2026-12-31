"""The API's topics: what a client watches. Each topic's `read(ctx, args, last)` gives the rev
of its whole value now and the value, or no value when the rev is `last` (nothing to send); None
for a project the server does not serve. The push loop and a long-poll call it."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from chantier.board import costs, history_page, journal, overview, prs, reads
from chantier.board.api import ops, times
from chantier.board.context import Context
from chantier.board.projects import Project
from chantier.core import clock
from chantier.core.files import rel_in
from chantier.forge import journal as forge_journal
from chantier.forge import schemas, schemas_newest

Reading = tuple[str, dict[str, Any] | None] | None
Read = Callable[[Context, Any, str | None], Reading]


# What the public read-only key may watch; any other topic needs the private key.
READ_TOPICS = frozenset({"board", "project", "costs", "prs", "journal", "events"})


def _hash(*parts: Any) -> str:
    text = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def _unchanged(rev: str, last: str | None, value: Callable[[], dict[str, Any]]) -> Reading:
    return (rev, None) if rev == last else (rev, value())


def _on_project(read: Callable[[Context, Project, Any, str | None], Reading]) -> Read:
    def run(ctx: Context, a: Any, last: str | None) -> Reading:
        project = reads.found(ctx, a.project)
        return None if project is None else read(ctx, project, a, last)

    return run


def _board(ctx: Context, a: Any, last: str | None) -> Reading:
    data = overview.board_data(ctx)
    rev = _hash(*(data[k] for k in ("projects", "seats", "plansync", "activity", "newer")))
    return _unchanged(rev, last, lambda: data)


def _project(ctx: Context, project: Project, a: Any, last: str | None) -> Reading:
    state, print_ = reads.state_of(ctx, project, ask=True)
    return _unchanged(
        print_, last, lambda: {**reads.shown_state(state), "rev": print_, "now": clock.now()}
    )


def _costs(ctx: Context, project: Project, a: Any, last: str | None) -> Reading:
    state, _ = reads.state_of(ctx, project, ask=True)
    recorded, live = costs.recorded(state), ctx.live(project)
    rev = _hash(live.mark(), recorded)
    return _unchanged(
        rev,
        last,
        lambda: {"recorded": recorded, "live": live.snapshot(), "now": clock.now()},
    )


def _answer(ctx: Context, project: Project, batch: str | None) -> dict[str, Any]:
    """The PRs' answer; a batch whose PRs are all done (or a closed one) is not read again
    until a PR joins it."""
    state, _ = reads.state_of(ctx, project, ask=False)
    shown, links = prs.watched(state, batch)
    key = (project.id, str(shown))
    kept = ctx.prs_done.get(key)
    if kept and kept[0] == links:
        return kept[1]
    found = prs.answer(ctx.reads, project.id, state, project.repo, batch)
    if found["all_done"] or found["closed"]:
        ctx.prs_done[key] = (links, found)
    else:
        ctx.prs_done.pop(key, None)
    return found


def _prs(ctx: Context, project: Project, a: Any, last: str | None) -> Reading:
    found = _answer(ctx, project, a.batch)
    rev = _hash({k: v for k, v in found.items() if k != "now"})
    return _unchanged(rev, last, lambda: found)


def _history(ctx: Context, a: Any, last: str | None) -> Reading:
    """The History page's reading; `*` asks for every project of the surface at once."""
    if a.project == history_page.ALL:
        ctx.projects.refresh()
        found = history_page.answer(ctx, ctx.projects.all(), a.period, a.date, a.tz)
    else:
        project = reads.found(ctx, a.project)
        if project is None:
            return None
        found = history_page.answer(ctx, project, a.period, a.date, a.tz)
    rev = _hash({k: v for k, v in found.items() if k != "now"})
    return _unchanged(rev, last, lambda: found)


def _journal(ctx: Context, project: Project, a: Any, last: str | None) -> Reading:
    store = project.repo.store
    info = store.stat(rel_in(store.root, project.repo.changes / journal.FILE))
    rev = "-" if info is None else f"{info[0]}:{info[1]}"
    return _unchanged(rev, last, lambda: ops.journal_data(project))


def _told(entry: dict[str, Any]) -> dict[str, Any]:
    """The line with `text`, its type's sentence, when the type is published and its payload is
    accepted; as it is otherwise (an unknown type, a newer version, a refused payload)."""
    type_ = entry.get("type")
    found = schemas.PUBLISHED.get(type_) if isinstance(type_, str) else None
    if found is None or forge_journal.newer(entry) or not entry.get("audience"):
        return entry
    payload = {k: v for k, v in entry.items() if k not in forge_journal.HEADER}
    if schemas.check(type_, payload) is not None:
        return entry
    return {**entry, "text": found.text(entry)}


def _events(ctx: Context, project: Project, a: Any, last: str | None) -> Reading:
    entries = reads.journal_entries(ctx, project.repo.store, project.repo.changes)
    if last is not None and last.isdigit():
        cursor = int(last)
    else:
        cursor = a.after if a.after is not None else forge_journal.last_seq(entries)
    lines = sorted(
        (e for e in entries if type(e.get("seq")) is int and e["seq"] > cursor), key=_seq
    )
    lines = lines[: times.MAX_LINES]
    rev = str(lines[-1]["seq"] if lines else cursor)
    if last is not None and not lines:
        return rev, None
    # an untold line moves the rev and is sent to no one: not to a watcher, `live` or the web page
    return rev, {"lines": [_told(e) for e in lines if not schemas_newest.untold(e)]}


def _seq(entry: dict[str, Any]) -> int:
    return int(entry["seq"])


def _griller(ctx: Context, project: Project, a: Any, last: str | None) -> Reading:
    value = ctx.griller.get(project, a.item)
    rev = _hash(value)
    return _unchanged(rev, last, lambda: {**value, "now": clock.now()})


READS: dict[str, Read] = {
    "board": _board,
    "project": _on_project(_project),
    "costs": _on_project(_costs),
    "prs": _on_project(_prs),
    "history": _history,
    "journal": _on_project(_journal),
    "events": _on_project(_events),
    "griller": _on_project(_griller),
}


def read(ctx: Context, name: str, a: Any, last: str | None) -> Reading:
    return READS[name](ctx, a, last)
