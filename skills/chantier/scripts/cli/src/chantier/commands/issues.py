"""`chantier issues`: whether the project listens to the owner's `/chantier` comments on its
GitHub issues labelled `chantier`, and what each issue's Griller and state comment hold; `on` and
`off`; and the dispatch of `assign`, `claim`, `release`, `budget` and `sync` to their modules.
Role-free, no batch. `on` reads the repository's labels on the forge and, with `--create-label`,
creates the missing ones; every write is to `issues.json`, which the forge reader reads
(`forge/issue_comments.py`)."""

from __future__ import annotations

import argparse
import os
from collections.abc import Callable

from chantier import plugin_files
from chantier.board.projects import project_name
from chantier.commands.issues_budget import budget
from chantier.commands.issues_claims import assign, claim, release
from chantier.commands.issues_common import check_args
from chantier.commands.issues_spend import limit, spent
from chantier.commands.issues_sync import sync
from chantier.commands.permissions import SETTINGS_SHOWN, commands_not_allowed
from chantier.connectors import github
from chantier.connectors.base import Place
from chantier.core import clock
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo
from chantier.forge import autostart, issue_claims, issue_comments, issues_file, listening, state
from chantier.lifecycle import issue_sync

DESCRIPTION = "chantier listens to the owner's /chantier comments here"
COLOR = "5319e7"
PRIORITY_COLOURS = {"P1": "b60205", "P2": "d93f0b", "P3": "fbca04", "P4": "c2e0c6"}
PRIORITY_DESCRIPTION = "chantier priority"
IDLE_PER_DAY = "2.10"  # USD, 48 idle wakes: modelled, not measured (a cache that outlives 30 min)
WAKES_PER_DAY = 48
HOST_NAMES = {"claude": "Claude Code", "copilot": "Copilot"}
COST = (
    "issues: cost: while listening, the board and this session's watcher stay up with no 2 h end; "
    "the forge reader reads GitHub every {every} (one search of the labelled issues changed, "
    "plus one read "
    "per such issue), with your gh's rate limit; each /chantier comment wakes this session for one "
    "turn"
)
GRILLERS = (
    "; on T3 Code each issue with a /chantier comment gets its own Griller session, which spends "
    "up to ${budget:g} before your yes; with no comment it is woken up to {wakes} times in 24 h "
    "(about ${idle} a day, counted in that budget), then ends"
)
ACKNOWLEDGES = "; on {host} chantier only acknowledges (no issue Griller here)"
OFF = "issues: listening off; your watcher keeps its 2 h end again"
ADD_RULES = "next: on the user's yes, add the allow rules named above (help allow-rules)"


def issues(args: argparse.Namespace) -> list[str]:
    check_args(args)
    if args.action is None:
        return _show(Repo.find(readonly=True), args.spend)
    return ACTIONS[args.action](Repo.find(), args)


def _refuse(text: str) -> ChantierError:
    return ChantierError(f"issues on: {text}", EXIT_PRECONDITION)


def _on(repo: Repo, args: argparse.Namespace) -> list[str]:
    settings = plugin_files.read_issues(repo)
    if settings.owner is None:
        raise _refuse("set issues.owner in chantier.yaml first (help issues)")
    url = issue_comments.origin_url(repo)
    place = issue_comments.github_place(url)
    if place is None:
        raise _refuse(f"only GitHub issues are read; origin is {url or 'not set'}")
    lines = _labels(place, args.create_label)
    listening.turn_on(repo, clock.now())
    allow, lacking = _allow_line(repo)
    lines += [
        f"issues: listening on {place.repository} for {settings.owner}'s /chantier comments on "
        f"issues labelled {issue_comments.LABEL}, every {settings.every}",
        _cost(settings.every, settings.budget),
        allow,
        *([ADD_RULES] if lacking else []),
    ]
    return [*lines, *autostart.not_running_line(repo)]


def _labels(place: Place, create: bool) -> list[str]:
    """The label `chantier` there, or a refusal; with `--create-label`, it and `P1` to `P4`
    created where missing, else the missing priorities named."""
    found = {name.lower() for name in github.labels(place)}
    missing = [x for x in (issue_comments.LABEL, *PRIORITY_COLOURS) if x.lower() not in found]
    if not create:
        if issue_comments.LABEL in missing:
            raise _refuse(
                f"{place.repository} has no label {issue_comments.LABEL}; on the user's yes: "
                "chantier issues on --create-label"
            )
        if not missing:
            return []
        return [
            f"issues: labels missing: {', '.join(missing)}; on the user's yes: chantier issues "
            "on --create-label"
        ]
    lines = []
    for label in missing:
        if label == issue_comments.LABEL:
            github.create_label(place, label, DESCRIPTION, COLOR)
        else:
            github.create_label(place, label, PRIORITY_DESCRIPTION, PRIORITY_COLOURS[label])
        lines.append(f"issues: label {label} created on {place.repository}")
    return lines


