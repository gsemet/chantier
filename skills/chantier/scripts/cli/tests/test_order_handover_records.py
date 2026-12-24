"""`order handover` and `order return` on prepared batch records, no real Driver worktree behind
them: the refusals, the slot, what waits above a handed CR in a stack or a series."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, open_batch, record, write_record
from conftest import Chantier, sh
from test_order_handover import PR, cr_entry
from test_release_due import ENDS, HELD, OVER, event, lines, world

from chantier.board.needs import needs_you
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE
from chantier.core.handover_record import Handover
from chantier.core.records import CrEntry
from chantier.core.repo import Repo


def state(**fields: Any) -> Callable[[dict[str, Any]], None]:
    def mutate(data: dict[str, Any]) -> None:
        data["crs"][0].update(fields)

    return mutate


@pytest.mark.parametrize(
    ("mutate", "words"),
    [
        (state(status="queued"), "is queued: nothing to take over yet"),
        (state(status="ready"), "is ready: take it back first (`take CR-1 --note"),
        (state(held="O-9", status="blocked"), "is held (order O-9): `order unhold CR-1` first"),
        (state(parked="2026-11-21T10:00:00Z", status="blocked"), "is parked: clear its wait"),
        (state(kind="release"), "is a release CR: none: its irreversible steps"),
        (state(worktree="nowhere"), "has no worktree yet: nothing to take over yet"),
        (state(), "has no worktree yet: nothing to take over yet"),
    ],
)
def test_handover_refuses_and_records_nothing(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mutate: Callable[[dict[str, Any]], None],
    words: str,
) -> None:
    (one,) = open_batch(repo, chantier, monkeypatch, "A")
    assert chantier("take", one, "--epoch", 1)[0] == 0
    data = record(repo)
    mutate(data)
    write_record(repo, data)
    code, _, err = chantier("order", "handover", one)
    assert code == EXIT_PRECONDITION and words.replace("CR-1", one) in err, err
    assert record(repo) == data
    code, _, err = chantier("order", "return", one)
    assert code == EXIT_PRECONDITION and "is not handed over" in err, err
    code, _, err = chantier("order", "handover", one, "--unreachable")
    assert code == EXIT_PRECONDITION and "has no open handover" in err, err
    code, _, err = chantier("order", "note", one, "--unreachable", "--note", "x")
    assert code == EXIT_USAGE and "goes with `order handover" in err, err


def waive(repo: Path, order: str) -> None:
    data = record(repo)
    data["crs"][0]["gate_waiver"] = {"order": order, "scope": "cr", "note": "no gate"}
    write_record(repo, data)


@pytest.mark.parametrize(
    ("mode", "source", "waived_by", "kept"),
    [
        ("parallel", "blocked", "O-1", False),  # waived before the handover: dropped
        ("stack", "working", "O-9", True),  # waived during it: it survives the return
        ("series", "working", "O-1", False),
    ],
)
def test_the_slot_is_freed_and_the_returned_cr_is_owed_a_take_before_the_queued(  # noqa: PLR0913, PLR0917
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    source: str,
    waived_by: str,
    kept: bool,
) -> None:
    one, two = open_batch(
        repo, chantier, monkeypatch, "A", "B", args=("--mode", mode, "--slots", 1)
    )
    assert chantier("take", one, "--epoch", 1)[0] == 0
    cr = cr_entry(repo)
    sh("git", "worktree", "add", "-q", "-b", cr["branch"], cr["worktree"], "HEAD", cwd=repo)
    if source == "blocked":
        why = ("question: which?", "--wait", "answer=which?")
        assert chantier("handback", one, "blocked", *why)[0] == 0
    assert chantier("order", "note", one, "--note", "O-1, before the handover")[0] == 0

    if not kept:
        waive(repo, waived_by)
    _, out, _ = chantier("order", "handover", one)
    oid = cr_entry(repo)["handover"]["order"]
    if source == "working":
        assert any("requested" in x for x in out), out
        assert chantier("order", "done", oid, "--epoch", 1)[0] == 0
    else:
        assert any("given at once" in x for x in out), out
    assert cr_entry(repo)["handover"]["given"]
    if kept:
        waive(repo, waived_by)
    _, out, _ = chantier("next", "--epoch", 1)
    assert mode != "parallel" or any(f"take {two}" in x for x in out), out
    code, out, err = chantier("order", "return", one)
    assert code == 0, err
    assert any("gate waiver of before the handover is dropped" in x for x in out) is not kept, out
    entry = cr_entry(repo)
    assert ("gate_waiver" in entry) is kept
    assert all(w["cleared_at"] for w in entry.get("waits", [])), entry["waits"]
    says_returned(repo, chantier, one)
    _, out, _ = chantier("next", "--epoch", 1)
    due = "\n".join(out)
    assert f"take {one}" in due, out
    assert f"take {two}" not in due or due.index(f"take {one}") < due.index(f"take {two}"), out


def says_returned(repo: Path, chantier: Chantier, one: str) -> None:
    """A returned CR says so in STATUS.json and `status`, and waits for no one's answer."""
    entry = cr_entry(repo)
    shown = json.loads((changes(repo) / entry["path"] / "STATUS.json").read_text(encoding="utf-8"))
    assert shown["state"] == "blocked" and shown["blocked"].startswith("returned: order O-")
    assert shown["severity"] == "yellow" and shown["label"].startswith("🟠 blocked Returned")
    assert shown["now"].startswith("Returned by the user") and "steering" in shown["next"]
    row = {"cr": one, "title": "A", "state": shown["state"], "blocked": shown["blocked"]}
    assert needs_you({"batch": {"crs": [row], "merge_order": []}}) == []
    _, out, _ = chantier("status")
    assert not any("waits for the user" in x for x in out), out


