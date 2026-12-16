"""One key of the merged user layers, read alone: for the commands that need no plugin."""

from __future__ import annotations

from typing import Any

from chantier.core.repo import Repo
from chantier.playbook import config
from chantier.playbook.layers import _sink, merge, read_user


def read_key(repo: Repo, key: str) -> tuple[dict[str, Any], list[str]]:
    """One key of the merged user layers (`board`, `long_gate`), for the commands that need no
    plugin: the other keys, the roles among them, are `playbook`'s to judge."""
    layers, problems = read_user(repo, {}, only=key)
    if problems or not layers:
        return {}, problems
    found = config.typed(merge(layers).tree, _sink(problems, "the merged configuration"), only=key)
    return found, problems


def load_board(repo: Repo) -> tuple[dict[str, Any], list[str]]:
    """The `board` key alone, for `chantier board`: `({}, [])` when there is none."""
    found, problems = read_key(repo, "board")
    return found.get("board", {}), problems
