"""A ready CR a release holds from its merge reads the same words in its label and in its line,
whichever reading it has: a running release that does not wait for it (with the command that adds
it), a release that left with its changes carried, or a release PR its grant keeps a draft. The
shipped cards and docs quote the old reading nowhere."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, record
from conftest import PLUGIN_ROOT, SKILL, Chantier
from release_world import PR
from test_batch_end import patch
from test_release_carries import gone, world
from test_release_forge import GITHUB, granted
from test_release_order import entry, loaded, stacked

from chantier.core.repo import Repo
from chantier.status.words import state_label
from chantier.status.write import write_batch


def held(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> tuple[str, str]:
    """The world of one reading: the held CR's id and its reading."""
    if case == "running":
        _, _, rel, c = stacked(repo, chantier, monkeypatch, "stack")
        patch(repo, c, status="ready", attempts=1, pr=PR, pr_draft=False, stacked=True)
        return c, f"{rel} does not wait for it: order after {rel} --add {c}"
    if case == "carries":
        _, rel, c, _ = world(repo, chantier, monkeypatch, "stack")
        gone(chantier, rel, "trash")
        return c, f"carries {rel}'s changes"
    (_, _, rel), _ = granted(repo, chantier, monkeypatch, GITHUB)
    return rel, "held for its grant"


def status_files(folder: Path) -> tuple[dict[str, Any], str]:
    return (
        json.loads((folder / "STATUS.json").read_text(encoding="utf-8")),
        (folder / "STATUS.md").read_text(encoding="utf-8"),
    )


@pytest.mark.parametrize("case", ["running", "carries", "grant"])
def test_a_held_cr_reads_the_same_words_in_its_label_and_its_line(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    cr_id, reading = held(repo, chantier, monkeypatch, case)
    label = f"🟤 PR in draft, {reading}"
    d, here = loaded(repo), Repo.find(repo)
    assert state_label(here, d, entry(d, cr_id), []) == label
    write_batch(here, d, changes(repo) / "4-batch")  # the STATUS files, as a saved change writes
    code, out, err = chantier("status")
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("handed back:") and cr_id in x]
    assert f"do not merge: {reading}" in line and "waits for" not in line
    batch, batch_md = status_files(changes(repo) / "4-batch")
    (row,) = [r for r in batch["crs"] if r["cr"] == cr_id]
    path = next(c["path"] for c in record(repo)["crs"] if c["id"] == cr_id)
    own, own_md = status_files(changes(repo) / path)
    assert row["label"] == own["label"] == label and "waits for" not in label
    assert f"[{label}](" in batch_md and label in own_md


OLD = re.compile(r"do not merge: waits for|(?:changes?|waits) (?:it )?until it starts")


def test_the_shipped_texts_quote_the_old_reading_nowhere() -> None:
    """The cards, the docs and the scenario's README at the head under test."""
    roots = [SKILL / "references", PLUGIN_ROOT / "docs"]
    files = [f for r in roots for f in r.rglob("*.md")]
    files.append(PLUGIN_ROOT / "scenario" / "README.md")
    assert files
    found = [
        f"{f.relative_to(PLUGIN_ROOT)}: {m.group(0)}"
        for f in files
        for m in [OLD.search(f.read_text(encoding="utf-8"))]
        if m
    ]
    assert found == []
