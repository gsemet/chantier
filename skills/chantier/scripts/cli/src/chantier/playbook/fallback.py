"""The user's own fallback list of a host, `hosts.<host>.fallback`, resolved from the layers of
the configuration as the limits are (`limits.py`).

Each layer is read alone, strongest first (repository, surface project, surface), then the
shipped defaults: a list in a stronger layer replaces a weaker layer's whole, and a plain
`default` (`~`, `null`) at the key or above it takes back the weaker layers' list. Chantier ships
none: with no user list there is none. Read live at each call, never frozen with a batch."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.core.repo import Repo
from chantier.playbook import layers
from chantier.playbook.fallback_check import KEY
from chantier.playbook.models import resolve
from chantier.playbook.yaml_subset import Node, is_reset

RESET = "reset"


def held(tree: Node | None, host: str) -> list[str] | str | None:
    """What a layer holds at `hosts.<host>.fallback`: its model names, `"reset"` for a plain
    `default` at the key or above it, None when it holds nothing."""
    node = tree
    for part in ("hosts", host, KEY):
        if node is None or node.kind != "map" or part not in node.value:
            return None
        node = node.value[part][1]
        if is_reset(node):
            return RESET
    if node is None or node.kind != "list":
        return None
    return [str(item.value) for item in node.value]


def _models(host: str, names: list[str]) -> list[dict[str, str]]:
    out = []
    for name in names:
        found, _ = resolve(host, name)
        if found is not None:
            out.append({"id": found.id, "name": found.name, "start": found.start})
    return out


def fallback_from(user: list[layers.Layer], defaults: Node | None, host: str) -> dict[str, Any]:
    """`{models, layer, src}` for one host from layers already read (`user` weakest first):
    `models` is `[]` when no layer sets a list (or a reset took it back and the defaults hold
    none), each model `{id, name, start}`."""
    for layer in reversed(user):
        got = held(layer.tree, host)
        if got == RESET:
            break
        if isinstance(got, list):
            return {"models": _models(host, got), "layer": layer.label, "src": layer.display}
    shipped = held(defaults, host)
    if isinstance(shipped, list):
        return {
            "models": _models(host, shipped),
            "layer": "defaults",
            "src": layers.DEFAULTS_DISPLAY,
        }
    return {"models": [], "layer": None, "src": None}


def load_fallback(
    repo: Repo, host: str, roles_by_host: dict[str, list[str]], defaults: Path | None
) -> tuple[dict[str, Any] | None, list[str]]:
    """The host's list (see `fallback_from`), or the problems found in any layer, the shipped
    defaults included: a configuration that does not check gives no list."""
    defaults_tree, problems = layers.read_defaults(defaults, roles_by_host)
    user, found = layers.read_user(repo, roles_by_host)
    problems += found
    if problems:
        return None, problems
    return fallback_from(user, defaults_tree, host), []
