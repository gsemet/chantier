"""The warning for a `newest-<family>` entry and a pinned one that are one model, in one list of a
user's configuration file: a release made them equal, so the list stays valid and a start does not
read the later one."""

from __future__ import annotations

from collections.abc import Iterator

from chantier.core.repo import Repo
from chantier.playbook import config, lists
from chantier.playbook.layers import display, places
from chantier.playbook.models import HOST_NAMES, resolve
from chantier.playbook.role_models import TWICE
from chantier.playbook.yaml_subset import Node

KEYS = ("model", "escalation")


def _child(node: Node | None, key: str) -> Node | None:
    if node is None or node.kind != "map" or key not in node.value:
        return None
    held: Node = node.value[key][1]
    return held


def _lists(tree: Node) -> Iterator[tuple[str, str, str, Node]]:
    """Each list a file holds: its host, role, key and node."""
    for host, role, held in _roles(tree):
        for key in KEYS:
            if (node := _child(held, key)) is not None and node.kind == "list":
                yield host, role, key, node


def _roles(tree: Node) -> Iterator[tuple[str, str, Node]]:
    """Each role a file sets: its host, name and node."""
    for host in HOST_NAMES:
        roles = _child(_child(_child(tree, "hosts"), host), "roles")
        if roles is not None and roles.kind == "map":
            yield from ((host, role, held) for role, (_, held) in roles.value.items())


def _ignored(host: str, node: Node) -> Iterator[tuple[int, str]]:
    """The lines and identifiers of the entries a start does not read."""
    seen: list[dict[str, str]] = []
    for item in node.value:
        found = resolve(host, str(item.value))[0] if item.kind == "scalar" else None
        if found is None:
            continue
        entry = lists.entry(found)
        held = lists.same_model(host, seen, entry)
        if held and lists.newest_meets_pinned(held, entry):
            yield item.line, found.id
        else:
            seen.append(entry)


def newest_warnings(repo: Repo) -> list[str]:
    """One line for each entry ignored, in any user file present; the files are read again for it,
    and one that cannot be read says its problem elsewhere."""
    out: list[str] = []
    for _, folder in places(repo):
        for name in config.FILES:
            path = folder / name
            tree = config.read_tree(path, "")[0] if path.is_file() else None
            if tree is None:
                continue
            shown = display(repo, path)
            for host, role, key, node in _lists(tree):
                out += [
                    f"config warning: {shown}:{line}: "
                    + TWICE.format(role=role, key=key, ident=ident)
                    + ": the later entry is ignored"
                    for line, ident in _ignored(host, node)
                ]
    return out
