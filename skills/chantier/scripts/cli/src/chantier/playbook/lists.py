"""A role's ordered lists of models (`model` and `escalation`): the shipped ones, and the ones that
apply, `{role: {list: [{id, name, start, mode}][, layer]}}`. `layer` names the user layer that set
the list (absent for the shipped one). `mode` is how a start on that entry runs: `named`, or
`generic` on a host that cannot start a named agent with a model, for a model other than the one the
plugin agent's file names. Low level: it reads trees and takes the judged roles as given."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from chantier.playbook.choice import same_as
from chantier.playbook.models import (
    NAMED_AGENT_MODEL_AT_START,
    OPEN_MODEL_HOSTS,
    Model,
    resolve,
)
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
    """One model of a list, with its alias when the user wrote it by its family."""
    held = {"id": model.id, "name": model.name, "start": model.start}
    return held | ({"alias": model.alias} if model.alias else {})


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


def _told_apart(host: str, ident: str) -> object:
    """What makes two entries two models: where the choice reads two spellings of a version as
    one, so does this."""
    return same_as(ident) if host in OPEN_MODEL_HOSTS else ident


def same_model(
    host: str, held: list[dict[str, Any]], found: dict[str, Any]
) -> dict[str, Any] | None:
    """The entry of `held` that is the same model as `found`, if any."""
    wanted = _told_apart(host, found["id"])
    return next((m for m in held if _told_apart(host, m["id"]) == wanted), None)


def newest_meets_pinned(one: dict[str, Any], other: dict[str, Any]) -> bool:
    """Whether, of two entries that are one model, one is written `newest-<family>` and the other
    is not."""
    return ("alias" in one) != ("alias" in other)


def held_models(host: str, node: Node) -> list[Model]:
    """The models a user's `model` or `escalation` node holds, in order, as a start reads them: of
    a `newest-` entry and a pinned one that are one model, the later is not read."""
    out: list[Model] = []
    for item in items(node):
        found = resolve(host, str(item.value))[0]
        if not found:
            continue
        held = same_model(host, [entry(m) for m in out], entry(found))
        if not held or not newest_meets_pinned(held, entry(found)):
            out.append(found)
    return out
