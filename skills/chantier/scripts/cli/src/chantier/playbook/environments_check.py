"""The `environments` key of a `chantier.yaml`: the machines that can run Drivers, as the user
describes them. A list of entries, each with a `name` (unique, without regard to case), its `slots`
(a whole number, 0 or more), and if the user likes `tags` (any words), `about` (one line) and
`main: yes` (the machine that runs the Board, on one entry at most). The shipped defaults set none
of it, and nothing here reads a tag or a sentence.

The surface root's own file holds the key: a project's file is refused by `misplaced`. A project
that plans in its own repository puts it in that repository's root file."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from chantier.playbook import surface_check
from chantier.playbook.yaml_subset import Node, is_reset

Bad = Callable[[int, str], None]
ENTRY_KEYS = ("name", "tags", "slots", "about", "main")


class Described(NamedTuple):
    """One machine of the list."""

    name: str
    slots: int
    tags: tuple[str, ...] = ()
    about: str = ""
    main: bool = False


def _line_of(value: Node) -> str | None:
    """The text of a scalar that is one non-empty line, else None."""
    text = value.value.strip() if value.kind == "scalar" else ""
    return text if text and "\n" not in text else None


def _value(key: str, value: Node) -> tuple[object, str]:
    """One key's value, or `(None, why)` when its form is wrong."""
    if key == "tags":
        words = [_line_of(n) for n in value.value] if value.kind == "list" else [None]
        return (None, '"tags" is a list of words: `[a, b]`') if None in words else (words, "")
    found = _line_of(value)
    if key == "slots":
        ok = found is not None and re.fullmatch(r"[0-9]+", found)
        return (int(str(found)), "") if ok else (None, '"slots" is a whole number, 0 or more')
    if key == "main":
        return (True, "") if found == "yes" else (None, '"main" is yes, or left out')
    return (found, "") if found else (None, f'"{key}" is one line')


def _entry(item: Node, bad: Bad) -> Described | None:
    """One machine's keys; None when it lacks a name or its slots."""
    rec: dict[str, object] = {}
    for key, (line, value) in item.value.items():
        if key not in ENTRY_KEYS:
            bad(line, f'environments: unknown key "{key}": one of {", ".join(ENTRY_KEYS)}')
            continue
        if is_reset(value):
            continue
        got, why = _value(key, value)
        if why:
            bad(line, f"environments: {why}")
        rec[key] = got
    if "name" not in rec:
        bad(item.line, 'environments: an entry has no "name"')
    elif "slots" not in rec:
        bad(item.line, f'environments: "{rec["name"]}" has no "slots"')
    if rec.get("name") is None or rec.get("slots") is None:
        return None
    return Described(
        str(rec["name"]),
        int(str(rec["slots"])),
        tuple(rec.get("tags") or ()),  # type: ignore[arg-type]
        str(rec.get("about") or ""),
        bool(rec.get("main")),
    )


def environments_key(node: Node, kline: int, bad: Bad) -> list[Described]:
    """The `environments` key, as the file lists it."""
    if node.kind != "list":
        bad(kline, '"environments" is a list: `- name: <name>` and `slots: <n>` per machine')
        return []
    found: list[Described] = []
    for item in node.value:
        if item.kind != "map" or not item.value:
            bad(item.line, "environments: an entry holds `name:` and `slots:`")
            continue
        entry = _entry(item, bad)
        if entry is None:
            continue
        line = item.value["name"][0]
        if any(x.name.casefold() == entry.name.casefold() for x in found):
            bad(line, f'environments: "{entry.name}" is described twice (case is not compared)')
        if entry.main and any(x.main for x in found):
            bad(item.value["main"][0], 'environments: "main: yes" is on one entry at most')
        found.append(entry)
    return found


def misplaced(tree: Node | None, shown: str, root_file: Path) -> list[str]:
    """The refusal of the key in a project's file on a surface."""
    found = tree.value.get("environments") if tree is not None else None
    if found is None:
        return []
    return [
        f"{shown}:{found[0]}: environments: set in the planning surface's root chantier.yaml "
        f"({root_file.as_posix()}), not in a project's"
    ]


def root_only(tree: Node | None, shown: str, root: Path | None, only: str | None) -> list[str]:
    """The refusals of the keys that are the surface root's own, in a layer that is not that
    file. `root` is the surface root's file, None for a project that plans in its own repository,
    whose file may hold `environments` and never `surface`."""
    found: list[str] = []
    if only in (None, "surface"):
        found += surface_check.misplaced(tree, shown, root)
    if root is not None and only in (None, "environments"):
        found += misplaced(tree, shown, root)
    return found
