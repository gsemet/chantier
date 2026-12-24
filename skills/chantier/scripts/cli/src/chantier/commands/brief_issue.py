"""What `brief` says of an issue's Griller (a steering role that works on a CR folder): the
folder, whatever its stage, the issue its `issue:` line names, the repository, the owner whose
comments it answers and its session title."""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from chantier.commands.brief_parts import refuse
from chantier.commands.session_title import session_title
from chantier.core.repo import Repo
from chantier.forge import issue_comments
from chantier.lifecycle import issue_sync
from chantier.lifecycle.stages import cr_folder_arg
from chantier.plugin_files import read_issues


class IssueFacts(NamedTuple):
    lines: list[str]
    title: str
    folder: Path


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
