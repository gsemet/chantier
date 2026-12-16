"""The provider `batch`: the PRs of the batch in `4-batch/` the forge reader follows (the running
batch, or
a paused one with open PRs), as interests of kind `pr`.

It judges them as the board's PRs page judges them (`prs.rows_of`): a `merged` event for each row
the forge shows merged and the record does not, a `checks-red` for each CR ready to merge in the
record whose open PR has failing checks, and a `pr-conflicting` for each CR the record holds not
ended whose open or draft PR the forge shows in conflict with its base."""

from __future__ import annotations

from typing import Any

from chantier.board import prs
from chantier.board.crs import followed_pr
from chantier.connectors import connector_for
from chantier.connectors.base import Facts
from chantier.core.batch import apply_batch_settings
from chantier.core.ended import ENDED
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.files import rel_in
from chantier.core.records import BatchRecord, read_batch_json
from chantier.core.repo import Repo
from chantier.forge import journal
from chantier.forge.interest import Interest
from chantier.forge.schemas_forge import conflict_event
from chantier.stack_words import READY_TO_MERGE, ready_word

ALWAYS = frozenset({"state", "checks"})
UNREADABLE = "batch.json cannot be read: {error}"


def read_followed(repo: Repo) -> BatchRecord | None:
    """The batch in `4-batch/` the forge reader follows: the running batch, or a paused one with
    open PRs
    (`to_read`). A closed batch, a paused one with no PR left open or no file: None. A file that
    cannot be read raises `ChantierError` naming it (`UNREADABLE`): the forge reader says so in
    its entry,
    never "no batch"."""
    path = repo.batches / "batch.json"
    if not repo.store.is_file(rel_in(repo.store.root, path)):
        return None
    try:
        d = read_batch_json(repo.store, path)
    except (OSError, ValueError, ChantierError) as e:
        said = (str(e).splitlines() or [type(e).__name__])[0]
        raise ChantierError(UNREADABLE.format(error=said), EXIT_PRECONDITION) from e
    if d.status == "running" or (d.status == "paused" and to_read(d)):
        return d
    return None


def followed_batch(repo: Repo) -> BatchRecord | None:
    """`read_followed`, with None for a file that cannot be read. The watcher's "batch in flight"
    is this same batch; the forge reader reads `read_followed` and names an unreadable file."""
    try:
        return read_followed(repo)
    except ChantierError:
        return None


def state_of(repo: Repo, d: BatchRecord) -> list[dict[str, Any]]:
    """The batch's CRs with a PR, in the shape `prs.row_of` reads. The batch runs on the settings
    it was opened with (`apply_batch_settings`), as the board reads it."""
    apply_batch_settings(repo, d)
    return [
        {
            "cr": c.id,
            "title": c.title,
            "kind": c.kind if c.kind in {"fix", "release"} else None,
            "pr": followed_pr(c),
            "branch": c.branch,
            "to_review": ready_word(d, c, repo) == READY_TO_MERGE,
            "state": c.status,
        }
        for c in sorted(d.crs, key=lambda x: x.order)
        if followed_pr(c)
    ]


def to_read(d: BatchRecord) -> bool:
    """Whether a CR has a PR the record holds neither merged, done, cancelled nor abandoned (the
    PR of a CR that ends with no PR is never read: `followed_pr`)."""
    return any(followed_pr(c) and c.status not in ENDED for c in d.crs)


def events_of(
    d: BatchRecord, withpr: list[dict[str, Any]], forge: dict[int, dict[str, Any]]
) -> list[dict[str, Any]]:
    """The journal events the forge's read shows: a `merged` event for each row the forge shows
    merged and the record does not, a `checks-red` for each CR ready to merge in the record, open
    on the forge, whose checks are failing, and a `pr-conflicting` for each CR the record holds
    not ended, open or draft on the forge, that the forge shows in conflict with its base (a state
    the forge has not computed yet is not `conflicting`: no line, read again at the next cycle).
    Both need the forge's head."""
    branches = {c["branch"]: c["cr"] for c in withpr if c["branch"]}
    rows = prs.rows_of(withpr, forge, branches)
    events = journal.merged_events(d.id, rows)
    ready = {c["cr"] for c in withpr if c["to_review"]}
    live = {c["cr"] for c in withpr if c["state"] not in ENDED}
    for r in rows:
        head = forge[r["number"]].get("head")
        if not head:
            continue
        if r["cr"] in ready and r["state"] == "open" and r["checks"] == "failing":
            events.append(journal.red_event(d.id, r["cr"], r["pr"], str(head)))
        if r["cr"] in live and r["state"] in {"open", "draft"} and r.get("conflicting"):
            events.append(conflict_event(d.id, r["cr"], r["pr"], str(head)))
    return events


class BatchPrs:
    name = "batch"
    kinds = frozenset({"pr"})

    def collect(self, repo: Repo) -> list[Interest]:
        """The PRs of the followed batch; an unreadable `batch.json` raises (`read_followed`)."""
        d = read_followed(repo)
        if d is None or not to_read(d):
            return []
        return [
            Interest("pr", c["pr"], ALWAYS, f"{d.id} {c['cr']}", self.name)
            for c in state_of(repo, d)
        ]

    def judge(
        self, repo: Repo, interests: list[Interest], facts: dict[str, Facts]
    ) -> list[dict[str, Any]]:
        d = read_followed(repo)
        if d is None:
            return []
        return events_of(d, state_of(repo, d), forge_of(facts))


def forge_of(facts: dict[str, Facts]) -> dict[int, Facts]:
    """A read by link, as `prs.rows_of` reads it: by PR number."""
    forge: dict[int, Facts] = {}
    for link, found in facts.items():
        connector = connector_for(link)
        if connector is not None:
            forge[connector.number(link)] = found
    return forge


def merged_seen(repo: Repo, facts: dict[str, Facts]) -> list[dict[str, Any]]:
    """The forge reader entry's `merged`: one `{"batch", "cr", "pr", "merged_at", "into_cr",
    "landed_with"}` per PR of the followed batch that the read shows merged on the forge, held
    merged by the record or not (`status` tells the ones the record and the journal do not hold;
    `into_cr` and `landed_with`, None for a PR merged into no CR's branch, word it as `merged@1`
    does)."""
    d = read_followed(repo)
    if d is None:
        return []
    withpr = state_of(repo, d)
    branches = {c["branch"]: c["cr"] for c in withpr if c["branch"]}
    return [
        {
            "batch": d.id,
            "cr": r["cr"],
            "pr": r["pr"],
            "merged_at": r["merged_at"],
            "into_cr": (r["merged_into"] or {}).get("cr"),
            "landed_with": (r["landed_with"] or {}).get("cr"),
        }
        for r in prs.rows_of(withpr, forge_of(facts), branches)
        if r["state"] == "merged"
    ]


PROVIDER = BatchPrs()
