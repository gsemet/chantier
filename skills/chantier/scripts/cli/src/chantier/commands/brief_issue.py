"""What `brief` says of an issue's Griller (a steering role that works on a CR folder): the
folder, whatever its stage, the issue its `issue:` line names, the repository, the owner whose
comments it answers and its session title; and the session titles `brief` gives."""

from __future__ import annotations

import socket
from pathlib import Path
from typing import NamedTuple

from chantier.board.projects import project_name
from chantier.commands.brief_parts import refuse
from chantier.core.repo import Repo
from chantier.forge import issue_comments
from chantier.lifecycle import issue_sync
from chantier.lifecycle.stages import cr_folder_arg
from chantier.plugin_files import read_issues


class IssueFacts(NamedTuple):
    lines: list[str]
    title: str
    folder: Path


def _upper_first(word: str) -> str:
    return word[:1].upper() + word[1:]


def session_title(repo: Repo, icon: str, subject: str) -> str:
    """A session title by the rule of `references/topics/titles.md`: the code (the first label of
    the machine's name, its first 6 characters, first letter uppercase), the icon, the project,
    ` · <subject>`."""
    code = _upper_first(socket.gethostname().split(".", 1)[0][:6])
    return f"[{code}] {icon} {_upper_first(project_name(repo))} · {subject}"


def issue_facts(repo: Repo, unit: str) -> IssueFacts:
    folder = cr_folder_arg(repo, unit).resolve()
    place = issue_comments.github_place(issue_comments.origin_url(repo))
    number = issue_sync.number_in(repo, folder, place) if place else None
    if place is None or number is None:
        raise refuse(
            f"{unit} has no issue: line naming an issue of the repository `origin` names on GitHub"
        )
    title = session_title(repo, "⚙️", f"Issue #{number}")
    lines = [
        f"CR folder: {folder.as_posix()}",
        f"issue: #{number} {issue_comments.link_of(place, number)}",
        f"repository: {place.repository}",
        f"owner: {read_issues(repo).owner or 'not set (issues.owner)'}",
        f"session title: {title}",
    ]
    return IssueFacts(lines, title, folder)
