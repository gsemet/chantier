"""A host's fallback list (`hosts.<host>.fallback`) as the board's Configuration page shows and
edits it: each layer's list, the models in effect with their layer and the code repository's
override (`view`), and the shape of a change of it (`check`). The reading and the resolving are
`fallback.py`'s, the checks of the new text `edit.py`'s."""

from __future__ import annotations

from typing import Any

from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.playbook import fallback, layers
from chantier.playbook.fallback_check import KEY
from chantier.playbook.yaml_subset import Node

SHAPE = "'value' of fallback is a list of one or more models, or null to inherit"


def _by_layer(
    defaults: Node | None, user: list[layers.Layer], host: str, labels: tuple[str, ...]
) -> dict[str, list[str] | str | None]:
    """What each layer holds at `hosts.<host>.fallback`: its texts in order, `"reset"`, or None."""
    held = {layer.label: layer.tree for layer in user}
    return {
        label: fallback.held(defaults if label == "defaults" else held.get(label), host)
        for label in labels
    }


def view(
    host: str, user: list[layers.Layer], defaults: Node | None, labels: tuple[str, ...]
) -> dict[str, Any]:
    """A host's fallback list for the page: each layer's, the effective models (`{id, name}`, as
    `fallback.fallback_from` resolves them), its layer and the code repository's file when it
    sets or resets the key."""
    found = fallback.fallback_from(user, defaults, host)
    repository = next((layer for layer in user if layer.label == "repository"), None)
    overrides = repository is not None and fallback.held(repository.tree, host) is not None
    return {
        "layers": _by_layer(defaults, user, host, labels),
        "effective": [{"id": m["id"], "name": m["name"]} for m in found["models"]],
        "layer": found["layer"],
        "overridden_by": repository.display if repository is not None and overrides else None,
    }


def is_fallback(change: dict[str, Any]) -> bool:
    """A change of a host's fallback list: `{host, key: "fallback", value}`, with no role."""
    return "host" in change and "role" not in change and change.get("key") == KEY


def check(one: dict[str, Any]) -> None:
    """A host's list: one or more non-empty texts, none twice, or None to inherit (a 400
    otherwise)."""
    value = one.get("value")
    if value is None:
        return
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(v, str) or not v.strip() for v in value)
        or len(set(value)) != len(value)
    ):
        raise ChantierError(SHAPE, EXIT_USAGE)
