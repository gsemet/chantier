"""What a listened issue should show of its CR, and whether it already does: the CR's state and
its `P` label from the folder's stage, its PR from the batch's record (the running one, else the
closed ones) or its `delivery.md`. `issues sync` writes it on the issue and records it;
`status` and plain `next` print one line per issue that shows something else."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, NamedTuple

from chantier.connectors.base import Place
from chantier.core import ended
from chantier.core.batch_records import read_record, records_dir
from chantier.core.errors import ChantierError
from chantier.core.files import rel_in
from chantier.core.repo import Repo
from chantier.forge import (
    autostart,
    issue_claims,
    issue_comments,
    issue_refs,
    issues_file,
    listening,
)
from chantier.lifecycle.stages import PRIORITIES, cr_folders, stage_layout
from chantier.summaries.origin import issue_url

STATES = {  # each state's words, as the state comment says them
    "inbox": "inbox",
    "backlog": "backlog",
    "waiting": "waiting for the next batch",
    "batch": "in a batch",
    "delivered": "delivered",
    "dropped": "dropped",
}
_BY_STAGE = {
    "1-inbox": "inbox",
    "2-backlog": "backlog",
    "3-ready": "waiting",
    "4-batch": "batch",
    "5-archives": "delivered",
    "6-trash": "dropped",
}
_NO_LABEL = ("inbox", "dropped")
# what a batch record's status (open) or result (closed) says that the folder's stage may not:
# a merged or done CR stays in `4-batch/3-done` until `close`
_BY_END = {"merged": "delivered", ended.DONE: "delivered", ended.ABANDONED: "dropped"}
_PR_LINE = re.compile(r"^- PR:\s*(https?://\S+)\s*$", re.MULTILINE)


class Synced(NamedTuple):
    state: str  # a key of STATES
    label: str | None
    pr: str | None


def describe(synced: dict[str, Any] | None) -> str:
    """What an issue shows, in a few words; `nothing` before its first sync."""
    if not synced:
        return "nothing"
    words = [STATES.get(str(synced.get("state")), str(synced.get("state")))]
    words += [str(synced["label"])] if synced.get("label") else []
    words += [f"PR {synced['pr']}"] if synced.get("pr") else []
    return ", ".join(words)


def number_in(repo: Repo, folder: Path, place: Place) -> str | None:
    """The number of the listened repository's issue the CR folder's `issue:` line names."""
    url = issue_url(repo.store, folder)
    if url is None:
        return None
    found = issue_refs.issue_key(url)
    prefix = issue_refs.issue_key(issue_comments.link_of(place, "")) + "/"
    number = found.removeprefix(prefix)
    return number if found.startswith(prefix) and number.isdigit() else None


def _every_folder(repo: Repo) -> list[Path]:
    """Every CR folder, the archives and the trash included."""
    paths = stage_layout(repo)
    found = cr_folders(repo.store, paths, include_archives=True)
    trash = rel_in(repo.store.root, paths["trash"])
    if repo.store.is_dir(trash):
        found += [paths["trash"] / name for name in repo.store.listdir(trash)]
    return found


def _moved(repo: Repo, number: str) -> str | None:
    """Where the CR of an issue is now, found by its `issue:` line."""
    place = issue_comments.github_place(issue_comments.origin_url(repo))
    if place is None:
        return None
    for folder in _every_folder(repo):
        if number_in(repo, folder, place) == number:
            return repo.rel(folder)
    return None


def current(repo: Repo, number: str, held: issue_claims.Entry) -> issue_claims.Entry:
    """The entry with its CR where it is now, recorded when it moved."""
    cr = held.get("cr")
    if not cr or repo.store.is_dir(rel_in(repo.store.root, repo.changes / cr)):
        return held
    now_at = _moved(repo, number)
    if now_at is None:
        return held

    def change(record: dict[str, Any] | None) -> dict[str, Any] | None:
        entry = issue_claims.entry_of(record, number)
        entry["cr"] = now_at
        return issue_claims.with_entry(record, number, entry)

    issues_file.update(repo, change)
    return {**held, "cr": now_at}


def _closed_entries(repo: Repo, cr: str) -> list[dict[str, Any]]:
    """What the closed batch records keep of the CR archived at `cr`."""
    folder = records_dir(repo)
    rel = rel_in(repo.store.root, folder)
    if not repo.store.is_dir(rel):
        return []
    records = (
        read_record(repo.store, folder / name)
        for name in sorted(repo.store.listdir(rel))
        if name.endswith(".json")
    )
    return [c for r in records if r for c in r.get("crs") or [] if c.get("archive") == cr]


def _recorded(repo: Repo, cr: str) -> tuple[str | None, str | None]:
    """The state of a CR a batch record says ended (None: its folder's stage says it), and the PR
    the record holds for it."""
    open_batch = autostart.open_record(repo)
    for entry in open_batch.crs if open_batch else []:
        if entry.path and entry.path.replace("\\", "/") == cr:
            status = ended.ABANDONED if entry.abandoned else entry.status
            return _BY_END.get(status), entry.shown_pr()
    for kept in reversed(_closed_entries(repo, cr)):
        return _BY_END.get(str(kept.get("result"))), kept.get("pr")
    return None, None


def _delivered_pr(repo: Repo, cr: str) -> str | None:
    rel = rel_in(repo.store.root, repo.changes / cr / "delivery.md")
    if not repo.store.is_file(rel):
        return None
    found = _PR_LINE.search(repo.store.read_text(rel, errors="replace"))
    return found[1] if found else None


def wanted(repo: Repo, held: issue_claims.Entry) -> Synced:
    """What the issue of this entry should show now."""
    cr = str(held.get("cr"))
    stage, _, rest = cr.partition("/")
    before = held.get("synced") or {}
    over, pr = _recorded(repo, cr)
    state = over or _BY_STAGE.get(stage, "inbox")
    priority = rest.split("/", 1)[0]
    if state in _NO_LABEL:
        label = None
    elif state == "backlog" and priority in PRIORITIES:
        label = priority
    else:  # the last label set
        label = before.get("label")
    return Synced(state, label, pr or _delivered_pr(repo, cr) or before.get("pr"))


def _reminder(repo: Repo, number: str, held: issue_claims.Entry) -> str | None:
    held = current(repo, number, held)
    if not held.get("cr") or not repo.store.is_dir(
        rel_in(repo.store.root, repo.changes / held["cr"])
    ):
        return None
    want = wanted(repo, held)._asdict()
    if held.get("synced") == want:
        return None
    return (
        f"issue: #{number} ({held['cr']}) shows {describe(held.get('synced'))}, now "
        f"{describe(want)}: chantier issues sync {held['cr']}"
    )


def reminders(repo: Repo) -> list[str]:
    """One line per issue whose label or state comment is behind its CR, while listening. It
    never fails the command that prints it, and an issue it cannot read hides no other."""
    try:
        if not listening.listening(repo):
            return []
        found = issue_claims.entries(issues_file.read(repo)[0])
    except (ChantierError, OSError, ValueError) as e:
        return [f"issue: reminders not read: {e}"]
    lines: list[str | None] = []
    for number, held in sorted(found.items()):
        try:
            lines.append(_reminder(repo, number, held))
        except (ChantierError, OSError, ValueError) as e:
            lines.append(f"issue: #{number} reminder not read: {e}")
    return [x for x in lines if x]
