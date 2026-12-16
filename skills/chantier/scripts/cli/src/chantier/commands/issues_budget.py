"""`chantier issues budget <n> [--raise]`: what the issue's Griller sessions spent against the
issue's limit, the 80 % warning once per limit, the stop at 100 % or on a spend not read, and the
user's yes, recorded once."""

from __future__ import annotations

import argparse
from typing import Any

from chantier import plugin_files
from chantier.commands.issues_common import number_of, refuse
from chantier.commands.issues_spend import Spent, limit, spent
from chantier.core.repo import Repo
from chantier.forge import autostart, issue_claims, issues_file

WARN_AT = 0.8
TO_CHIEF = "send the Chief of Staff [issue-griller→chief-of-staff] #{n}"
STOP = (
    "next: post the blocked comment once (help issues), ask the user in this thread, "
    + TO_CHIEF
    + " {word}, and answer nothing until the user's yes, here or in the Chief of Staff's chat"
)
WARN = "next: " + TO_CHIEF + " budget-80 (help issues); say nothing of it on the issue"
RAISED = "next: " + TO_CHIEF + " raised, then answer the comments waiting"
GO_ON = (
    "next: send the issue Griller [chief-of-staff→issue-griller] #{n} go on (host message-session)"
)
NOT_BLOCKED = (
    "issues budget --raise: #{n} is not blocked (a yes is already recorded, or the spend is under "
    "its limit): nothing recorded"
)


def budget(repo: Repo, args: argparse.Namespace) -> list[str]:
    number = number_of("budget", args.target[0])
    held = issue_claims.entry(repo, number)
    if held is None:
        raise refuse("budget", f"#{number} has no entry: no Griller was assigned to it")
    each = plugin_files.read_issues(repo).budget
    found = spent(repo, held)
    if args.raise_:
        return _raise(repo, number, held, found, each)
    return _show(repo, number, held, found, limit(each, held))


def _griller(held: issue_claims.Entry) -> str:
    """The Griller session a yes for a spend not read holds for: the claiming one, else, after a
    release or `assign --over`, the last that claimed."""
    sessions = held.get("sessions") or []
    return str(held.get("session") or (sessions[-1]["key"] if sessions else ""))


def _covered(held: issue_claims.Entry) -> bool:
    """Whether the user already said yes to this Griller session's spend not being read."""
    return bool(_griller(held)) and held.get("unread_yes") == _griller(held)


def _blocked(held: issue_claims.Entry, found: Spent, top: float) -> str:
    """Why the Griller stops, empty when it goes on."""
    if found.usd >= top:
        return "budget-limit"
    return "spend-unread" if found.unread and not _covered(held) else ""


def _lines(number: str, found: Spent, top: float) -> list[str]:
    said = f"spent ${found.usd:.2f} of ${top:g} (the issue Griller's sessions only)"
    if not found.unread:
        return [f"issues: #{number} {said}"]
    lines = [f"issues: #{number} spend not read: {found.unread}"]
    if found.usd >= top:
        lines.append(f"issues: #{number} {said.replace('spent ', 'spent at least ')}")
    return lines


def _show(repo: Repo, number: str, held: issue_claims.Entry, found: Spent, top: float) -> list[str]:
    lines = _lines(number, found, top)
    word = _blocked(held, found, top)
    if word:
        return [*lines, STOP.format(n=number, word=word)]
    if found.usd >= WARN_AT * top and held.get("warned") != top:
        _record(repo, number, lambda entry: entry.update(warned=top))
        lines.append(WARN.format(n=number))
    return lines


def _record(repo: Repo, number: str, change: Any) -> None:
    def write(record: dict[str, Any] | None) -> dict[str, Any] | None:
        entry = issue_claims.entry_of(record, number)
        change(entry)
        return issue_claims.with_entry(record, number, entry)

    issues_file.update(repo, write)


def _raise(
    repo: Repo, number: str, held: issue_claims.Entry, found: Spent, each: float
) -> list[str]:
    done = [False]

    def change(entry: issue_claims.Entry) -> None:
        # judged on the entry as it stands under the lock: a yes in each chat counts once
        if not _blocked(entry, found, limit(each, entry)) or entry["raised"] != held.get(
            "raised", 0
        ):
            return
        entry["raised"] += 1
        if found.unread:
            entry["unread_yes"] = _griller(entry)
        done[0] = True

    if _blocked(held, found, limit(each, held)):
        _record(repo, number, change)
    if not done[0]:
        return [NOT_BLOCKED.format(n=number)]
    raised = {**held, "raised": held.get("raised", 0) + 1}
    lines = [f"issues: #{number} limit raised to ${limit(each, raised):g}"]
    session = held.get("session")
    if session:
        then = RAISED if session == autostart.session_key() else GO_ON
        lines.append(then.format(n=number))
    return lines
