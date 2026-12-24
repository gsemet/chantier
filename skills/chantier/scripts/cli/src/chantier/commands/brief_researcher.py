"""The facts of the Researcher's brief: a study runs in a session of its own, in no batch, on a
folder that is optional."""

from __future__ import annotations

from pathlib import Path

from chantier.commands.brief_folder import cr_folder
from chantier.commands.session_title import session_title
from chantier.core.repo import Repo
from chantier.plugin_files import project_instructions

RESEARCHER = "researcher"


def researcher_facts(
    repo: Repo, unit: str | None, host: str
) -> tuple[list[str], list[str], Path | None]:
    """`(lines, titles, folder)`: the planning folder, the project instructions, the host, the
    session's title, where its worktrees go and, when `unit` names one, the study's folder."""
    folder = cr_folder(repo, unit) if unit else None
    title = f"session title: {session_title(repo, '💬', 'Researcher')}"
    found = project_instructions(repo)
    slug = folder.name if folder else "<slug>"
    lines = [
        f"planning folder: {repo.changes.as_posix()}",
        f"project instructions: {found.as_posix() if found else 'none'}",
        f"host: {host}",
        title,
        f"worktrees: {(repo.worktrees / f'study-{slug}').as_posix()}[-<n>]",
        *([f"CR folder: {folder.as_posix()}"] if folder else []),
    ]
    return lines, [title], folder
