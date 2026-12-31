"""The orders the Foreman gives itself: a repair CR whose ask got no answer, and one slot more
for one step."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import batch_of, changes, events, open_batch, prepared, record, write_record
from conftest import Chantier
from release_world import releases_after
from test_batch_end import patch
from test_stack_base import REPO

from chantier.core import clock
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE
from chantier.stacks import stack_base

OWN = [  # (what the Foreman's `order add --repair --epoch` names, what the refusal says)
    ((), "ask the Site Manager first"),
    (("--asked", "A-9"), "unknown ask A-9"),
    (("--asked", "A-2"), "not the repair ask of"),
    (("--asked", "A-1"), "more minute(s) to answer"),
]


@pytest.mark.parametrize("answered", [False, True], ids=["no-answer", "answered"])
def test_the_foremans_repair_add_waits_for_an_answer_that_did_not_come(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, answered: bool
) -> None:
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix("2030-01-01T10:00:00Z")
    (one,) = open_batch(repo, chantier, monkeypatch, "Live one")
    folder = prepared(repo, chantier, "Repair the check")
    add = ("order", "add", "--note", str(folder), "--repair", "--epoch", 1)
    ask = f"question batch repair {folder.name}: lint red on {one}: a new rule"
    assert chantier("asks", ask)[0] == 0
    assert chantier("asks", f"question {one} which colour?")[0] == 0
    files = (changes(repo) / "4-batch" / "batch.json", changes(repo) / "4-batch" / "events.jsonl")
    before = [f.read_bytes() for f in files]
    for named, said in OWN:
        code, _, err = chantier(*add, *named)
        assert code != 0 and said in err, (named, err)
    for other in (("rounds", one, "--note", "9"), ("drop", one, "--note", "trash"), ("add",)):
        args = other if len(other) > 1 else (*other, "--note", str(folder))
        code, _, err = chantier("order", *args, "--epoch", 1)
        assert code == EXIT_USAGE and "--repair" in err, other
    assert [f.read_bytes() for f in files] == before
    if answered:
        assert chantier("order", "note", one, "--note", "repair: no")[0] == 0
    clock.fix("2030-01-01T10:20:00Z")
    due = [x for x in chantier("next", "--epoch", 1)[1] if "--repair --asked A-1" in x]
    assert bool(due) != answered
    if answered:
        return
    code, out, err = chantier(*add, "--asked", "A-1")
    assert code == 0, err
    assert "first in the order" in "\n".join(out)
    own = next(e for e in events(repo) if e["kind"] == "order" and e.get("asked"))
    assert (own["actor"], own["asked"]) == ("foreman", "A-1")
    assert min(record(repo)["crs"], key=lambda c: c["order"])["id"] != one
    assert not any("--repair --asked" in x for x in chantier("next", "--epoch", 1)[1])


def test_a_repair_cr_goes_below_the_open_ones_and_starts_on_the_default_branch(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = open_batch(
        repo, chantier, monkeypatch, "A", "B", "C", args=("--mode", "stack", "--slots", 4)
    )
    data = record(repo)
    for i, c in enumerate(data["crs"], 1):
        c.update(order=i, status="ready")
    write_record(repo, data)
    folder = prepared(repo, chantier, "Repair")
    code, _, err = chantier("order", "add", "--note", str(folder), "--repair")
    assert code == 0, err
    crs = sorted(batch_of(repo).crs, key=lambda x: x.order)
    fix = crs[0].id
    assert [x.id for x in crs] == [fix, *ids]
    assert stack_base(batch_of(repo), crs[1], REPO) == "main"  # nothing to stack on yet
    code, out, err = chantier("take", fix, "--epoch", 1)
    assert code == 0, err
    assert " base origin/main;" in next(x for x in out if x.startswith("worktree: "))


@pytest.mark.parametrize("started", [False, True], ids=["release-waits", "release-started"])
def test_a_repair_add_says_where_a_release_leaves_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, started: bool
) -> None:
    _, rel = releases_after(repo, chantier, monkeypatch, "A", args=("--mode", "stack"))
    if started:
        patch(repo, rel, status="working", attempts=1)
    folder = prepared(repo, chantier, "Repair")
    code, out, err = chantier("order", "add", "--note", str(folder), "--repair")
    assert code == 0, err
    said = next(x for x in out if x.startswith("added "))
    assert (f"not first in the order: it sits above {rel}" in said) is started, said
    assert ("first in the order: it starts on the default branch" in said) is not started, said


SLOTS = {  # from 1 slot: (who, the number, accepted)
    "one-more-then-back": [
        ("own", 3, False),
        ("own", 1, False),
        ("own", 0, False),
        ("own", 2, True),
        ("own", 3, False),
        ("own", 0, False),
        ("own", 1, True),
        ("own", 0, False),
        ("own", 2, True),
    ],
    "the-users-number-ends-the-raise": [
        ("own", 2, True),
        ("user", 3, True),
        ("own", 2, False),
        ("own", 4, True),
        ("own", 3, True),
    ],
    "never-over-a-hold": [("user", 0, True), ("own", 1, False), ("own", 0, False)],
}


@pytest.mark.parametrize("steps", list(SLOTS.values()), ids=list(SLOTS))
def test_the_foreman_raises_the_slots_by_one_and_puts_them_back(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    steps: list[tuple[str, int, bool]],
) -> None:
    open_batch(repo, chantier, monkeypatch, "Live one", args=("--slots", 1))
    record_file = changes(repo) / "4-batch" / "batch.json"
    for who, n, accepted in steps:
        before = record_file.read_bytes()
        epoch = ("--epoch", 1) if who == "own" else ()
        code, _, err = chantier("order", "slots", "--note", n, *epoch)
        if not accepted:
            assert code == EXIT_PRECONDITION and "the user's" in err, (who, n, err)
            assert record_file.read_bytes() == before
            continue
        assert code == 0, (who, n, err)
        assert record(repo)["slots"] == n
        if who == "own":
            assert record(repo)["orders"][-1]["done"]
            assert events(repo)[-1]["actor"] == "foreman"
