"""`status <cr>`: one CR's view, read-only; plain `status` unchanged. Prepared records, the CLI
called in-process."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Chantier

from chantier.core.errors import EXIT_USAGE

BATCH = "batch-01"
PR = "https://github.com/o/r/pull/"
SIZE_CEILING = 1500  # bytes of `status <cr>` on a 12-CR batch (CR-651)


def write(repo: Path, crs: list[dict[str, Any]], mode: str = "stack") -> None:
    folder = repo / ".agents" / "changes" / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    data = {"id": BATCH, "status": "running", "mode": mode, "slots": 2, "crs": crs}
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    (folder / "events.jsonl").write_text("", encoding="utf-8")


def twelve() -> list[dict[str, Any]]:
    """CR-1..7 merged, CR-8 ready, CR-9 working, CR-10 and CR-11 queued, CR-12 queued (after 11)."""
    crs: list[dict[str, Any]] = [
        {"id": f"CR-{i}", "order": i, "status": "merged", "pr": f"{PR}{i}"} for i in range(1, 8)
    ]
    crs += [
        {"id": "CR-8", "order": 8, "status": "ready", "pr": f"{PR}8", "head": "a" * 40},
        {"id": "CR-9", "order": 9, "status": "working"},
        {"id": "CR-10", "order": 10, "status": "queued"},
        {"id": "CR-11", "order": 11, "status": "queued"},
        {"id": "CR-12", "order": 12, "status": "queued", "after": ["CR-11"]},
    ]
    return crs


def test_status_of_a_cr_prints_its_row_its_neighbours_and_nothing_else(
    repo: Path, chantier: Chantier
) -> None:
    write(repo, twelve())
    plain = chantier("status")[1]
    code, out, _ = chantier("status", "CR-7")  # a merged CR: its two neighbours, merged included
    assert code == 0
    assert out[0] == plain[0] and out[-1] == "full: status"
    assert [x.split(" ")[0] for x in out[1:-1]] == ["CR-7", "CR-6", "CR-8"]
    assert all(row in plain for row in out[1:-1] if row.startswith("CR-"))
    out = chantier("status", "CR-8")[1]  # ready: the row, then its `handed back:` line
    assert out[1].startswith("CR-8 ") and out[2].startswith("handed back:")
    assert [x.split(" ")[0] for x in out[3:-1]] == ["CR-7", "CR-9"]
    out = chantier("status", "CR-10")[1]  # queued: its waits
    assert "CR-10" in out[1] and "CR-9" in out[2] + out[3]
    assert all(not x.startswith(("batch:", "stack:")) for x in out)


def test_status_of_a_cr_stays_small_on_a_twelve_cr_batch(repo: Path, chantier: Chantier) -> None:
    write(repo, twelve())
    plain = "\n".join(chantier("status")[1])
    one = "\n".join(chantier("status", "CR-10")[1])
    assert len(one.encode()) <= SIZE_CEILING < len(plain.encode())


@pytest.mark.parametrize(
    "args", [("--refresh",), ("--since", "0"), ("--epoch", "1"), ("--stop-heartbeat",)]
)
def test_status_of_a_cr_refuses_the_options_of_the_plain_form(
    repo: Path, chantier: Chantier, args: tuple[str, ...]
) -> None:
    write(repo, twelve())
    code, out, err = chantier("status", "CR-9", *args)
    assert code == EXIT_USAGE and out == [] and "`status` with no CR" in err


def test_status_of_an_unknown_cr_is_refused_and_notes_are_kept(
    repo: Path, chantier: Chantier
) -> None:
    write(repo, twelve())
    code, _, err = chantier("status", "CR-99")
    assert code == EXIT_USAGE and "unknown CR CR-99" in err
    assert chantier("status", "CR-9", "--notes")[0] == 0
