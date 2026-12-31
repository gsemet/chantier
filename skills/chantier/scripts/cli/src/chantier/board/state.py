"""A project's state: what the record and the planning folder say, in the shape the views draw.

It is what `collect()` was (the dashboard and batch views of `status/views.py`), plus the fields
the views need that no view has; those stay in the board's own data, never in `STATUS.json`."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chantier.board import crs, surface_events
from chantier.board.archived import recovered_after
from chantier.board.backlog import backlog_items
from chantier.board.cost_trend import live_with_trend, with_trends
from chantier.board.forge_kind import forge_of
from chantier.board.journal import since_rescan
from chantier.board.needs import needs_you
from chantier.board.times import timeline
from chantier.core import batch_records, newer_data, surface_inputs, surface_words
from chantier.core.batch import apply_batch_settings
from chantier.core.errors import ChantierError
from chantier.core.files import subject
from chantier.core.git import git
from chantier.core.records import (
    BatchRecord,
    BatchSettings,
    EventRecord,
    read_batch_json,
    read_events,
)
from chantier.core.repo import RECORDS, Repo, read_keyed
from chantier.core.seat import read_seat
from chantier.core.steering import shown_actor
from chantier.lifecycle.backlog import next_batch
from chantier.lifecycle.stages import stage_layout
from chantier.plugin_files import recorded_timing
from chantier.status.views import batch_view, dashboard_view

if TYPE_CHECKING:
    from chantier.store import PlanStore

VIEW_KEYS = (
    "state",
    "mode",
    "steering",
    "spent_usd",
    "budget_usd",
    "unpriced",
    "priced",
    "heartbeat",
    "heartbeat_stopped",
    "asks_unread",
    "orders_pending",
    "crs_total",
)
EVENTS_SHOWN = 40
SECONDS_PER_MINUTE = 60
EVENT_KINDS = (
    "open",
    "add",
    "take",
    "round",
    "gate",
    "verdict",
    "ship",
    "carry",
    "handback",
    "ask",
    "order",
    "pause",
    "note",
)
EVENT_KEYS = (
    "t",
    "actor",
    "kind",
    "cr",
    "result",
    "pr",
    "note",
    "order_kind",
    "reason",
    "command",
    "round",
)


def _events(events: list[EventRecord]) -> list[dict[str, Any]]:
    shown = [e for e in events if e.kind in EVENT_KINDS][-EVENTS_SHOWN:]
    out = []
    for e in shown:
        data = e.to_data()
        data["actor"] = shown_actor(e.actor)
        out.append({k: data[k] for k in EVENT_KEYS if data.get(k) is not None})
    return out


def steering_wake_min(d: BatchRecord) -> int | None:
    """The batch's steering wake in minutes, from the timing it opened with (the shipped defaults
    of the running plugin when the record has none). On Claude Code the session column's; on
    Copilot the longest of the columns' and the general value, so the late mark is never early."""
    timing = recorded_timing(d)
    if not timing:
        return None
    if d.host == "claude":
        found = [timing["columns"]["session"].get("steering_wake")]
    else:
        found = [timing["general"].get("steering_wake")]
        found += [c.get("steering_wake") for c in timing["columns"].values()]
    seconds = [e["value"] for e in found if e]
    return max(seconds) // SECONDS_PER_MINUTE if seconds else None


def _batch(repo: Repo, d: BatchRecord, folder: Path, events: list[EventRecord]) -> dict[str, Any]:
    view = batch_view(repo, d, folder)
    rows = crs.cr_rows(repo, d, events)
    costs = [e.t for e in events if e.kind == "cost"]
    return {
        "id": d.id,
        **{k: view[k] for k in VIEW_KEYS},
        # As recorded, not `delivery_of`: a stack that names none is drawn as a plain stack.
        "delivery": d.delivery if d.mode == "stack" else None,
        "created": d.created,
        "default_branch": repo.config["default_branch"],
        "max_rounds": (d.settings or BatchSettings()).max_rounds,
        "steering_wake_min": steering_wake_min(d),
        "slots": surface_words.slots_view(repo, d, events),
        "cost_at": costs[-1] if costs else None,
        "crs": rows,
        "timeline": timeline(events, d.crs, surface_inputs.for_batch(repo, d)),
        "merge_order": crs.merge_order(d, rows),
        "stack_lease": crs.lease_view(repo, "stack", d.stack_lease),
    }


