"""The batch's figures, its merged CRs and this machine's services, as `status` prints them: the
same words as the Chantier Pane pane's figures line and Services section, from the same reading of
the
record (`views.batch_figures`, `write.services_view`). Read-only; never a private key or link."""

from __future__ import annotations

from typing import Any

from chantier.board.key import public_key
from chantier.board.start_lines import read_only_lines
from chantier.core import observation
from chantier.core.clock import age_minutes
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.forge import autostart
from chantier.rails import spent_text
from chantier.status.views import batch_figures
from chantier.status.write import services_view

COUNT_ORDER = ("merged", "done", "ready", "working", "handover", "blocked", "queued", "cancelled")
HOUR, DAY = 60, 1440  # minutes
NO_READ_KEY = "no read-only link: the server's record holds no read-only key"


def span(minutes: float) -> str:
    """Minutes as `45 min`, `3 h 20 min` or `2 d 4 h` (the pane's `span`)."""
    m = max(0, round(minutes))
    if m < HOUR:
        return f"{m} min"
    if m < DAY:
        return f"{m // HOUR} h {m % HOUR} min"
    return f"{m // DAY} d {(m % DAY) // HOUR} h"


def counts_text(counts: dict[str, int], total: int) -> str:
    """`18 CRs: 15 merged, 1 ready, 2 working`, in the pane's order of the states."""
    names = [k for k in COUNT_ORDER if k in counts]
    names += sorted(k for k in counts if k not in COUNT_ORDER)
    shown = ", ".join(f"{counts[k]} {k}" for k in names if counts[k] > 0)
    return f"{total} CRs: {shown or 'none'}"


def per_merged(merged: list[dict[str, Any]]) -> float | None:
    """The mean cost of the merged CRs that have one; None when none is priced."""
    costs = [m["cost_usd"] for m in merged if m.get("cost_usd") is not None]
    return sum(costs) / len(costs) if costs else None


def figures_text(fig: dict[str, Any], spent: str) -> str:
    """The figures line's content, the pane's words: counts; started; spent; per merged CR."""
    parts = [counts_text(fig["counts"], fig["crs_total"])]
    try:
        started = age_minutes(fig.get("created"))
    except ValueError:  # an unreadable creation time: no start said, nothing guessed
        started = None
    if started is not None:
        parts.append(f"started {span(started)} ago")
    parts.append(f"spent {spent}")
    mean = per_merged(fig["merged"])
    parts.append("no merged CR priced yet" if mean is None else f"${mean:.2f} per merged CR")
    return "; ".join(parts)


def _cost(usd: float | None) -> str:
    return "-" if usd is None else f"${usd:.2f}"


def merged_lines(fig: dict[str, Any]) -> list[str]:
    """The batch's merged CRs, newest merge first, uncapped, indented under their heading."""
    merged = fig["merged"]
    if not merged:
        return ["merged in this batch: none yet"]
    head = f"merged in this batch ({len(merged)} of {fig['crs_total']}):"
    rows = [
        f"  {m['cr']} {m['title']} | {m['pr'] or '-'} | {_cost(m['cost_usd'])} | {m['when'] or '-'}"
        for m in merged
    ]
    return [head, *rows]


def server_line(repo: Repo, server: dict[str, Any] | None) -> str:
    """The Chantier Board: PID, version, build, and the public read-only link only. A logged-in
    machine is told no build: it is a folder of the Board's machine."""
    if server is None:
        return "server: not running"
    build = f"{server.get('build_note') or server.get('source') or 'source unknown'}, "
    if observation.environment():
        build = ""
    found = read_only_lines(server["host"], server["port"], public_key(repo))
    link = found[0] if found else NO_READ_KEY
    return f"server: running, PID {server['pid']}, chantier {server['version']}, {build}{link}"


def watcher_line(watchers: list[str]) -> str:
    """This project's watcher: this session's, another session's (by id), or none."""
    if autostart.session_key() in watchers:
        return "watcher: this session's runs"
    if watchers:
        return f"watcher: another session's runs ({', '.join(watchers)})"
    return "watcher: not running"


def status_block(repo: Repo, d: BatchRecord) -> list[str]:
    """`status`'s block: the figures line, the merged CRs, the server and the watcher."""
    fig = batch_figures(repo, d, repo.changes)
    services = services_view(repo)
    watchers = [w for w in services["watchers"] if isinstance(w, str)]
    return [
        f"figures: {figures_text(fig, spent_text(d))}",
        *merged_lines(fig),
        server_line(repo, services["board"]),
        watcher_line(watchers),
    ]
