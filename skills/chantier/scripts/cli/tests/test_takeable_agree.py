"""One list of takeable CRs: the board's `next` tag, the idle sentence, the surface's `Load.ready`
and `next_to_start` name the same first CR (a cleared blocked CR before a queued one, and a
project with no queued CR too)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from chantier.board.state import project_state
from chantier.core import clock, surface_slots, surface_words
from chantier.core.batch import read_batch, resolve_batch
from chantier.core.records import read_events
from chantier.core.repo import Repo
from chantier.status.words import next_to_start, takeable

T0, T1, T2 = "2030-01-01T09:00:00Z", "2030-01-01T09:10:00Z", "2030-01-01T09:20:00Z"
WAIT = {"id": "W-1", "type": "merge", "ref": "PR 9", "since": T0, "cleared_at": T2}
WORKING = {"id": "CR-1", "status": "working", "order": 1}
CLEARED = {"id": "CR-2", "status": "blocked", "order": 2, "waits": [WAIT]}
OPEN = {"id": "CR-2", "status": "blocked", "order": 2, "waits": [{**WAIT, "cleared_at": None}]}
QUEUED = {"id": "CR-3", "status": "queued", "order": 3}
EVENTS = [
    {"t": T0, "actor": "foreman", "kind": "take", "cr": "CR-1"},
    {"t": T1, "actor": "driver", "kind": "handback", "cr": "CR-2", "result": "blocked"},
]


def write(surface: Any, crs: list[dict[str, Any]]) -> None:
    folder = surface.project / "changes" / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    record = {
        "id": "batch-01",
        "status": "running",
        "steering": "foreman",
        "mode": "parallel",
        "slots": 2,
        "created": T0,
        "crs": crs,
    }
    (folder / "batch.json").write_text(json.dumps(record), encoding="utf-8")
    (folder / "events.jsonl").write_text("\n".join(map(json.dumps, EVENTS)) + "\n", "utf-8")


@pytest.mark.parametrize(
    ("crs", "first"),
    [
        ([WORKING, CLEARED, QUEUED], "CR-2"),  # cleared before the queued one
        ([WORKING, CLEARED], "CR-2"),  # a project with no queued CR
        ([WORKING, OPEN, QUEUED], "CR-3"),  # a wait still open
        ([WORKING, OPEN], None),  # nothing to take, and not "no queued CR" alone
    ],
    ids=["cleared first", "no queued CR", "open wait", "nothing"],
)
def test_every_reader_names_the_same_first_cr(
    surface: Any, crs: list[dict[str, Any]], first: str | None
) -> None:
    clock.fix("2030-01-01T10:00:00Z")
    write(surface, crs)
    repo = Repo.find(project=str(surface.project), readonly=True)
    d = read_batch(repo, resolve_batch(repo, None))
    events = read_events(repo.store, repo.batch_dir(d.id))
    assert [t.cr for t in takeable(d, events)][:1] == ([first] if first else [])
    assert next_to_start(d, events) == first
    rows = project_state("demo", repo, True, None)["batch"]["crs"]
    assert [r["cr"] for r in rows if r["next_to_start"]] == ([first] if first else [])
    ready = surface_slots.loads(repo, d)[0].ready
    assert ready == first
    reason = surface_words.idle_text(repo, d, None, events)
    assert (reason is None) == (first is not None)  # a takeable CR leaves no idle sentence
    if first is None:
        assert reason is not None and "slots idle" in reason
