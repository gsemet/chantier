"""The host rows: how each host does a capability, read from the plugin's
`references/hosts/<host>.json`. A row's means are a few lines; a row may also hold ways, one per
tool an agent may have, in the order a session tries them. The history behind a mark is in
`docs/proofs/`."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.plugin_files import skill_dir

UNTESTED = "This path was never tried for real here."
FILES = {"claude": "claude-code.json", "copilot": "copilot.json", "t3code": "t3code.json"}
MARKS = ("proved", "untested")


@dataclass(frozen=True)
class HostWay:
    """One way of a row: the tool a session must have in its own tool list (or a plain
    description, for the way any agent has), what to do with it, and whether it was tried."""

    tool: str
    means: tuple[str, ...]
    mark: str


@dataclass(frozen=True)
class HostRow:
    capability: str
    name: str
    roles: tuple[str, ...]
    means: tuple[str, ...]
    mark: str
    ways: tuple[HostWay, ...] = ()


def _ways(raw: object, where: str) -> tuple[HostWay, ...]:
    """The ways of the row `where` names, in file order; a bad one is a precondition failure
    naming its index."""
    if not isinstance(raw, list):
        raise ChantierError(f"host rows: {where}: `ways` is not a list", EXIT_PRECONDITION)
    ways: list[HostWay] = []
    for i, w in enumerate(raw):
        at = f"{where}, way {i + 1}"
        try:
            way = HostWay(str(w["tool"]), tuple(w["means"]), str(w["mark"]))
        except (KeyError, TypeError) as e:
            raise ChantierError(f"host rows: {at} is not readable: {e!r}", EXIT_PRECONDITION) from e
        if way.mark not in MARKS:
            raise ChantierError(
                f"host rows: {at} has mark `{way.mark}`: one of {', '.join(MARKS)}",
                EXIT_PRECONDITION,
            )
        ways.append(way)
    return tuple(ways)


def load_rows(host: str) -> list[HostRow]:
    """The rows of one host, in file order; a missing or unreadable file, or a bad row or way, is
    a precondition failure naming the file and the row (and the way)."""
    path = skill_dir() / "references" / "hosts" / FILES[host]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        raw = data["rows"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ChantierError(f"host rows: cannot read {path}: {e}", EXIT_PRECONDITION) from e
    rows: list[HostRow] = []
    for i, r in enumerate(raw):
        try:
            row = HostRow(
                str(r["capability"]),
                str(r["name"]),
                tuple(r["roles"]),
                tuple(r["means"]),
                str(r["mark"]),
            )
        except (KeyError, TypeError) as e:
            raise ChantierError(
                f"host rows: {path.name}: row {i + 1} is not readable: {e!r}", EXIT_PRECONDITION
            ) from e
        if row.mark not in MARKS:
            raise ChantierError(
                f"host rows: {path.name}: row `{row.capability}` has mark `{row.mark}`: "
                f"one of {', '.join(MARKS)}",
                EXIT_PRECONDITION,
            )
        where = f"{path.name}: row {i + 1} (`{row.capability}`)"
        rows.append(replace(row, ways=_ways(r.get("ways", []), where)))
    return rows


def _means_lines(means: tuple[str, ...], mark: str, indent: str) -> list[str]:
    lines = [f"{indent}{m}" for m in means]
    if mark != "proved":
        lines.append(f"{indent}{UNTESTED}")
    return lines


def row_lines(row: HostRow) -> list[str]:
    """`<capability>: <name> (<mark>)`, the means indented, and on a row not proved the one
    sentence that says so; then each way, `way: <tool> (<mark>)`, its means indented below it and
    the same sentence when it is not proved."""
    lines = [f"{row.capability}: {row.name} ({row.mark})"]
    lines += _means_lines(row.means, row.mark, "  ")
    for way in row.ways:
        lines.append(f"  way: {way.tool} ({way.mark})")
        lines += _means_lines(way.means, way.mark, "    ")
    return lines