@pytest.mark.parametrize("mode", ["stack", "series"])
def test_nothing_restacks_or_pushes_above_a_handed_cr_until_its_return(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    low, mid, top = open_batch(repo, chantier, monkeypatch, "A", "B", "C", args=("--mode", mode))
    data = record(repo)
    data["crs"][0].update(status="ready", pr=PR)
    data["crs"][1].update(status="blocked", blocked_reason="why", worktree=str(repo))
    data["crs"][2].update(status="ready", pr=PR.replace("/1", "/2"), stacked=True)
    write_record(repo, data)
    assert chantier("order", "handover", mid)[0] == 0
    code, _, err = chantier("push", top, "--unit", "stack")
    assert code == EXIT_PRECONDITION and f"{mid} is handed over" in err, err
    assert chantier("order", "merged", low)[0] == 0
    _, out, _ = chantier("next", "--epoch", 1)
    assert not any("restack owed" in x for x in out), out
    data = record(repo)
    data["crs"][1]["worktree"] = str(repo / "gone")
    write_record(repo, data)
    assert chantier("order", "return", mid)[0] == 0
    _, out, _ = chantier("next", "--epoch", 1)
    assert mode != "stack" or any("restack owed" in x for x in out), out


@pytest.mark.parametrize("handed_below", [True, False])
def test_a_release_done_asks_no_restack_above_a_handed_cr(
    repo: Any, chantier: Chantier, handed_below: bool
) -> None:
    fields, kw = ENDS["released"]
    back = event("handback", "CR-2", HELD, result="ready")
    events_ = [back, event(cr="CR-1", t=OVER, **kw)]
    d = world("stack", fields, {"pr_draft": True, "stacked": True}, "stack-ready-to-merge")
    if handed_below:
        h = Handover(order="O-1", t=OVER, from_status="blocked")
        d.crs.insert(1, CrEntry(id="CR-3", order=1, status="blocked", handover=h))
    said = "\n".join(lines(Repo.find(repo), d, events_))
    assert ("release done: CR-1" in said) is not handed_below, said
