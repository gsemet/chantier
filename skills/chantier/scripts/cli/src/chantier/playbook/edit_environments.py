"""The `environments` list of the surface root's `chantier.yaml`, changed by splicing its text.
The YAML library never sees the list nor the comment lines around it (`taken_out`, `put_back`), so
a change of another key leaves them byte for byte, whatever their indentation. In a changed list an
entry is a chunk (the comment lines that lead it and its own lines): an untouched one is copied, a
changed one written again under its leading comments, a removed one dropped with them. The comments
above the first entry head the list and stay there."""

from __future__ import annotations

import io
import itertools
import re
from typing import Any, NamedTuple

from chantier.playbook import config
from chantier.playbook.environments_check import Described, environments_key
from chantier.playbook.yaml_subset import Node, is_reset

KEY = "environments"
FIELDS = ("name", "main", "tags", "slots", "about")  # the order an entry is written in
EMPTY = "environments: an entry holds `name:` and `slots:`"
HEADER = re.compile(r"""(["']?)environments\1\s*:""")
BARE = re.compile(r"""(["']?)environments\1\s*:\s*(#.*)?$""")
PLACE = "environments: 0"  # what stands for the list while the other keys are written
DASH = re.compile(r"( *)-(?:\s|$)")


def cleaned(entry: dict[str, Any]) -> dict[str, Any]:
    """An entry as the file holds it: what is empty left out, a number of slots typed as digits
    as a number, `main` as `yes`. Any other value stays, for the file's checks to refuse."""
    out: dict[str, Any] = {}
    for key, value in entry.items():
        found = value.strip() if isinstance(value, str) else value
        if key == "tags" and isinstance(found, list):
            found = [word.strip() for word in found if word.strip()]
        if found in (None, "", []) or (key == "main" and found is False):
            continue
        if key == "slots" and isinstance(found, str) and re.fullmatch(r"[0-9]+", found):
            found = int(found)
        out[key] = "yes" if key == "main" and found is True else found
    return out


def listed(text: str, shown: str) -> tuple[list[Described] | None, list[str]]:
    """The machines a file's text describes, in its order; None with the problem lines when the
    file cannot be read or its list is wrong."""
    tree, stop = config.parse_text(text, shown)
    if tree is None:
        return None, stop
    held = tree.value.get(KEY)
    if held is None or is_reset(held[1]):
        return [], []
    bad: list[str] = []
    found = environments_key(held[1], held[0], lambda n, m: bad.append(f"{shown}:{n}: {m}"))
    return (None, bad) if bad else (found, [])


def rows(text: str, shown: str, problems: list[str]) -> list[dict[str, Any]]:
    """Each problem line of the list with the index of the entry it is about."""
    tree = config.parse_text(text, shown)[0]
    held = tree.value.get(KEY) if tree is not None else None
    node: Node | None = held[1] if held is not None else None
    if node is None or node.kind != "list":
        return []
    out: list[dict[str, Any]] = []
    for line in problems:
        found = re.match(rf"{re.escape(shown)}:(\d+): environments:", line)
        before = [i for i, item in enumerate(node.value) if found and item.line <= int(found[1])]
        if before:
            out.append({"row": before[-1], "text": line})
    return out


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _between(line: str, dash: int) -> bool:
    """A blank line, or a comment no deeper than the list's dashes: it leads what follows."""
    body = line.strip()
    return not body or (body.startswith("#") and _indent(line) <= dash)


def _dash(own: list[str]) -> int:
    """The column of the list's dashes, from the key's lines (0 with none)."""
    return next((len(m[1]) for m in map(DASH.match, own[1:]) if m), 0)


class Held(NamedTuple):
    """The list as a file holds it, with what surrounds it."""

    lead: list[str]  # the blank and comment lines above the key
    own: list[str]  # the key's line and its entries
    trail: list[str]  # the blank and comment lines down to the next key


def taken_out(text: str) -> tuple[str, Held | None]:
    """`text` with the list and its surroundings taken out, `PLACE` standing where they were, and
    them; `text` as it is, and None, where it holds no list."""
    tree = config.parse_text(text, "")[0]
    found = tree.value.get(KEY) if tree is not None else None
    lines = text.removesuffix("\n").split("\n")
    start = found[0] - 1 if found else len(lines)
    if tree is None or start >= len(lines) or not HEADER.match(lines[start]):
        return text, None
    after = min((n - 1 for n, _ in tree.value.values() if n - 1 > start), default=len(lines))
    dash, end, first = _dash(lines[start:after]), after, start
    while end > start + 1 and _between(lines[end - 1], dash):
        end -= 1
    while first and lines[first - 1].strip()[:1] in ("", "#"):
        first -= 1
    held = Held(lines[first:start], lines[start:end], lines[end:after])
    rest = [*lines[:first], PLACE, *lines[after:]]
    return "\n".join(rest) + ("\n" if text.endswith("\n") else ""), held


