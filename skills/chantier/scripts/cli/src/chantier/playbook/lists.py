"""A role's ordered lists of models (`model` and `escalation`): the shipped ones, and the ones that
apply, `{role: {list: [{id, name, start, mode}][, layer]}}`. `layer` names the user layer that set
the list (absent for the shipped one). `mode` is how a start on that entry runs: `named`, or
`generic` on a host that cannot start a named agent with a model, for a model other than the one the
plugin agent's file names. Low level: it reads trees and takes the judged roles as given."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from chantier.playbook.models import NAMED_AGENT_MODEL_AT_START, Model, resolve
from chantier.playbook.yaml_subset import Node

Lists = dict[str, dict[str, Any]]


@dataclass
class Starts:
    """What a start of an agent reads of the configuration, now: the model and escalation lists
    that apply, the effort map, the user's own agents in effect (a batch's, as it opened) and the
    keys a user layer took back."""

    models: Lists = field(default_factory=dict)
    escalation: Lists = field(default_factory=dict)
    effort: dict[str, dict[str, str]] = field(default_factory=dict)
    agents: dict[str, str] = field(default_factory=dict)
    resets: dict[str, dict[str, str]] = field(default_factory=dict)


def items(node: Node) -> list[Node]:
    """The entries of a `model` or `escalation` node: one value is a list of one."""
    return list(node.value) if node.kind == "list" else [node]


def default_list(defaults: Node | None, host: str, role: str, key: str) -> list[Model]:
    """The models the defaults layer gives a role's `model` or `escalation`, resolved, in order."""
    if defaults is None:
        return []
    node = defaults
    for step in ("hosts", host, "roles", role, key):
        if node.kind != "map" or step not in node.value:
            return []
        node = node.value[step][1]
    found = (resolve(host, str(item.value))[0] for item in items(node) if item.kind == "scalar")
    return [model for model in found if model]


def carrying(defaults: Node | None, host: str, key: str) -> list[str]:
    """The roles whose shipped defaults carry `key` on this host."""
    if defaults is None:
        return []
    node = defaults
    for step in ("hosts", host, "roles"):
        if node.kind != "map" or step not in node.value:
            return []
        node = node.value[step][1]
    return [
        role
        for role, (_, child) in node.value.items()
        if child.kind == "map" and key in child.value
    ]


def entry(model: Model) -> dict[str, Any]:
    return {"id": model.id, "name": model.name, "start": model.start}


def with_modes(
    entries: list[dict[str, Any]], host: str, file_model: str | None, named: bool
) -> list[dict[str, Any]]:
    """The entries with their `mode`. `file_model`: the model the plugin agent's file names;
    `named`: the start is never generic (the user's own agent, or a session)."""
    generic = not NAMED_AGENT_MODEL_AT_START[host] and not named
    return [
        {**e, "mode": "generic" if generic and e["id"] != file_model else "named"} for e in entries
    ]


def model_map(
    defaults: Node | None,
    judged: Any,
    host: str,
    agents: dict[str, str],
    sessions: frozenset[str],
) -> Lists:
    """The list of models of each role of this host: the user's whole, else the shipped one. A
    role with the user's own agent (`agents`) and no model of the user's has none: that agent's
    file names its model. A session role (`sessions`) is never started generic."""
    out: Lists = {}
    for role in carrying(defaults, host, "model"):
        rec = (judged.roles.get(role) if judged else None) or {}
        shipped = default_list(defaults, host, role, "model")
        first = shipped[0].id if shipped else None
        extra = {}
        if rec.get("model"):
            held = rec["model"]
            extra["layer"] = judged.nodes[role].value["model"][1].layer
        elif role in agents:
            continue
        else:
            held = [entry(m) for m in shipped]
        named = role in agents or role in sessions
        out[role] = {"list": with_modes(held, host, first, named), **extra}
    return out
