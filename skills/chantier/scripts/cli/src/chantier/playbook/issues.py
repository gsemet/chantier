"""The `issues` block of a `chantier.yaml`, resolved key by key: the value of the strongest user
layer that holds one, else the shipped default. A value that does not read keeps the shipped one
(the layers' own check names it), and a plain `default` takes the weaker layers' value back."""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from chantier.core.repo import Repo
from chantier.playbook import config, events_check, issues_check, layers
from chantier.playbook.yaml_subset import Node, is_reset


class Issues(NamedTuple):
    owner: str | None  # None: the listening cannot be turned on
    every: str  # as written, `30m`
    every_s: int
    budget: float  # USD an issue's Griller sessions may spend before the user's yes


def _raw(path: Path) -> Node | None:
    """One file's tree, parsed and not checked; None when it does not parse."""
    return config.read_tree(path, path.as_posix())[0]


def _raw_user(repo: Repo) -> list[Node]:
    """The user layers' trees, weakest first: this reader judges each value itself."""
    found = [
        [folder / n for n in config.FILES if (folder / n).is_file()]
        for _, folder in layers.places(repo)
    ]
    return [t for x in found if len(x) == 1 and (t := _raw(x[0])) is not None]


def _node(tree: Node | None, key: str) -> Node | None:
    """A layer's node for `issues.<key>`: the block itself when a reset took it whole."""
    found = tree.value.get("issues") if tree is not None else None
    if found is None:
        return None
    if found[1].kind != "map":
        return found[1] if is_reset(found[1]) else None
    held = found[1].value.get(key)
    return held[1] if held else None


def _one(key: str, user: list[Node], defaults: Node | None) -> str | None:
    node = next((n for t in reversed(user) if (n := _node(t, key)) is not None), None)
    text = None if node is None or is_reset(node) else issues_check.value_of(key, node)
    shipped = _node(defaults, key)
    if text is None and shipped is not None and not is_reset(shipped):
        text = issues_check.value_of(key, shipped)
    return text


def load_issues(repo: Repo, defaults: Path | None) -> Issues:
    """The project's `issues` settings; with no plugin, from the user's files alone, `every` then
    the least one and `budget` 0, which blocks."""
    shipped = _raw(defaults) if defaults else None
    user = _raw_user(repo)
    every = _one("every", user, shipped) or f"{issues_check.LEAST_S // 60}m"
    budget = float(_one("budget", user, shipped) or 0)
    return Issues(_one("owner", user, shipped), every, events_check.seconds(every) or 0, budget)
