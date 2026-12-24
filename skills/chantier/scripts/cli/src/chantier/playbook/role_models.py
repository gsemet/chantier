"""A role's `model` and `escalation` as a `chantier.yaml` writes them: one model or an ordered
list of them, checked for the host."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from chantier.playbook.lists import entry, newest_meets_pinned, same_model
from chantier.playbook.models import resolve
from chantier.playbook.yaml_subset import Node

Bad = Callable[[int, str], None]

# the words that take a value back: never a model's name, as a list's entry or quoted
NO_MODEL = ("default", "null", "~")
TWICE = 'role "{role}": "{key}" names the model "{ident}" twice'
RESET_TEXT = (
    '"default" resets the value: write it plain, default; no agent or model is named "default"'
)


def quoted_default(value: Node) -> bool:
    return value.kind == "scalar" and not value.plain and value.value == "default"


def _one_model(
    host: str, key: tuple[str, str], at: tuple[int, Node], bad: Bad
) -> dict[str, Any] | None:
    """One model of a role's list (`key`: the role and the key; `at`: its line and node)."""
    role, name = key
    line, value = at
    if value.kind == "scalar" and value.value.lower() in NO_MODEL:
        bad(
            line,
            f'role "{role}": "{name}": no model is named "{value.value}"; to take the value '
            f"back, write it plain as the whole value: {name}: default",
        )
        return None
    if value.kind != "scalar" or not value.value.strip():
        bad(line, f'role "{role}": "{name}" is one model or a list of models')
        return None
    found, why = resolve(host, value.value)
    if why:
        where = "" if name == "model" else f'"{name}": '
        bad(line, f'role "{role}": {where}{why}')
    elif found is not None:
        return entry(found)
    return None


def role_models(
    host: str, named: tuple[str, str], at: tuple[int, Node], bad: Bad
) -> list[dict[str, Any]] | None:
    """A role's `model` or `escalation` (`named`: the role and the key; `at`: its line and node):
    one model, or an ordered list of them, each one of the host's, none twice, `inherit` alone.
    None when one is wrong."""
    role, key = named
    kline, value = at
    if quoted_default(value):
        bad(kline, RESET_TEXT)
        return None
    items = [(kline, value)]
    if value.kind == "list":
        if not value.value:
            bad(kline, f'role "{role}": "{key}" is an empty list: name at least one model')
            return None
        items = [(node.line, node) for node in value.value]
    out: list[dict[str, Any]] = []
    ignored = 0
    for line, node in items:
        found = _one_model(host, (role, key), (line, node), bad)
        if found is None:
            continue
        if held := same_model(host, out, found):
            # a `newest-` entry a release has brought to a pinned one is no problem: the later
            # of the two is ignored, and warned (`twice_warnings`)
            if newest_meets_pinned(held, found):
                ignored += 1
            else:
                bad(line, TWICE.format(role=role, key=key, ident=found["id"]))
            continue
        out.append(found)
    if len(items) > 1 and any(m["id"] == "inherit" for m in out):
        bad(kline, f'role "{role}": "{key}": "inherit" stands alone, with no other model')
        return None
    return out if len(out) + ignored == len(items) else None
