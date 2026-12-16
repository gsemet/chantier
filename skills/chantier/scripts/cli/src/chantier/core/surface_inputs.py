"""What the Timeline's surface line reads beyond the batch: the other projects' open batches'
events and the limit's history (the `config@1` lines of `surface.slots`), read with no lock and no
git call, as `surface_batches` reads `batch.json`."""

from __future__ import annotations

import json

from chantier.core.errors import ChantierError
from chantier.core.files import rel_in
from chantier.core.records import BatchRecord, read_events
from chantier.core.repo import Repo, surface_projects
from chantier.core.slot_series import Line, SlotInputs, whole
from chantier.core.surface_batches import open_record, project_store

JOURNAL = "forge-journal.jsonl"
KEY = "surface.slots"


def _lines(repo: Repo) -> list[Line]:
    out: list[tuple[int, Line]] = []
    for name in surface_projects(repo.surface_root):
        store = project_store(name, repo)
        rel = rel_in(store.root, store.root / JOURNAL)
        if not store.is_file(rel):
            continue
        for text in store.read_text(rel, "replace").splitlines():
            if KEY not in text:
                continue
            try:
                e = json.loads(text)
            except ValueError:
                continue
            if (
                isinstance(e, dict)
                and e.get("key") == KEY
                and str(e.get("type", "")).startswith("config@")
            ):
                out.append((len(out), (str(e.get("t")), whole(e.get("old")), whole(e.get("new")))))
    return [x for _, x in sorted(out, key=lambda p: (p[1][0], p[0]))]


def for_batch(repo: Repo, d: BatchRecord) -> SlotInputs | None:
    """The inputs of this batch's Timeline: its slots, the surface's limit now, the other open
    batches' events and the limit's history. None for a project that plans in its own repository,
    and a limit that cannot be read counts as no limit."""
    from chantier.core import surface_slots  # noqa: PLC0415

    if not repo.external:
        return SlotInputs(total=d.slots)
    try:
        limit = surface_slots.cap(repo)
    except ChantierError:
        limit = None
    own = surface_slots.project_of(repo)
    others = []
    for name in surface_projects(repo.surface_root):
        record, _ = open_record(name, repo) if name != own else (None, False)
        if record is not None:
            store = project_store(name, repo)
            others.append(read_events(store, store.root / "4-batch"))
    return SlotInputs(d.slots, limit, others, _lines(repo))