def _chunks(body: list[str], dash: int) -> tuple[list[str], list[tuple[list[str], list[str]]]]:
    """The lines that head the block, and each entry as (the lines that lead it, its own lines)."""
    marks = [i for i, line in enumerate(body) if (m := DASH.match(line)) and len(m[1]) == dash]
    starts = marks[:1]
    for before, mark in itertools.pairwise(marks):
        at = mark
        while at > before + 1 and _between(body[at - 1], dash):
            at -= 1
        starts.append(at)
    ends = [*starts[1:], len(body)][: len(starts)]
    chunks = [(body[a:m], body[m:b]) for a, m, b in zip(starts, marks, ends, strict=True)]
    return body[: marks[0]] if marks else body, chunks


def _render(entry: dict[str, Any], dash: int) -> list[str]:
    from ruamel.yaml import YAML
    from ruamel.yaml.comments import CommentedMap, CommentedSeq
    from ruamel.yaml.scalarstring import DoubleQuotedScalarString

    def scalar(value: Any) -> Any:
        # a plain `default` reads as a reset, and a block scalar is refused
        if isinstance(value, str) and (value == "default" or "\n" in value):
            return DoubleQuotedScalarString(value)
        return value

    one = CommentedMap()
    for key in (*FIELDS, *(k for k in entry if k not in FIELDS)):
        if key not in entry:
            continue
        value = entry[key]
        if isinstance(value, list):
            one[key] = CommentedSeq(value)
            one[key].fa.set_flow_style()
        else:
            one[key] = scalar(value)
    yaml = YAML()
    yaml.width = 4096
    yaml.indent(mapping=2, sequence=4, offset=2)
    out = io.StringIO()
    yaml.dump([one], out)
    return [" " * dash + line[2:] for line in out.getvalue().rstrip("\n").split("\n")]


def _what(entry: dict[str, Any]) -> tuple[Any, ...]:
    return (
        entry.get("name"),
        entry.get("slots"),
        tuple(entry.get("tags", ())),
        entry.get("about", ""),
        entry.get("main") == "yes",
    )


def _matches(old: list[Described], new: list[dict[str, Any]]) -> dict[int, tuple[int, bool]]:
    """For each new entry the old one it takes over, and whether it is untouched: the same entry,
    else the same name, else (as many entries as before) the same place."""
    found: dict[int, tuple[int, bool]] = {}
    free = set(range(len(old)))

    def take(same: Any, untouched: bool) -> None:
        for i, entry in enumerate(new):
            j = next((j for j in sorted(free) if i not in found and same(i, j, entry)), None)
            if j is not None:
                found[i] = (j, untouched)
                free.remove(j)

    take(
        lambda _i, j, e: _what(e) == (*old[j][:2], old[j].tags, old[j].about, old[j].main),
        True,
    )
    take(lambda _i, j, e: str(e.get("name", "")).casefold() == old[j].name.casefold(), False)
    if len(new) == len(old):
        take(lambda i, j, _e: i == j, False)
    return found


def _block(mine: list[str], old: list[Described], value: list[dict[str, Any]]) -> list[str]:
    """The key's lines holding `value`, from the lines it had (`mine`, empty with none)."""
    dash = _dash(mine) if mine else 2
    top, chunks = _chunks(mine[1:], dash)
    header = mine[0] if mine and BARE.match(mine[0]) else f"{KEY}:"
    if len(chunks) != len(old):
        chunks, old = [], []
    new = [cleaned(entry) for entry in value]
    found = _matches(old, new)
    out = [header, *(top if mine and header == mine[0] else [])]
    for i, entry in enumerate(new):
        j, untouched = found.get(i, (None, False))
        lead, own = chunks[j] if j is not None else ([], [])
        out += [*lead, *(own if untouched else _render(entry, dash if chunks else 2))]
    return out


def put_back(
    text: str,
    held: Held | None,
    old: list[Described],
    change: dict[str, Any] | None,
) -> str:
    """`text`, as `taken_out` left it (or as a write of the other keys then made it), with the
    list: the lines it had when `change` is None, else the list `change` asks, the key removed for
    none. Its surroundings come back either way."""
    mine = held.own if held else []
    if change is not None:
        mine = _block(mine, old, change["value"]) if change["value"] else []
    if held is None:
        if not mine:
            return text
        head = text if not text or text.endswith("\n") else text + "\n"
        return head + "\n".join(mine) + "\n"
    lines = text.removesuffix("\n").split("\n")
    at = lines.index(PLACE)
    lines[at : at + 1] = [*held.lead, *mine, *held.trail]
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")
