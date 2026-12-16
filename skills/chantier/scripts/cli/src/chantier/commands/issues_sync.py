"""`chantier issues sync <folder> [--posted [<url>]]`: the `gh` commands that give an issue its
CR's `P` label and its one state comment, and their record. chantier writes the comment's body in
the CR's folder and posts nothing itself."""

from __future__ import annotations

import argparse
import re
from typing import Any

from chantier.commands.issues_common import listened, refuse
from chantier.connectors.base import Place
from chantier.connectors.github import DEFAULT_HOST
from chantier.core.repo import Repo
from chantier.forge import issue_claims, issue_comments, issue_refs, issues_file
from chantier.lifecycle import issue_sync
from chantier.lifecycle.stages import cr_folder_arg

SIGNATURE = "— chantier (reply with a comment starting /chantier to continue)"
STATE_FILE = "work/issue-state.md"
_COMMENT = re.compile(r"#issuecomment-(\d+)$")


def sync(repo: Repo, args: argparse.Namespace) -> list[str]:
    place = listened(repo, "sync")
    folder = cr_folder_arg(repo, args.target[0])
    number = issue_sync.number_in(repo, folder, place)
    cr = repo.rel(folder)
    if number is None:
        raise refuse("sync", f"{cr} has no issue: line naming an issue of {place.repository}")
    held = {**(issue_claims.entry(repo, number) or issue_claims.new_entry()), "cr": cr}
    if args.posted is not None:
        _posted(repo, place, number, held, args.posted)
        return []
    want = issue_sync.wanted(repo, held)._asdict()
    body = repo.changes / cr / STATE_FILE
    repo.store.write_text(repo.rel(body), _body(want))
    _record(repo, number, cr=cr, pending=want)
    first = "" if held.get("state_comment") else " <comment url>"
    return [
        f"issues: #{number} ({cr}) shows {issue_sync.describe(held.get('synced'))}, "
        f"to show {issue_sync.describe(want)}",
        *_label_command(place, number, held.get("synced") or {}, want["label"]),
        _comment_command(place, number, held.get("state_comment"), body.as_posix()),
        f"next: run them, then chantier issues sync {cr} --posted{first}",
    ]


def _body(want: dict[str, Any]) -> str:
    said = [f"State: {issue_sync.STATES[want['state']]}"]
    said += [f"Priority: {want['label']}"] if want["label"] else []
    said += [f"Pull request: {want['pr']}"] if want["pr"] else []
    return f"<!-- chantier -->\n<!-- chantier state -->\n{'. '.join(said)}\n{SIGNATURE}\n"


def _named(place: Place) -> str:
    named = place.repository
    return named if place.host == DEFAULT_HOST else f"{place.host}/{named}"


def _label_command(
    place: Place, number: str, synced: dict[str, Any], label: str | None
) -> list[str]:
    before = synced.get("label")
    changes = [f"--add-label {label}"] if label and label != before else []
    changes += [f"--remove-label {before}"] if before and before != label else []
    if not changes:
        return []
    return [f"gh issue edit {number} --repo {_named(place)} {' '.join(changes)}"]


def _quoted(text: str) -> str:
    return f'"{text}"' if " " in text else text


def _comment_command(place: Place, number: str, comment: str | None, body: str) -> str:
    found = _COMMENT.search(comment or "")
    if not found:
        return f"gh issue comment {number} --repo {_named(place)} --body-file {_quoted(body)}"
    host = "" if place.host == DEFAULT_HOST else f"--hostname {place.host} "
    return (
        f"gh api {host}-X PATCH repos/{place.repository}/issues/comments/{found[1]} "
        f"-F {_quoted(f'body=@{body}')}"
    )


def _posted(repo: Repo, place: Place, number: str, held: issue_claims.Entry, url: str) -> None:
    """Record what the printed commands put on the issue."""
    issue = issue_refs.issue_key(issue_comments.link_of(place, number))
    if url and not (_COMMENT.search(url) and issue_refs.issue_key(url) == issue):
        raise refuse("sync", f"not a comment's link of #{number} on {place.repository}: {url}")
    if not url and not held.get("state_comment"):
        raise refuse(
            "sync",
            "give the state comment's link `gh issue comment` printed: --posted <comment url>",
        )
    shown = held.get("pending") or issue_sync.wanted(repo, held)._asdict()
    _record(repo, number, synced=shown, pending=None, **({"state_comment": url} if url else {}))


def _record(repo: Repo, number: str, **values: Any) -> None:
    def change(record: dict[str, Any] | None) -> dict[str, Any] | None:
        entry = {**issue_claims.entry_of(record, number), **values}
        return issue_claims.with_entry(record, number, entry)

    issues_file.update(repo, change)
