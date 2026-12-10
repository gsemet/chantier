"""`chantier issues`: whether the project listens to the owner's `/chantier` comments on its
GitHub issues labelled `chantier`, and `on` / `off`. Role-free, no batch. `on` reads one label on
the forge and, with `--create-label`, creates it; both write only `issues.json`, which the forge
hub reads (`hub/issue_comments.py`)."""

from __future__ import annotations

import argparse
import os

from chantier import plugin_files
from chantier.board.projects import project_name
from chantier.commands.permissions import SETTINGS_SHOWN, commands_not_allowed
from chantier.connectors import github
from chantier.connectors.base import Place
from chantier.core import clock
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.hub import autostart, issue_comments, listening, state
from chantier.lifecycle.stages import changes_lock

DESCRIPTION = "chantier listens to the owner's /chantier comments here"
COLOR = "5319e7"
COST = (
    "issues: cost: while listening, the board and this session's watcher stay up with no 2 h end; "
    "the hub reads GitHub every {every} (one search of the labelled issues changed, plus one read "
    "per such issue), with your gh's rate limit; each /chantier comment wakes this session for one "
    "turn"
)
OFF = "issues: listening off; your watcher keeps its 2 h end again"
ADD_RULES = "next: on the user's yes, add the allow rules named above (help allow-rules)"


def issues(args: argparse.Namespace) -> list[str]:
    if args.create_label and args.action != "on":
        raise ChantierError("--create-label goes with `issues on`", EXIT_USAGE)
    if args.action == "on":
        return _on(Repo.find(), args.create_label)
    if args.action == "off":
        return _off(Repo.find())
    return _show(Repo.find(readonly=True))


def _refuse(text: str) -> ChantierError:
    return ChantierError(f"issues on: {text}", EXIT_PRECONDITION)


def _on(repo: Repo, create: bool) -> list[str]:
    settings = plugin_files.read_issues(repo)
    if settings.owner is None:
        raise _refuse("set issues.owner in chantier.yaml first (help issues)")
    url = issue_comments.origin_url(repo)
    place = issue_comments.github_place(url)
    if place is None:
        raise _refuse(f"only GitHub issues are read; origin is {url or 'not set'}")
    lines = _label(place, create)
    with changes_lock(repo):
        record, _ = listening.read(repo)
        if record is None or not record.listening:
            now = clock.now()
            listening.write(repo, listening.Listening(True, now, now))
    allow, lacking = _allow_line(repo)
    lines += [
        f"issues: listening on {place.repository} for {settings.owner}'s /chantier comments on "
        f"issues labelled {issue_comments.LABEL}, every {settings.every}",
        COST.format(every=settings.every),
        allow,
        *([ADD_RULES] if lacking else []),
    ]
    return [*lines, *autostart.not_running_line(repo)]


def _label(place: Place, create: bool) -> list[str]:
    """The label there, or created on `--create-label`; else a refusal."""
    if github.has_label(place, issue_comments.LABEL):
        return []
    if not create:
        raise _refuse(
            f"{place.repository} has no label {issue_comments.LABEL}; on the user's yes: "
            "chantier issues on --create-label"
        )
    github.create_label(place, issue_comments.LABEL, DESCRIPTION, COLOR)
    return [f"issues: label {issue_comments.LABEL} created on {place.repository}"]


def _allow_line(repo: Repo) -> tuple[str, bool]:
    """The commands of listening to issues the user's settings do not let through, and whether
    any is lacking. The settings are Claude Code's, as for preflight's P10."""
    try:
        host = plugin_files.detect_host()
    except ChantierError:
        host = "claude"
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


def _off(repo: Repo) -> list[str]:
    with changes_lock(repo):
        record, unreadable = listening.read(repo)
        if record is not None and record.listening:
            listening.write(repo, record._replace(listening=False))
        elif unreadable:  # it reads as off; written whole again
            now = clock.now()
            listening.write(repo, listening.Listening(False, now, now))
    return [OFF]


def _show(repo: Repo) -> list[str]:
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
    hub = (state.read(repo.git_dir).get(state.HUB) or {}).get("projects") or {}
    entry = hub.get(project_name(repo)) or {}
    error = entry.get("issues_error")
    said = f"{error} (at {entry.get('issues_error_at')})" if error else "none"
    return [
        first,
        f"issues: repository {where}, owner {settings.owner or 'not set (issues.owner)'}, "
        f"every {settings.every}",
        f"issues: read_at {record.read_at if record else 'never'}; the hub's last error: {said}",
    ]
