"""The `surface` key of a `chantier.yaml`: the limit on the Drivers running at once across a whole
planning surface (`slots`, a whole number, 1 or more; not set, no cap) and how long a freed slot
waits for the project it is reserved for (`reservation`, a duration of one minute or more, in the
form of `hosts.<host>.timing`). The shipped defaults set `reservation` and never `slots`.

Only the surface root's own file may hold the key: a project's file (the surface's project folder
or the code repository's) is refused by `misplaced`, and a project that plans in its own
repository has no surface."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from chantier.playbook.timing_check import parse_duration
from chantier.playbook.yaml_subset import Node, is_reset

Bad = Callable[[int, str], None]
SURFACE_KEYS = ("slots", "reservation")
IN_PROJECT = (
    "surface: this project plans in its own repository; a planning surface's root "
    "chantier.yaml holds the surface's limit"
)


def surface_key(node: Node, kline: int, bad: Bad) -> dict[str, int]:
    """The `surface` key: `slots` as a whole number and `reservation` in seconds."""
    if node.kind != "map" or not node.value:
        bad(kline, '"surface" holds its keys: `slots:` and `reservation:`')
        return {}
    rec: dict[str, int] = {}
    for name, (line, value) in node.value.items():
        found = value.value if value.kind == "scalar" else ""
        if name not in SURFACE_KEYS:
            bad(line, f'surface: unknown key "{name}": one of {", ".join(SURFACE_KEYS)}')
        elif is_reset(value):
            continue
        elif name == "slots":
            if value.kind != "scalar" or not re.fullmatch(r"[0-9]+", found) or int(found) < 1:
                bad(line, f'surface: "slots" is a whole number, 1 or more, found "{found}"')
            else:
                rec[name] = int(found)
        else:
            seconds = parse_duration(found) if value.kind == "scalar" else None
            if seconds is None:
                bad(
                    line,
                    'surface: "reservation" is a duration of 1 minute or more: <n>s, <n>m or '
                    f'<n>h, found "{found}"',
                )
            else:
                rec[name] = seconds
    return rec


def missing(tree: Node) -> list[str]:
    """What the shipped defaults must set: `surface.reservation` (never `surface.slots`)."""
    found = tree.value.get("surface")
    if found is None or found[1].kind != "map" or "reservation" not in found[1].value:
        return ['the shipped defaults lack "surface.reservation": every release sets it']
    return []


def misplaced(tree: Node | None, shown: str, root_file: Path | None) -> list[str]:
    """The refusal of a `surface` key in a layer that is not the surface root's: `root_file` is
    the surface root's file as the user types it, None for a project that plans in its own
    repository."""
    found = tree.value.get("surface") if tree is not None else None
    if found is None:
        return []
    text = (
        IN_PROJECT
        if root_file is None
        else f"surface: set in the planning surface's root chantier.yaml ({root_file.as_posix()}), "
        "not in a project's"
    )
    return [f"{shown}:{found[0]}: {text}"]
