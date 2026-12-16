"""The published models of the lines about an issue and their texts (see `schemas.py`): an
outside poller's `issue@1`, and the forge reader's `issue-comment@1`, a `/chantier` comment of the
owner on an issue labelled `chantier`, read while the project listens (`issue_comments.py`). Its
`folders` are the CR folders whose `issue:` line names the issue, maybe none, and its duplicate
key is the comment's link."""

from __future__ import annotations

from typing import Any

from chantier.forge.schemas_base import Payload


class Issue1(Payload):
    tracker: str
    ref: str
    event: str
    at: str
    text: str
    wakes: bool
    folders: list[str]


class IssueComment1(Payload):
    repository: str
    issue: str
    number: int
    comment: str
    author: str
    at: str
    text: str
    folders: list[str]


def issue_comment_text(e: dict[str, Any]) -> str:
    """The line an `issue-comment@1` event is told by."""
    folders = ", ".join(e.get("folders") or []) or "no CR yet"
    theirs = any(str(a).startswith("session:") for a in e.get("audience") or [])
    then = "for the issue's Griller" if theirs else "for the Chief of Staff: help issues"
    return (
        f"/chantier comment by {e.get('author')} on {e.get('issue')} ({folders}): "
        f'"{e.get("text")}"; {then}'
    )


def issue_text(e: dict[str, Any]) -> str:
    """The line an `issue@1` event is told by: what an outside poller saw on an issue."""
    folders = ", ".join(e.get("folders") or [])
    return (
        f"tracker saw {e.get('event')} on {e.get('ref')} ({folders}): "
        f'"{e.get("text")}"; for the Chief of Staff: tell the user in one line, record nothing'
    )