def _host() -> str:
    try:
        return plugin_files.detect_host()
    except ChantierError:
        return "claude"


def _cost(every: str, each: float) -> str:
    """What listening costs on this host: an issue Griller runs on T3 Code only."""
    host = _host()
    if host != "t3code":
        return COST.format(every=every) + ACKNOWLEDGES.format(host=HOST_NAMES[host])
    return COST.format(every=every) + GRILLERS.format(
        budget=each, wakes=WAKES_PER_DAY, idle=IDLE_PER_DAY
    )


def _allow_line(repo: Repo) -> tuple[str, bool]:
    """The commands of listening to issues the user's settings do not let through, and whether
    any is lacking. The settings are Claude Code's, as for preflight's P10."""
    host = _host()
    if host != "claude" and not os.environ.get("CLAUDE_CODE_ENTRYPOINT"):
        return f"issues: allow rules not checked on this host ({host}; help allow-rules)", False
    gaps, unreadable = commands_not_allowed(repo, {"issues"})
    gap = gaps["issues"]
    note = f" (unreadable: {', '.join(unreadable)})" if unreadable else ""
    if not gap.missing:
        return f"issues: allow rules ok{note}", False
    rules = plugin_files.skill_dir().as_posix() + "/references/hosts/claude-code.md"
    denied = f"; denied: {'; '.join(gap.blocked)}" if gap.blocked else ""
    return (
        f"issues: {gap.missing} of {gap.total} commands its agents run are not allowed by your "
        f"settings ({SETTINGS_SHOWN}){note}: {'; '.join(gap.named)}{denied}; the rules are in "
        f'{rules}, "Allow rules"'
    ), True


def _off(repo: Repo, args: argparse.Namespace) -> list[str]:
    listening.turn_off(repo, clock.now())
    return [OFF]


def _issue_lines(repo: Repo, each: float, spend: bool) -> list[str]:
    """One line per issue chantier holds something of; its spend only when asked, as pricing it
    reads transcripts."""
    found = issue_claims.entries(issues_file.read(repo)[0])
    lines = []
    for number, held in sorted(found.items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0):
        said = (
            f"#{number} {held.get('cr') or 'no CR'} griller {held.get('session') or 'none'} "
            f"(last answer {held.get('last_at') or 'none'})"
        )
        if spend:
            cost = spent(repo, held)
            said += f" spent ${cost.usd:.2f} of ${limit(each, held):g}"
            said += f" (not all read: {cost.unread})" if cost.unread else ""
        lines.append(f"{said} synced {issue_sync.describe(held.get('synced'))}")
    return lines


def _show(repo: Repo, spend: bool) -> list[str]:
    settings = plugin_files.read_issues(repo)
    record, unreadable = listening.read(repo)
    if unreadable:
        first = f"issues: listening off ({unreadable})"
    elif record is None:
        first = "issues: listening off"
    elif record.listening:
        first = f"issues: listening on since {record.on_at}"
    else:
        first = f"issues: listening off (last turned on {record.on_at})"
    url = issue_comments.origin_url(repo)
    place = issue_comments.github_place(url)
    where = place.repository if place else f"none on GitHub (origin {url or 'not set'})"
    reader = (state.read(repo.git_dir).get(state.FORGE) or {}).get("projects") or {}
    entry = reader.get(project_name(repo)) or {}
    error = entry.get("issues_error")
    said = f"{error} (at {entry.get('issues_error_at')})" if error else "none"
    return [
        first,
        f"issues: repository {where}, owner {settings.owner or 'not set (issues.owner)'}, "
        f"every {settings.every}",
        f"issues: read_at {record.read_at if record else 'never'}; the forge reader's last error: "
        f"{said}",
        *_issue_lines(repo, settings.budget, spend),
    ]


ACTIONS: dict[str, Callable[[Repo, argparse.Namespace], list[str]]] = {
    "on": _on,
    "off": _off,
    "assign": assign,
    "claim": claim,
    "release": release,
    "budget": budget,
    "sync": sync,
}
