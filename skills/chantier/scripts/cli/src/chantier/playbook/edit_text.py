"""The text of a user's configuration file (the planning surface's project file or root file, or
the code repository's root file for `models set`), changed in place: a role's `agent`, `model` or
`escalation` (a model list as a block sequence), or one of the limits (`specifying.parallel`,
`batch.slots`, `context.autocompact`, `context.maximum`) set or removed, or the list of
`environments`, the comments and the other keys kept, the file's byte-order mark kept, the line
endings LF. The checks and the write are `edit.py`'s."""

from __future__ import annotations

import io
from collections.abc import Mapping
from typing import Any

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.playbook import edit_environments as env

BOM = b"\xef\xbb\xbf"
WIDE = 4096


def _is_map(node: object) -> bool:
    return isinstance(node, Mapping)


def _path(change: dict[str, Any]) -> list[str]:
    """The keys from the root to the one a change sets: a role's `hosts.<host>.roles.<role>.<key>`,
    or a limit's dotted `key` (`batch.slots`, `context.maximum`)."""
    if "host" in change:
        return ["hosts", change["host"], "roles", change["role"], change["key"]]
    return str(change["key"]).split(".")


def _walk(data: Any, names: list[str]) -> list[Any] | None:
    """The maps from the root down to the one that holds the last key, or None where one is
    missing."""
    chain = [data]
    for key in names[:-1]:
        found = chain[-1].get(key) if _is_map(chain[-1]) else None
        if not _is_map(found):
            return None
        chain.append(found)
    return chain


def _remove(data: Any, change: dict[str, Any]) -> None:
    """The key out of the file, and every map it leaves empty; a role's own reset stays."""
    names = _path(change)
    chain = _walk(data, names)
    if chain is None or names[-1] not in chain[-1]:
        return
    del chain[-1][names[-1]]
    for depth in range(len(chain) - 1, 0, -1):
        if chain[depth]:
            break
        del chain[depth - 1][names[depth - 1]]


def _value(value: Any) -> Any:
    """A list of several as a block sequence (one entry per line), a list of one as its value."""
    from ruamel.yaml.comments import CommentedSeq

    if not isinstance(value, list):
        return value
    if len(value) == 1:
        return value[0]
    seq = CommentedSeq(value)
    seq.fa.set_block_style()
    return seq


def _set(data: Any, change: dict[str, Any]) -> None:
    from ruamel.yaml.comments import CommentedMap

    names = _path(change)
    node = data
    for key in names[:-1]:
        if not _is_map(node.get(key)):  # absent, or a reset the new value replaces
            node[key] = CommentedMap()
        node = node[key]
    node[names[-1]] = _value(change["value"])  # it replaces what the key held, whole


def holds(old: bytes | None, change: dict[str, Any]) -> bool:
    """Whether the file's text holds the key a change names (a reset included)."""
    from ruamel.yaml.error import YAMLError

    text = (old or b"").decode("utf-8-sig")
    try:
        data = _yaml().load(text) if text.strip() else None
    except YAMLError:
        return True  # `new_text` says what is wrong with it
    names = _path(change)
    chain = _walk(data, names) if _is_map(data) else None
    return chain is not None and names[-1] in chain[-1]


def _yaml() -> Any:
    from ruamel.yaml import YAML

    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = WIDE
    yaml.indent(mapping=2, sequence=4, offset=2)
    return yaml


def check_utf8(old: bytes | None, shown: str) -> None:
    """A file that is not UTF-8 is refused in words, before anything reads its text."""
    try:
        decoded(old)
    except UnicodeDecodeError as e:
        problem = f"{shown}:1: cannot read the file as UTF-8: {e}"
        raise ChantierError(problem, EXIT_PRECONDITION) from e


def decoded(old: bytes | None) -> str:
    """The file's text, LF, its byte-order mark left out."""
    return (old or b"").decode("utf-8-sig").replace("\r\n", "\n")


def new_text(old: bytes | None, shown: str, changes: list[dict[str, Any]]) -> str:
    """The file's text with the changes, comments and other keys kept (LF). The list of
    `environments` is set aside while the other keys are written (`edit_environments.py`), so it
    is left as it was when no change is about it."""
    text = decoded(old)
    machines = next((c for c in changes if "host" not in c and c["key"] == env.KEY), None)
    others = [c for c in changes if c is not machines]
    rest, held = env.taken_out(text)
    out = _changed(rest, shown, others) if others else rest
    entries = env.listed(text, shown)[0] if machines else None
    return env.put_back(out, held, entries or [], machines)


def _changed(text: str, shown: str, changes: list[dict[str, Any]]) -> str:
    """The text with the changes of the other keys."""
    from ruamel.yaml.comments import CommentedMap
    from ruamel.yaml.error import YAMLError

    yaml = _yaml()
    try:
        data = yaml.load(text) if text.strip() else None
    except YAMLError as e:
        raise ChantierError(f"{shown}: {e}", EXIT_PRECONDITION) from e
    kept = text if text.strip() and data is None else ""  # a file of comments only
    if data is None:
        data = CommentedMap()
    if not _is_map(data):
        raise ChantierError(f"{shown}:1: the file is a mapping: `hosts:` then one entry per host")
    for change in changes:
        (_set if change["value"] is not None else _remove)(data, change)
    if not data:
        return kept
    out = io.StringIO()
    yaml.dump(data, out)
    return (kept.rstrip("\n") + "\n\n" if kept else "") + out.getvalue()


def file_bytes(text: str, old: bytes | None) -> bytes:
    """The text in UTF-8 with LF line endings only, and with the file's byte-order mark if it had
    one."""
    return (BOM if old is not None and old.startswith(BOM) else b"") + text.encode("utf-8")
