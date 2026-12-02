"""The check of the `ci` key of a `chantier.yaml`: how a CR's CI runs beside the long gate."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from chantier.playbook.yaml_subset import Node, is_reset

Bad = Callable[[int, str], None]

CI_KEYS = ("beside_gate",)


def ci_key(node: Node, kline: int, bad: Bad) -> dict[str, Any]:
    """The `ci` key: how a CR's CI runs. Its one key is optional."""
    rec: dict[str, Any] = {}
    if node.kind != "map" or not node.value:
        bad(kline, '"ci" holds its keys: `beside_gate:`')
        return rec
    for key, (line, value) in node.value.items():
        if key not in CI_KEYS:
            bad(line, f'ci: unknown key "{key}": one of {", ".join(CI_KEYS)}')
        elif is_reset(value):
            continue
        elif value.kind != "scalar" or value.value not in ("true", "false"):
            found = value.value if value.kind == "scalar" else value.kind
            bad(line, f'ci: "beside_gate" is true or false, found "{found}"')
        else:
            rec["beside_gate"] = value.value == "true"
    return rec