def _history(store: PlanStore, changes: Path) -> list[Any]:
    """The batches' own records, newest first, as they are but for the CRs' `times`: a large batch's
    record grows several times over with them, and `batch.times` gives them on request."""
    files = sorted(
        store.glob(RECORDS.as_posix(), "batch-*.json"),
        key=lambda name: int(m[1]) if (m := re.search(r"(\d+)", name)) else 0,
        reverse=True,
    )
    out = []
    for name in files:
        try:
            record = json.loads(store.read_text(f"{RECORDS.as_posix()}/{name}"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict):
            newer_data.note_schema(record.get("schema"), batch_records.SCHEMA, name)
        closed = isinstance(record, dict) and record.get("state") == "closed"
        out.append(recovered_after(store, changes, record) if closed else record)
    return [_without_times(r) for r in out]


def _without_times(record: Any) -> Any:
    if not isinstance(record, dict) or not isinstance(record.get("crs"), list):
        return record
    crs = [
        {k: v for k, v in c.items() if k != "times"} if isinstance(c, dict) else c
        for c in record["crs"]
    ]
    return {**record, "crs": crs}


def _seat(repo: Repo) -> dict[str, Any] | None:
    try:
        held_by = read_seat(repo)
    except (ChantierError, OSError, ValueError):  # an unreadable seat file shows no seat
        return None
    return {"title": held_by.title, "env": held_by.env} if held_by else None


def project_state(
    project_id: str, repo: Repo, surface: bool, live: dict[str, Any] | None
) -> dict[str, Any]:
    """The project's state, read now. Nothing is written; `now` is the caller's to add."""
    with repo.store.reading():
        return _project_state(project_id, repo, surface, live)


def _project_state(
    project_id: str, repo: Repo, surface: bool, live: dict[str, Any] | None
) -> dict[str, Any]:
    dash = dashboard_view(repo, stage_layout(repo))
    folders = repo.batch_folders()
    batch = None
    events: list[EventRecord] = []
    if folders:
        d = read_batch_json(repo.store, folders[0] / "batch.json")
        apply_batch_settings(repo, d)
        events = read_events(repo.store, folders[0])
        batch = _batch(repo, d, folders[0], events)
    history = with_trends(_history(repo.store, repo.changes))
    record = d if folders else None
    return {
        "project": project_id,
        "surface": surface,
        "seat": _seat(repo),
        "batch": batch,
        "forge": forge_of({"batch": batch, "history": history}, origin_of(repo.root)),
        "events": _events(events),
        "backlog": backlog_items(
            repo.store, repo.changes, dash["backlog"], batch["id"] if batch else None
        ),
        "next_batch": next_batch(repo),
        "journal": {"count": len(since_rescan(repo.store, repo.changes))},
        "merged": dash["merged"],
        "merged_total": dash["merged_total"],
        "trashed": dash["trashed"],
        "trashed_total": dash["trashed_total"],
        "history": history,
        "live": live_with_trend(live, batch, history),
        "surface_events": surface_events.of_project(record, history, events),
    }


def _entry(c: dict[str, Any]) -> dict[str, Any]:
    return {"cr": c["cr"], "title": subject(c["title"]), "pr": c["pr"]}


_ORIGINS: dict[str, tuple[float, str]] = {}
_ORIGIN_TTL = 30.0  # seconds: the board is polled, `git` runs once in a while
_USERINFO = re.compile(r"^([a-z][a-z0-9+.-]*://)[^/@]*@")


def origin_of(root: Path) -> str:
    """The `origin` remote's URL of the repository at `root` (read from its config, no network),
    with the user and password of a `scheme://` URL removed; empty with no such remote. Kept for
    a short while, the page polls."""
    key = str(root)
    seen = _ORIGINS.get(key)
    if seen and time.monotonic() - seen[0] < _ORIGIN_TTL:
        return seen[1]
    url = (
        git("remote", "get-url", "origin", cwd=root, check=False) if root.is_dir() else ""
    )  # direct: the code repository's folder, not the planning folder
    url = _USERINFO.sub(lambda m: m.group(1), url, count=1)  # a token or a password stays here
    _ORIGINS[key] = (time.monotonic(), url)
    return url


def project_paths(repo: Repo) -> dict[str, str]:
    """Where a project is: its repository's absolute path and its `origin` URL; and, in a surface,
    its folder in the surface (`projects/<name>/`, and whole as `plan_path`) and its `repo:` as
    `checkout.yml` writes it (`.repo` when it has none)."""
    where = {"repo_path": repo.root.as_posix(), "origin": origin_of(repo.root)}
    if repo.project_dir is None or repo.surface is None:
        return where
    folder = repo.project_dir.relative_to(repo.surface).as_posix() + "/"
    written = (
        read_keyed(repo.project_dir / "checkout.yml").get("repo") or ".repo"
    )  # direct: checkout.yml, the project's folder beside the planning folder
    return {"folder": folder, "repo": written, "plan_path": repo.project_dir.as_posix(), **where}


def closed_rev(state: dict[str, Any]) -> str:
    """A short digest of the closed batch records' batch, day and cost: it changes when a batch
    closes or a record is corrected, so the Dashboard on All projects asks again. It says nothing
    of the figures themselves."""
    seen = [
        [r.get("batch"), r.get("closed"), r.get("cost_usd")]
        for r in state.get("history", [])
        if isinstance(r, dict) and r.get("state") == "closed"
    ]
    return hashlib.sha1(json.dumps(seen).encode(), usedforsecurity=False).hexdigest()[:12]


def project_line(project_id: str, state: dict[str, Any]) -> dict[str, Any]:
    """What the project picker and "All projects" draw of a project."""
    batch = state["batch"]
    rows = batch["crs"] if batch else []
    review = {c["cr"]: c for c in rows if c["to_review"]}
    ordered = [review[i] for i in batch["merge_order"]] if batch else []
    by_priority = {p: len(state["backlog"][p]) for p in ("P1", "P2", "P3", "P4")}
    needs = needs_you(state)
    events = surface_events.marked(state.get("surface_events") or [], needs)
    return {
        "id": project_id,
        "forge": state.get("forge"),
        "batch": {k: batch[k] for k in ("id", "state", "mode", "steering")} if batch else None,
        "running": bool(batch and batch["state"] == "running"),
        "working": [_entry(c) for c in rows if c["state"] == "working"],
        "blocked": [_entry(c) for c in rows if c["state"] == "blocked"],
        "to_review": [_entry(c) for c in ordered],
        "merged": sum(1 for c in rows if c["state"] == "merged"),
        "total": len(rows),
        "spent_usd": batch["spent_usd"] if batch else None,
        "budget_usd": batch["budget_usd"] if batch else None,
        "unpriced": batch["unpriced"] if batch else {},
        "inbox": len(state["backlog"]["inbox"]),
        "backlog": sum(by_priority.values()),
        "by_priority": by_priority,
        "cost_at": batch["cost_at"] if batch else None,
        "heartbeat": batch["heartbeat"] if batch else None,
        "heartbeat_stopped": batch["heartbeat_stopped"] if batch else None,
        "asks_unread": batch["asks_unread"] if batch else 0,
        "last_event_at": state["events"][-1]["t"] if state["events"] else None,
        "needs_you": needs,
        "surface_events": surface_events.linked(events, rows),
        "closed_rev": closed_rev(state),
    }
