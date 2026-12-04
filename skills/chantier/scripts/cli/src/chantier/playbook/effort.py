"""The effort key of a role (`hosts.<host>.roles.<role>.effort`): its values, the check of one
value, the hosts that cannot apply one and the effective map (the shipped defaults, then the user
layers). Low level: it reads trees and takes the judged roles as given."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from chantier.playbook.models import EFFORT_AT_START, HOST_FILES, HOST_NAMES
from chantier.playbook.yaml_subset import Node, is_reset

EFFORTS = ("low", "medium", "high", "xhigh", "max")


def role_effort(role: str, kline: int, value: Node, bad: Callable[[int, str], None]) -> str | None:
    """A role's `effort`: one of the five values, else refused in one line."""
    if value.kind == "scalar" and value.value in EFFORTS:
        return str(value.value)
    found = value.value if value.kind == "scalar" else f"a {value.kind}"
    bad(kline, f'role "{role}": effort "{found}" is not one of {", ".join(EFFORTS)}')
    return None


def effort_problems(
    role: str,
    rec: dict[str, Any],
    nodes: dict[str, Node],
    host: str,
    refusals: dict[str, str] | None,
) -> list[str]:
    """On a host that cannot start an agent with an effort, the key is refused (at its line,
    apart in `refusals` when given) and dropped."""
    if "effort" not in rec or EFFORT_AT_START[host]:
        return []
    node = nodes[role].value["effort"][1]
    line = (
        f'{node.src}:{node.line}: role "{role}": {HOST_NAMES[host]} cannot start an agent with '
        f'an effort (references/hosts/{HOST_FILES[host]}.json, row "effort-at-start"): remove '
        f'"effort" for {role} under hosts.{host}.roles'
    )
    del rec["effort"]
    if refusals is None:
        return [line]
    refusals[f"{role}/effort"] = line
    return []


def _roles(tree: Node | None, host: str) -> dict[str, Node]:
    node = tree
    for key in ("hosts", host, "roles"):
        if node is None or node.kind != "map" or key not in node.value:
            return {}
        node = node.value[key][1]
    if node is None or node.kind != "map":
        return {}
    return {r: child for r, (_, child) in node.value.items()}


def _applied(
    state: dict[str, str] | None,
    shipped: dict[str, str] | None,
    layer: Any,
    path: tuple[str, ...],
) -> dict[str, str] | None:
    """The state after one user layer: its value, its reset of the key, or, for a reset of a
    mapping above the key, the shipped value again."""
    node = layer.tree
    for step in path:
        if node.kind != "map" or step not in node.value:
            return state
        node = node.value[step][1]
        if is_reset(node):
            return {"reset": layer.label} if step == path[-1] else shipped
    return {"value": str(node.value), "layer": layer.label}


def effort_map(defaults: Node | None, user: Sequence[Any], host: str) -> dict[str, dict[str, str]]:
    """The effort of each role on this host, from the shipped defaults then the user layers
    (weakest first, each with `tree` and `label`): `{role: {value[, layer]}}`, `layer` absent for
    the shipped value, or `{role: {reset: <layer>}}` when a layer took the effort back (no effort
    then). A role with no effort is absent; a host that cannot apply one has none."""
    if not EFFORT_AT_START[host]:
        return {}
    shipped = {
        role: {"value": str(node.value["effort"][1].value)}
        for role, node in _roles(defaults, host).items()
        if node.kind == "map" and "effort" in node.value
    }
    named = dict.fromkeys([*shipped, *(r for one in user for r in _roles(one.tree, host))])
    out: dict[str, dict[str, str]] = {}
    for role in named:
        state = shipped.get(role)
        for layer in user:
            state = _applied(
                state, shipped.get(role), layer, ("hosts", host, "roles", role, "effort")
            )
        if state:
            out[role] = state
    return out
