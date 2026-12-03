"""A Claude transcript that cannot be read: the full text for the session, and what failed with
no path or line for a record that is published."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from chantier.core.errors import EXIT_EXTERNAL, ChantierError


class TranscriptError(ChantierError):
    """A Claude transcript that cannot be read as chantier reads it: the message names the file and
    the line; `what` says what failed with neither (`has an unreadable record`), for the reader that
    knows whose transcript it is to make the `public` text, `subagent` naming the agent type
    when the file is a subagent's."""

    def __init__(self, message: str, what: str):
        super().__init__(message, EXIT_EXTERNAL, f"a Claude transcript {what}")
        self.what = what
        self.subagent = ""  # `a <agent type>`, when it is a subagent's transcript of the session


def at(text: str, path: Path, number: int, what: str) -> TranscriptError:
    """The error of one line of a transcript: `<text> <path>:<number>`."""
    return TranscriptError(f"{text} {path}:{number}", what)


_META_OF = "unread_meta_of"  # on the error of a `.meta.json`: whose session it is in


def subagent_meta(f: Path) -> dict[str, Any]:
    """A subagent's `.meta.json` beside its transcript; empty when there is none. One that cannot
    be read stops the command, as it always did: it is no pricing error. Its error is marked, so
    that `close --unpriced` alone can tell it from any other (`meta_cause`)."""
    path = f.with_suffix("").with_suffix(".meta.json")
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError) as e:
        e.__dict__[_META_OF] = "a"
        raise


def name_meta_owner(e: Exception, owner: str) -> None:
    """Say whose session the unread `.meta.json` of `e` is in; any other error is left as is."""
    if _META_OF in e.__dict__:
        e.__dict__[_META_OF] = owner


def meta_cause(e: Exception) -> str | None:
    """For the error of a `.meta.json` that cannot be read, what a published record keeps: whose
    session, with no path, id or error text; None for any other error."""
    owner = e.__dict__.get(_META_OF)
    return None if owner is None else f"a subagent's metadata in {owner} session cannot be read"
