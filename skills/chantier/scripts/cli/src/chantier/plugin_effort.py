"""The effort of each role as a command reads it, from the shipped defaults and the user's files."""

from __future__ import annotations

from chantier.core.repo import Repo
from chantier.playbook import effort, layers
from chantier.plugin_files import _by_host, defaults_file


def read_effort(repo: Repo, host: str) -> tuple[dict[str, dict[str, str]], list[str]]:
    """The effective effort map of this host (`effort.effort_map`), read now, or the problems
    found."""
    roles_by_host = _by_host()
    defaults_tree, problems = layers.read_defaults(defaults_file(), roles_by_host)
    found, more = layers.read_user(repo, roles_by_host)
    problems += more
    if not problems and found:
        problems = layers.judge(found, host, roles_by_host, defaults_tree).problems
    if problems:
        return {}, problems
    return effort.effort_map(defaults_tree, found, host), []
