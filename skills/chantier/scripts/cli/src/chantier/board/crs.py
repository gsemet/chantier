"""The batch's CRs as the board draws them: every CR, with the meanings chantier gives
"ready", "to review", the stack and a PR's base, derived here so no view computes them."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from chantier.board.backlog import count_files, description, issue_page
from chantier.core import environment_slots, leases, surface_words
from chantier.core import waits as typed_waits
from chantier.core.cr_times import cr_times
from chantier.core.files import rel_in, subject
from chantier.core.no_pr import holds_no_place, in_no_chain, summary
from chantier.core.records import BatchRecord, CrEntry, EventRecord, Lease
from chantier.core.releases import fix_apart, merged_release, ranked, releases
from chantier.core.repo import Repo
from chantier.core.rounds import round_limit
from chantier.lifecycle.stages import STATE_FOLDERS
from chantier.rails import ENDED, series_predecessor
from chantier.rails_proven import proven
from chantier.stack_words import READY_TO_MERGE, ready_word
from chantier.stacks import chain, stack_base, top_cr
from chantier.status import handover_words
from chantier.status.gate import gate_view
from chantier.status.views import shown_title
from chantier.status.words import next_to_start, phase_text, severity, state_label, waits


def link_of(url: str | None) -> str | None:
    """A link only for an http(s) URL; anything else is not one."""
    return url if url and re.match(r"https?://", url) else None


def followed_pr(c: CrEntry) -> str | None:
    """The CR's PR link as chantier reads and waits for it: none for a CR that ends with no PR
    (findings ready or done), whose recorded PR is only named, never read (`holds_no_place`)."""
    return None if holds_no_place(c) else link_of(c.pr)


def handed_back_at(events: list[EventRecord], cr: str) -> str | None:
    """The `t` of the CR's last `handback` with `result: ready`."""
    found = [e.t for e in events if e.kind == "handback" and e.cr == cr and e.result == "ready"]
    return found[-1] if found else None


def _open_after(d: BatchRecord, c: CrEntry) -> list[CrEntry]:
    found = {x.id: x for x in d.crs}
    return [
        found[i]
        for i in c.after
        if i in found and found[i].status not in ENDED and not holds_no_place(found[i])
    ]


def _on(d: BatchRecord, repo: Repo, branch: str) -> str:
    """The CR whose branch this is, else the branch (the default one)."""
    by_branch = {x.branch: x.id for x in d.crs if x.branch}
    return by_branch.get(branch, branch)


def base_of(d: BatchRecord, c: CrEntry, repo: Repo) -> dict[str, str]:
    """The base of the CR's PR: its place in the stack once stacked (else where `stack` will put
    it), the CR under it in a series, else its last open dependency, else the default branch; the
    default branch for a CR `in_no_chain` (a study or pruning CR not placed), and no such CR's
    branch for any other."""
    default: str = repo.config["default_branch"] or "main"
    if in_no_chain(c):
        return {"on": default, "why": "default"}
    if d.mode == "stack" and c.id in [x.id for x in chain(d)]:
        branch = stack_base(d, c, repo)
        deps = [x.branch for x in _open_after(d, c)]
        why = "stack" if c.stacked else "dependency" if branch in deps else "planned"
        return {"on": _on(d, repo, branch), "why": why}
    if d.mode == "series":
        if under := _series_under(d, c):
            return {"on": under.id, "why": "series"}
    elif not fix_apart(d.crs, c) and (
        open_ := [x for x in _open_after(d, c) if not in_no_chain(x)]
    ):
        return {"on": open_[-1].id, "why": "dependency"}
    return {"on": default, "why": "default"}


def _series_under(d: BatchRecord, c: CrEntry) -> CrEntry | None:
    """The open CR a series puts under `c`: for a release the highest of the order below it, for
    any other CR its predecessor, none once that one has ended or its release PR is merged."""
    if c.kind == "release":
        outside = c.status in ENDED or merged_release(c)  # a later PR sits on the default
        return None if outside else top_cr(d, c)
    pred = series_predecessor(d.crs, c)
    done = pred is None or pred.status == "merged" or merged_release(pred)
    return None if done else pred


def lease_view(repo: Repo, unit: str, lease: Lease | None) -> dict[str, Any] | None:
    """A unit's last lease as facts, None when it never had one: the record's `n`, `renewed`,
    `expires` and `ended`, and the long gate keeping it. Read-only; never the word `live`, which
    changes with the clock."""
    if lease is None:
        return None
    return {
        "n": lease.n,
        "renewed": lease.renewed,
        "expires": lease.expires,
        "ended": lease.ended,
        "gate": leases.gate_keeping(repo, unit),
    }


def _folder_of(repo: Repo, c: CrEntry) -> Path | None:
    try:
        folder = repo.planning_path(c.path) if c.path else None
    except OSError:
        return None
    if folder and repo.store.is_dir(rel_in(repo.store.root, folder)):
        return folder
    return None


