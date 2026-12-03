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


def subagent_meta(f: Path) -> dict[str, Any]:
    """A subagent's `.meta.json` beside its transcript; empty when there is none. One that cannot
    be read stops the command, as it always did: it is no pricing error."""
    path = f.with_suffix("").with_suffix(".meta.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
