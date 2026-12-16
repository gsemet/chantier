"""The checks of the `issues` block of a `chantier.yaml`: `owner`, the forge login whose
`/chantier` comments trigger, `every`, how often the forge reader reads the labelled issues while it
listens, and `budget`, the USD an issue's Griller may spend before the user's yes, checked as
`long_gate` is."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import Any

from chantier.playbook import events_check
from chantier.playbook.yaml_subset import Node, is_reset

Bad = Callable[[int, str], None]
KEYS = ("owner", "every", "budget")
LEAST_S = 300  # below it the reads would only spend the forge's rate limit
_LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}")


def _positive(text: str) -> bool:
    try:
        value = float(text)
    except ValueError:
        return False
    return math.isfinite(value) and value > 0


def value_of(key: str, node: Node) -> str | None:
    """The text of `owner`, `every` or `budget` when it reads, else None."""
    if node.kind != "scalar":
        return None
    text = str(node.value)
    if key == "owner":
        return text if _LOGIN.fullmatch(text) else None
    if key == "budget":
        return text if _positive(text) else None
    return text if (events_check.seconds(text) or 0) >= LEAST_S else None


_SHAPE = {
    "owner": "a forge login (1 to 39 letters, digits or -)",
    "every": "<whole number><s|m|h>, 5m or more",
    "budget": "a number of USD above 0",
}


def issues_key(node: Node, kline: int, bad: Bad) -> dict[str, Any]:
    """The `issues` key: whose comments trigger, how often they are read, and the budget."""
    if node.kind != "map" or not node.value:
        bad(kline, '"issues" holds its keys: `owner:`, `every:` and `budget:`')
        return {}
    rec: dict[str, Any] = {}
    for name, (line, value) in node.value.items():
        if name not in KEYS:
            bad(line, f'issues: unknown key "{name}": one of {", ".join(KEYS)}')
        elif is_reset(value):
            continue
        elif (got := value_of(name, value)) is None:
            found = value.value if value.kind == "scalar" else ""
            bad(line, f'issues: "{name}" is {_SHAPE[name]}, found "{found}"')
        else:
            rec[name] = got
    return rec


def missing(tree: Node) -> list[str]:
    """What the shipped defaults must set under `issues` and do not."""
    found = tree.value.get("issues")
    held = found[1].value if found and found[1].kind == "map" else {}
    return [
        f'the shipped defaults lack "issues.{key}": every release sets it'
        for key in KEYS
        if key not in held
    ]
