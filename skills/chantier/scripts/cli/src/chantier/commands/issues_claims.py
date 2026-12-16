"""`chantier issues assign|claim|release`: which session holds an issue's Griller, in
`issues.json`'s entries. Each is read, checked and written under the file's one lock, so a
refusal writes nothing."""

from __future__ import annotations

import argparse
from typing import Any

from chantier import plugin_files
from chantier.commands.issues_common import listened, number_of, refuse
from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import autostart, issue_claims, issues_file
from chantier.lifecycle import issue_sync
from chantier.lifecycle.stages import cr_folder_arg

Record = dict[str, Any] | None


def assign(repo: Repo, args: argparse.Namespace) -> list[str]:
    """The Chief of Staff, before it starts a Griller for issue `n` on the CR of a folder."""
    number = number_of("assign", args.target[0])
    place = listened(repo, "assign")
    folder = cr_folder_arg(repo, args.target[1])
    if issue_sync.number_in(repo, folder, place) != number:
        raise refuse(
            "assign",
            f"{repo.rel(folder)} has no issue: line naming #{number} of {place.repository}",
        )
    cr = repo.rel(folder)

    def change(record: Record) -> Record:
        held = issue_claims.entry_of(record, number)
        _free(number, held, args.over)
        held.update(cr=cr, assigned_at=clock.now(), session=None)
        return issue_claims.with_entry(record, number, held)

    issues_file.update(repo, change)
    return [
        f"issues: #{number} assigned to {cr}",
        f"next: chantier brief issue-griller {cr}, then start it as "
        "chantier host start-issue-griller says",
    ]


def _free(number: str, held: issue_claims.Entry, over: bool) -> None:
    """Refused while a Griller holds the issue (unless `over`) or is starting."""
    if issue_claims.live(held) and not over:
        raise refuse(
            "assign",
            f"#{number} has its Griller (session {held['session']}, last answer "
            f"{held.get('last_at')}); send it the comment's link by the host's message-session "
            "row, or, when that session is gone, assign --over",
        )
    if issue_claims.starting(held):
        raise refuse(
            "assign",
            f"a Griller is starting for #{number} since {held.get('assigned_at')}; it reads the "
            "whole thread at its start: nothing to do",
        )


def claim(repo: Repo, args: argparse.Namespace) -> list[str]:
    """The Griller, at its start and after each answer: its 24 h lease on the issue."""
    number = number_of("claim", args.target[0])
    key = autostart.session_key()
    if key == autostart.NONE:
        raise refuse("claim", "this session has no id, so it cannot hold an issue")
    host = plugin_files.detect_host()
    mine = {"host": host, "key": key, "id": plugin_files.own_transcript(host)}

    def change(record: Record) -> Record:
        held = issue_claims.entry_of(record, number)
        if not held.get("assigned_at"):
            raise refuse(
                "claim",
                f"#{number} has no assignment: the Chief of Staff's `issues assign` makes it",
            )
        if issue_claims.live(held) and held["session"] != key:
            raise refuse(
                "claim",
                f"#{number} is held by session {held['session']} (last answer "
                f"{held.get('last_at')}); only the Chief of Staff takes it over, with assign "
                "--over",
            )
        if all(s.get("key") != key for s in held["sessions"]):
            held["sessions"] = [*held["sessions"], mine]
        held.update(session=key, last_at=clock.now())
        return issue_claims.with_entry(record, number, held)

    issues_file.update(repo, change)
    return [f"issues: #{number} claimed by session {key}"]


def release(repo: Repo, args: argparse.Namespace) -> list[str]:
    """The Griller, at its 24 h end; what it spent and what the issue shows are kept."""
    number = number_of("release", args.target[0])
    key = autostart.session_key()

    def change(record: Record) -> Record:
        held = issue_claims.entry_of(record, number)
        if not held.get("session"):
            raise refuse("release", f"#{number} has no claim")
        if held["session"] != key:
            raise refuse("release", f"#{number} is held by session {held['session']}, not this one")
        held["session"] = None
        return issue_claims.with_entry(record, number, held)

    issues_file.update(repo, change)
    return [f"issues: #{number} released"]
