"""The checks of the limits a `chantier.yaml` may hold, `specifying.parallel`, `batch.slots`,
`context.autocompact` and `context.maximum`: each key holds one whole number, checked as
`long_gate` is."""

from __future__ import annotations

import re
from collections.abc import Callable

from chantier.playbook.yaml_subset import Node, is_reset

Bad = Callable[[int, str], None]
# the dotted paths the board edits
LIMIT_KEYS = ("specifying.parallel", "batch.slots", "context.autocompact", "context.maximum")


def _limit(node: Node, kline: int, bad: Bad, key: str, subs: dict[str, int]) -> dict[str, int]:
    """A top-level key whose sub-keys each hold one whole number, checked as `long_gate` is.
    `subs`: each sub-key and the least value it takes."""
    if node.kind != "map" or not node.value:
        held = ", ".join(f"`{s}:`" for s in subs)
        bad(kline, f'"{key}" holds its key{"s" if len(subs) > 1 else ""}: {held}')
        return {}
    rec: dict[str, int] = {}
    for name, (line, value) in node.value.items():
        least = subs.get(name)
        if least is None:
            bad(line, f'{key}: unknown key "{name}": one of {", ".join(subs)}')
        elif is_reset(value):
            continue
        elif (
            value.kind != "scalar"
            or not re.fullmatch(r"[0-9]+", value.value)
            or int(value.value) < least
        ):
            found = value.value if value.kind == "scalar" else ""
            bad(line, f'{key}: "{name}" is a whole number, {least} or more, found "{found}"')
        else:
            rec[name] = int(value.value)
    return rec


def specifying_key(node: Node, kline: int, bad: Bad) -> dict[str, int]:
    """The `specifying` key: how many CRs are specified at once on the project."""
    return _limit(node, kline, bad, "specifying", {"parallel": 1})


def batch_key(node: Node, kline: int, bad: Bad) -> dict[str, int]:
    """The `batch` key: how many slots a new batch gets."""
    return _limit(node, kline, bad, "batch", {"slots": 0})


def context_key(node: Node, kline: int, bad: Bad) -> dict[str, int]:
    """The `context` key: the window at which the host compacts a Driver (`autocompact`) and the
    safety net past which a Driver hands back (`maximum`), in tokens."""
    return _limit(node, kline, bad, "context", {"autocompact": 1, "maximum": 1})


def missing_limits(tree: Node) -> list[str]:
    """The limits the shipped defaults must set and do not (the other layers may leave them)."""
    out: list[str] = []
    for dotted in LIMIT_KEYS:
        key, sub = dotted.split(".")
        found = tree.value.get(key)
        if found is None or found[1].kind != "map" or sub not in found[1].value:
            out.append(f'the shipped defaults lack "{dotted}": every release sets it')
    return out