def stage_of(repo: Repo, folder: Path | None) -> str | None:
    """The batch folder the CR is in (`1-pending`, `2-actives`, `3-done`), read from its folder on
    disk; `None` for a CR out of the batch's folders."""
    parts = repo.rel(folder).split("/") if folder else []
    return (
        parts[1] if len(parts) > 1 and parts[0] == "4-batch" and parts[1] in STATE_FOLDERS else None
    )


def _row(repo: Repo, d: BatchRecord, c: CrEntry, events: list[EventRecord]) -> dict[str, Any]:
    folder = _folder_of(repo, c)
    waiting = waits(d, c, proven(d, events))
    place = [x.id for x in chain(d)]
    ranks = [x.id for x in ranked(d.crs)]
    readiness = ready_word(d, c, repo)
    return {
        "phase": phase_text(c),
        "next_to_start": False,  # the CR `takeable` lists first: `cr_rows`
        "held_back": None,  # the sentence on the CR `next_to_start` names: `cr_rows`
        "cr": c.id,
        "title": subject(shown_title(repo.store, c.title, folder)),
        "folder": repo.rel(folder) if folder else None,
        "state": handover_words.published(c),
        "label": state_label(repo, d, c, waiting),
        "readiness": ready_word(d, c, repo),
        "severity": severity(c),
        "round": c.round,
        "round_limit": round_limit(d, c),
        "cost_usd": c.cost_usd,
        "cost_unpriced": c.cost_unpriced,
        "pr": c.shown_pr(),
        "pr_merged": not link_of(c.pr) and bool(link_of(c.merged_pr)),
        # ends with no PR (findings ready, or done): its PR, if any, is named, never read
        "no_pr": summary(c) if holds_no_place(c) else None,
        "blocked": handover_words.open_block(c),
        "waits": waiting,
        "open_waits": typed_waits.open_of(c.waits) if typed_waits.counted(c.status) else [],
        "kind": c.kind if c.kind in {"fix", "release"} else None,
        "order": c.order,
        "rank": ranks.index(c.id),  # its place in the order of a stack or a series
        "apart": fix_apart(d.crs, c) or merged_release(c),  # stands outside that order
        "stacked": c.stacked,
        "after": list(c.after),
        "merged_at": c.merged_at,
        "updated": c.updated,
        "branch": c.branch,
        "handed_back_at": handed_back_at(events, c.id),
        "times": cr_times(events, c),
        "stage": stage_of(repo, folder),
        "files": count_files(repo.store, folder) if folder else 0,
        "description": description(repo.store, folder) if folder else "",
        "issue": issue_page(repo.store, folder) if folder else None,
        "chain_place": place.index(c.id) + 1 if c.id in place else None,
        "base": base_of(d, c, repo),
        "gate": gate_view(repo, d, c, events),
        "to_review": readiness == READY_TO_MERGE,  # its PR out of draft, as all under it
        "lease": lease_view(repo, c.id, c.lease),
        "environment": c.environment,  # the other machine it runs or ran on, None on this one
    }


def merge_order(d: BatchRecord, rows: list[dict[str, Any]]) -> list[str]:
    """The CRs to review, in the order their PRs are merged: a stack from its top (a release PR
    outside it last), a series in its order (a CR outside it last), parallel ones by hand-back,
    each release after the CRs it waits for."""
    review = {r["cr"]: r for r in rows if r["to_review"]}
    if d.mode == "stack":
        stacked = [x.id for x in reversed(chain(d)) if x.id in review]
        return stacked + [r.id for r in releases(d.crs) if r.id in review and merged_release(r)]
    if d.mode == "series":
        return sorted(review, key=lambda i: (review[i]["apart"], review[i]["rank"]))
    return _by_hand_back(d, review)


def _by_hand_back(d: BatchRecord, review: dict[str, dict[str, Any]]) -> list[str]:
    """The parallel order: the change CRs by hand-back, then each release, in the order they
    were added, right after the last CR of the list it waits for (at the front with none)."""
    waiting = [r for r in releases(d.crs) if r.id in review]
    held = {r.id for r in waiting}
    found = sorted(
        (i for i in review if i not in held), key=lambda i: review[i]["handed_back_at"] or ""
    )
    for r in waiting:
        at = max((found.index(i) + 1 for i in r.after if i in found), default=0)
        found.insert(at, r.id)
    return found


def cr_rows(repo: Repo, d: BatchRecord, events: list[EventRecord]) -> list[dict[str, Any]]:
    """Every CR of the batch, merged and cancelled included, in order."""
    first = next_to_start(d, events, environment_slots.freed(repo, d))
    rows = [_row(repo, d, c, events) for c in sorted(d.crs, key=lambda x: x.order)]
    why = surface_words.take_held_back(repo, d, events)
    for row in rows:
        row["next_to_start"] = row["cr"] == first
        if row["next_to_start"]:
            row["held_back"] = why
    return rows
