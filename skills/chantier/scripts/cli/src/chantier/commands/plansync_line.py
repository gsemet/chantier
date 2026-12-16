"""The surface's `planning sync:` line for the commands that print it (`status`, `seat`, `sync`,
`preflight`): external mode only, read-only."""

from __future__ import annotations

from typing import Any

from chantier.core.repo import Repo
from chantier.plansync import lines, record


def entry(repo: Repo) -> dict[str, Any]:
    """The live `plansync` entry as written, `{"state": "off"}` with none."""
    return record.read(repo.git_dir)


def line(repo: Repo) -> str:
    """The `planning sync:` line of C.10, the older board's variant when one serves with no
    planning sync."""
    return lines.state_line(entry(repo), lines.older_board(repo.git_dir))


def plansync_lines(repo: Repo) -> list[str]:
    """The `planning sync:` line, as a list: none in project mode."""
    return [line(repo)] if repo.external else []
