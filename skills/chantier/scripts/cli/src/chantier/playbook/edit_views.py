"""The Configuration page's timing and limits as `edit.config_view` gives them, and the
context limits' warnings the page shows, and a host's empty `fallback` field."""

from __future__ import annotations

from typing import Any

from chantier.playbook import context, layers, limits, models, timing, timing_check
from chantier.playbook.environments_check import Described
from chantier.playbook.lines import minutes
from chantier.playbook.surface_check import SURFACE_KEYS
from chantier.playbook.yaml_subset import Node

TIMING_COLUMN_WORDS = {
    "subagent": "Subagent",
    "session": "Session",
    "claude": "Claude models",
    "gpt": "GPT models",
}


def timing_cell(setting: str, entry: dict[str, Any] | None) -> dict[str, Any]:
    """A timing cell of the page: the value that applies, the layer (and file) behind it and
    whether it is the shipped default, or `not_used`."""
    if entry is None:
        return {"not_used": True}
    value = entry["value"]
    return {
        "value": value,
        "text": str(value) if setting == "ci_reruns" else minutes(value),
        "layer": entry["layer"],
        "src": entry["src"],
        "default": entry["layer"] == "defaults",
    }


def timing_view(user: list[layers.Layer], defaults: Node | None) -> dict[str, Any] | None:
    """The timing of each host for the page: its columns, then for each setting its cell per
    column and the general value. None when the defaults are not readable."""
    if defaults is None:
        return None
    found = timing.timing_from(user, defaults)
    out: dict[str, Any] = {}
    for host, one in found.items():
        columns = list(one["columns"])
        out[host] = {
            "name": models.HOST_NAMES[host],
            "columns": [{"id": c, "name": TIMING_COLUMN_WORDS[c]} for c in columns],
            "settings": {
                s: {
                    "general": timing_cell(s, one["general"][s]),
                    "columns": {c: timing_cell(s, one["columns"][c][s]) for c in columns},
                }
                for s in timing_check.TIMING_SETTINGS
            },
        }
    return out


def limits_view(user: list[layers.Layer], defaults: Node | None) -> dict[str, Any]:
    """The page's limits: for each limit its effective value (None when no layer sets it), the layer
    and file behind it, the value each layer holds and the code repository's file when it sets or
    resets the key (the page writes only the surface project's file)."""
    repository = next((layer for layer in user if layer.label == "repository"), None)
    out: dict[str, Any] = {}
    for key, found in limits.limits_from(user, defaults).items():
        held = limits.held(repository.tree, key) if repository else None
        out[key] = {
            "effective": found["value"],
            "layer": found["layer"],
            "src": found["src"],
            "default": found["layer"] == "defaults",
            "layers": found["layers"],
            "overridden_by": repository.display if repository and held is not None else None,
        }
    return out


def machines_view(machines: list[Described] | None) -> list[dict[str, Any]] | None:
    """The `environments` as the page reads them; None for a list that cannot be shown."""
    if machines is None:
        return None
    return [m._asdict() | {"tags": list(m.tags)} for m in machines]


def surface_view(
    user: list[layers.Layer],
    defaults: Node | None,
    file: str,
    sha256: str | None,
    machines: list[Described] | None,
) -> dict[str, Any]:
    """The surface group of the page: `slots` and `reservation` as the surface root's file holds
    them (`value`, None when it does not) and what applies (`effective`: `reservation` falls back
    on the shipped default, `slots` on no cap), the file they are saved in, its hash and the
    `environments` it describes (`machines`; None for a list that cannot be shown)."""
    own = next((layer for layer in user if layer.label == "surface"), None)
    out: dict[str, Any] = {"file": file, "sha256": sha256}
    out["environments"] = machines_view(machines)
    for key in SURFACE_KEYS:
        held = limits.scalar(own.tree, key) if own else None
        shipped = limits.scalar(defaults, key)
        whole = int if key == "slots" else str  # the file's text, a number for the cap
        found = held if held is not None else shipped
        out[key] = {
            "value": whole(held) if held is not None else None,
            "effective": whole(found) if found is not None else None,
            "layer": "surface" if held is not None else "defaults" if shipped else None,
            "default": held is None and shipped is not None,
        }
    return out


def context_warnings(hosts: dict[str, Any], limits_view: dict[str, Any]) -> list[str]:
    """The context limits' warnings (`context.context_warnings`) for Claude Code, from the
    effective limits and the effective agent of each Claude Code role the view shows."""
    values = {k: {"value": v["effective"]} for k, v in limits_view.items()}
    roles = {
        r["role"]: {"agent": r["agent"]["effective"], "start": r["start"]}
        for r in hosts.get("claude", {}).get("roles", [])
    }
    return context.context_warnings(values, "claude", {"roles": roles})


def no_fallback(labels: tuple[str, ...]) -> dict[str, Any]:
    """A host's `fallback` of the published API: the key is gone, the field stays, always empty
    (`labels`: the layers' names)."""
    return {"layers": dict.fromkeys(labels), "effective": [], "layer": None, "overridden_by": None}
