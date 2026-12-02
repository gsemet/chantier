"""The `hosts.<host>.fallback` key of a `chantier.yaml` layer: the user's own ordered list of
models a role's start falls back to when a limit of the account refuses its model. One list per
project and host, for every role; chantier ships none and never picks a model itself."""

from __future__ import annotations

from collections.abc import Callable

from chantier.playbook.models import HOST_NAMES, INHERIT_MODEL, resolve
from chantier.playbook.yaml_subset import Node

Bad = Callable[[int, str], None]
KEY = "fallback"


def check_fallback(host: str, node: Node, kline: int, bad: Bad) -> list[str]:
    """A host's `fallback` list: one or more models of that host, none twice, `inherit` refused
    (a fallback that is the parent's own model is no fallback). The resolved ids, in order."""
    where = f"hosts.{host}.{KEY}"
    if node.kind != "list" or not node.value:
        bad(kline, f"{where}: is a list of one or more models: `[a, b]` or `- a` lines")
        return []
    seen: list[str] = []
    for item in node.value:
        line = item.line or kline
        if item.kind != "scalar" or not item.value.strip():
            bad(line, f"{where}: each entry is one model's name")
            continue
        found, why = resolve(host, item.value)
        if why or found is None:
            bad(line, f"{where}: {why}")
        elif found.id == INHERIT_MODEL.id:
            bad(
                line,
                f'{where}: "{item.value}" is the parent\'s own model on {HOST_NAMES[host]}: '
                "a fallback names another model",
            )
        elif found.id in seen:
            bad(line, f'{where}: "{item.value}" is listed twice ({found.id})')
        else:
            seen.append(found.id)
    return seen
