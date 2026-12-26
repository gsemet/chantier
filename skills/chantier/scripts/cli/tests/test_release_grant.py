"""Each release's own approvals, grant and budget amount, and a record written before releases had
their own: one `release` grant on the batch."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import events, open_batch, record, write_record
from conftest import Chantier
from release_world import PR, join, release, releases_after, untouched
from stack_world import Batch
from test_batch_end import cr, patch
from test_gate_carry import git_at
from test_stack_chain import build, push

from chantier.core.errors import EXIT_BUDGET, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.records import BatchRecord
from chantier.stacks import chain

AMOUNT = 3
NO_GO = (
    "; pushing the branch, opening or updating the release PR and attaching its images are not "
    "irreversible: no `release go` for them"
)


def two(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, **kw: Any
) -> tuple[str, str, str]:
    """A merged change, then two releases that wait for nothing open but each other."""
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha", **kw)
    second = release(repo, chantier, "Release two")
    patch(repo, a, status="merged")
    return a, first, second


def test_one_releases_approval_and_grant_allow_nothing_on_the_other(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, first, second = two(repo, chantier, monkeypatch, args=("--budget", 10))
    assert chantier("order", "approve", first, "--note", "tag v1")[0] == 0
    assert chantier("order", "grant", first, "--note", "releases=1")[0] == 0
    patch(repo, first, status="merged")
    code, out, _ = chantier("release", "go", second, "--note", "tag v1")
    assert code == EXIT_PRECONDITION and out[0].startswith("no approval for: tag v1")
    patch(repo, second, pr=PR)
    code, out, _ = chantier("release", "go", second, "--note", f"merge {PR}")
    assert code == EXIT_PRECONDITION and "is the user's to merge" in out[0]
    assert cr(repo, first)["approvals"] == ["tag v1"]
    assert cr(repo, first)["grant"]["autonomous"] == 1
    assert cr(repo, second).get("grant", {}).get("autonomous", 0) == 0
    assert not cr(repo, second).get("approvals")


def test_each_answer_that_turns_a_driver_back_says_a_push_and_images_take_no_go(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--mode", "stack"))

    def go() -> str:
        code, out, err = chantier("release", "go", first, "--note", "tag v1")
        assert code == EXIT_PRECONDITION, err
        return out[0]

    patch(repo, a, status="ready")
    assert "every irreversible step waits for their merge" + NO_GO in go()
    patch(repo, a, status="merged")
    asked = "no approval for: tag v1; the user's word comes as `order approve`"
    assert go() == asked + NO_GO
    patch(repo, first, pr=PR)
    assert go() == f"no: the release PR {PR} is the user's to merge{NO_GO}"


def test_a_stacks_release_pr_is_shipped_and_handed_back_over_ready_crs_with_no_go(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = build(repo, chantier, monkeypatch, Batch("release-over-ready", ("Cr a", "Cr rel")))
    w.edit(1, kind="release", after=[w.crs[0]["id"]])
    a_tip = push(w, 0, "a")
    assert w.ship(0)[0] == 0
    w.edit(0, status="ready")
    git_at(w.wt(1), "reset", "-q", "--hard", a_tip)
    push(w, 1, "r")
    code, _, err = w.ship(1)
    assert code == 0, err
    assert w.cr(1)["pr_draft"] is True
    said = f"{w.cr(1)['pr']} draft on {w.crs[0]['branch']}: waits for the merge"
    code, _, err = chantier(
        "handback", w.crs[1]["id"], "ready", said, "--no-gate", "no long gate declared"
    )
    assert code == 0, err
    assert w.cr(1)["status"] == "ready" and w.cr(0)["status"] == "ready"
    assert [e for e in events(repo) if e["kind"] == "release-go"] == []


def test_a_spent_release_amount_stops_that_release_and_its_fixes_only(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a, b), first = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "grant", first, "--note", "fixes=on budget=1")[0] == 0
    assert record(repo)["budget_usd"] is None, "a release amount is not the batch's budget"
    fix, _ = join(repo, chantier, "Fix", "--fix-for", first)
    patch(repo, a, status="merged")
    patch(repo, b, status="merged")
    patch(repo, first, cost_usd=0.6)
    patch(repo, fix, cost_usd=0.6)
    for cr_id in (fix, first):
        if cr_id == first:
            patch(repo, fix, status="merged")
        code, out, err = chantier("take", cr_id, "--epoch", 1)
        assert code == EXIT_BUDGET and f"{first}'s $1" in err + "\n".join(out)
    code, out, _ = chantier("release", "go", first, "--note", "tag v1")
    assert code == EXIT_BUDGET and f"{first}'s amount is spent ($1.20 of $1)" in out[0]
    other, _ = join(repo, chantier, "Other")
    code, _, err = chantier("take", other, "--epoch", 1)
    assert code == 0, err
    patch(repo, other, status="merged")
    assert chantier("order", "grant", first, "--note", "budget=5")[0] == 0
    code, _, err = chantier("take", first, "--epoch", 1)
    assert code == 0, err


def test_a_spent_batch_budget_stops_every_release(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, first, _ = two(repo, chantier, monkeypatch, args=("--budget", 1))
    assert chantier("order", "grant", first, "--note", "budget=100")[0] == 0
    write_record(repo, {**record(repo), "spent_usd": 2})
    code, out, err = chantier("take", first, "--epoch", 1)
    assert code == EXIT_BUDGET and "of $1" in err + "\n".join(out)


@pytest.mark.parametrize(
    "case",
    [
        ((), "releases=1 budget=5", True),
        (("--budget", 5), "releases=1", True),
        ((), "releases=1", False),
        ((), "fixes=on", False),
    ],
    ids=["amount-only", "batch-only", "neither", "fixes-neither"],
)
def test_a_grant_needs_its_releases_amount_or_the_batch_budget(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[tuple[object, ...], str, bool],  # the open's flags, the grant, taken
) -> None:
    batch, note, taken = case
    _, first = releases_after(repo, chantier, monkeypatch, "Alpha", args=batch)
    before = untouched(repo)
    code, _, err = chantier("order", "grant", first, "--note", note)
    if taken:
        assert code == 0, err
    else:
        assert code == EXIT_USAGE and "budget=<usd>" in err and "order budget" in err
        assert untouched(repo) == before


def waiver(order: str, scope: str, **more: str) -> dict[str, str]:
    return {"order": order, "scope": scope, "note": "the user's word", **more}


def old_world(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, published: int = 0
) -> tuple[list[str], dict[str, Any]]:
    """A record of the shape written before this change: one `release` grant on the batch, merged,
    cancelled and working CRs, CR gate waivers, and a release that waits for a CR added later."""
    ids = open_batch(repo, chantier, monkeypatch, "Merged", "Gone", args=("--mode", "stack"))
    first = release(repo, chantier, "Release")
    late, _ = join(repo, chantier, "Late")
    patch(repo, ids[0], status="merged", gate_waiver=waiver("O-1", "stack"))
    patch(repo, ids[1], status="cancelled", left_to="3-ready")
    patch(repo, late, status="working", gate_waiver=waiver("O-2", "cr", follow_up="gate-later"))
    d = record(repo)
    for c in d["crs"]:
        c.pop("grant", None)
    grant = {"autonomous": 0, "fixes": False, "published": published, "cr": first}
    write_record(repo, {**d, "release": grant})
    return [*ids, first, late], grant


def test_an_old_record_is_read_and_written_back_without_loss(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (_, _, first, late), grant = old_world(repo, chantier, monkeypatch)
    before = record(repo)
    assert [c.id for c in chain(BatchRecord.model_validate(before))] == [late, first]
    code, _, err = chantier("status")
    assert code == 0, err
    code, _, err = chantier("order", "note", late, "--note", "hello")
    assert code == 0, err
    after = record(repo)
    assert after["release"] == grant
    for old, new in zip(before["crs"], after["crs"], strict=True):
        assert {k: v for k, v in new.items() if k not in ("notes", "updated")} == {
            k: v for k, v in old.items() if k not in ("notes", "updated")
        }
    assert chantier("order", "grant", first, "--note", f"fixes=on budget={AMOUNT}")[0] == 0
    assert "release" not in record(repo) or record(repo)["release"] is None
    moved = cr(repo, first)["grant"]
    assert moved["fixes"] is True and moved["budget_usd"] == AMOUNT
    assert moved["autonomous"] == 0 and moved["published"] == 0 and "cr" not in moved


def test_each_release_command_ends_with_its_one_next_line(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--budget", 10))
    patch(repo, a, status="merged")
    assert chantier("order", "approve", first, "--note", "tag v1")[0] == 0
    code, _, err = chantier("take", first, "--epoch", 1)
    assert code == 0, err
    n = cr(repo, first)["lease"]["n"]

    def unread(*_: object) -> None:
        raise ChantierError("no transcript")

    monkeypatch.setattr("chantier.commands.batch_status.refresh_spend", unread)  # a spend line

    def said(code: int, *args: object) -> str:
        got, out, err = chantier("release", *args)
        assert got == code, err
        if args[0] == "go" and code == 0:
            assert out[-2].startswith("spend not refreshed: "), out
        lines = [x for x in out if x.startswith("next: ")]
        assert lines == ([out[-1]] if code == 0 else []), out
        return lines[0] if lines else ""

    go = f'`release go {first} --note "<the action>" --lease {n}`'
    start = said(0, "start", first)
    asked = f'`phase {first} release "<step>" --lease {n}`'
    assert start.startswith("next: the procedure's first step; " + asked)
    assert go in start
    working = said(0, "go", first, "--note", "tag v1")
    assert working.startswith("next: do that action and only it") and go in working
    assert f'`release published {first} --note "<version and link>" --lease {n}`' in working
    said(EXIT_PRECONDITION, "go", first, "--note", "tag v2")  # answered no: none
    published = said(0, "published", first, "--note", "v1")
    assert published == "next: the rest of `help release-end`"
    patch(repo, first, status="ready", pr=PR)
    assert chantier("order", "grant", first, "--note", "releases=2")[0] == 0
    merge = said(0, "go", first, "--note", f"merge {PR}")
    assert merge == "next: merge that PR at its judged head; `help merge-under-grant`"


@pytest.mark.parametrize("source", ["published", "merged_pr"])
def test_an_old_records_acted_release_stays(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    (_, _, first, _), _ = old_world(repo, chantier, monkeypatch, int(source == "published"))
    if source == "merged_pr":
        patch(repo, first, merged_pr=PR)
    before = untouched(repo)
    code, _, err = chantier("order", "drop", first, "--note", "ready")
    assert code == EXIT_PRECONDITION and "did what cannot be undone" in err
    assert untouched(repo) == before
    patch(repo, first, left_to="3-ready")
    before = untouched(repo)
    code, _, err = chantier("cancel", first, "--epoch", 1)
    assert code == EXIT_PRECONDITION and "did what cannot be undone" in err
    assert untouched(repo) == before
