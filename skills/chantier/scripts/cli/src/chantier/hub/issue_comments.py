"""The owner's `/chantier` comments on the project's GitHub issues labelled `chantier`: while the
project listens (`issues.json`), the forge hub reads the labelled issues changed since the last
read and journals one `issue-comment@1` line per comment that asks, oldest first. A comment asks
when the owner wrote it after the listening was turned on, never edited it, and its text starts
with `/chantier` (chantier's own comments start with its hidden marker, so they never ask)."""

from __future__ import annotations

import re
from typing import Any

from chantier.connectors import github
from chantier.connectors.base import Place
from chantier.core import clock
from chantier.core.errors import ChantierError
from chantier.core.git import git
from chantier.core.origin import normalize_origin
from chantier.core.repo import Repo
from chantier.hub import issue_refs, journal, listening

LABEL = "chantier"
TEXT_CHARS = 300
_ASKS = re.compile(r"(?s)^\s*/chantier(?![\w-])")


def origin_url(repo: Repo) -> str:
    """The `origin` URL of the project's repository, with no user or password in it (it is
    printed); empty with none."""
    try:
        url = git("remote", "get-url", "origin", cwd=repo.root, check=False)
    except ChantierError:  # no folder at the project's root
        return ""
    return re.sub(r"(?<=://)[^@/]*@", "", url)


def github_place(url: str) -> Place | None:
    """The GitHub repository an `origin` URL names, None for another forge."""
    host, _, path = (normalize_origin(url) or "").partition("/")
    if "github" not in host or path.count("/") != 1:
        return None
    return Place("github", host, path)


def audience(repo: Repo, issue_link: str) -> list[str]:
    """Whom the line of a comment on `issue_link` is for: the project's Chief of Staff."""
    return [journal.PROJECT]


def asks(comment: dict[str, Any], owner: str, on_at: str) -> bool:
    return (
        comment["author"].lower() == owner.lower()
        and _ASKS.match(comment["body"]) is not None
        and comment["updated_at"] == comment["created_at"]
        and comment["created_at"] > on_at
    )


def _issue_key(link: str) -> str:
    bare = link.split("#", maxsplit=1)[0].split("?", maxsplit=1)[0]
    return bare.rstrip("/").lower()


def _folders(repo: Repo) -> dict[str, list[str]]:
    """The CR folders whose `issue:` line names each issue."""
    found: dict[str, list[str]] = {}
    for interest in issue_refs.PROVIDER.collect(repo):
        found.setdefault(_issue_key(interest.ref), []).append(interest.by)
    return found


def _events(
    repo: Repo, place: Place, owner: str, record: listening.Listening
) -> list[dict[str, Any]]:
    named = _folders(repo)
    found: list[tuple[str, Any, dict[str, Any]]] = []
    for number in github.labelled_since(place, LABEL, record.read_at):
        issue = f"https://{place.host}/{place.repository}/issues/{number}"
        for c in github.comments_since(place, number, record.read_at):
            if not asks(c, owner, record.on_at):
                continue
            event = {
                "type": "issue-comment@1",
                "audience": audience(repo, issue),
                "repository": place.repository,
                "issue": issue,
                "number": number,
                "comment": c["html_url"],
                "author": c["author"],
                "at": c["created_at"],
                "text": " ".join(c["body"].split())[:TEXT_CHARS],
                "folders": named.get(_issue_key(issue), []),
            }
            found.append((c["created_at"], c["id"], event))
    return [event for _, _, event in sorted(found, key=lambda x: x[:2])]


def read(repo: Repo, owner: str, record: listening.Listening) -> str | None:
    """One read: the new comments journalled, then `read_at` moved to the read's start. The error
    to name when something was not read; a failed forge read raises and leaves `read_at`."""
    url = origin_url(repo)
    place = github_place(url)
    if place is None:
        return f"only GitHub issues are read; origin is {url or 'not set'}"
    started = clock.now()
    accepted, refused = journal.set_aside(_events(repo, place, owner, record))
    journal.append(repo, accepted, "hub")
    listening.advance(repo, record.on_at, started)
    return journal.skipped(refused)
