"""A clean restack carries the pass and the verdict even when the gate recorded a base below the
CR below (the judged commits then hold that CR's own): in-process on a prepared repository. A
second `ship --conflict` at the same head voids nothing more (CR-558), on the events alone."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, record, write_record
from conftest import Chantier, sh
from test_carry_ship import (  # noqa: F401  (stack, stack3 are fixtures)
    PR,
    events,
    judge,
    remote,
    ship_off,
    stack,
    stack3,
)
from test_gate_carry import commit, git_at

from chantier.commands import driver_checks
from chantier.commands.crs import carry_at, judged_verdict
from chantier.core.records import CrEntry, EventRecord

World = tuple[Path, Chantier, list[dict[str, Any]]]


def _started_on_a(repo: Path, a: dict[str, Any], b: dict[str, Any]) -> tuple[str, str, str]:
    """B started on A's tip and is judged there, the gate having recorded main as its base:
    returns main, A's tip and the judged head."""
    wa, wb = Path(a["worktree"]), Path(b["worktree"])
    main = sh("git", "rev-parse", "HEAD", cwd=repo)
    a_tip = commit(wa, "a.txt", "a\n", "A")
    remote(repo, a["branch"], a_tip)
    git_at(wb, "rebase", "-q", a_tip)
    return main, a_tip, commit(wb, "b.txt", "b\n", "B")


def _forget_the_carry(repo: Path) -> None:
    log = changes(repo) / "4-batch" / "events.jsonl"
    kept = [ln for ln in log.read_text(encoding="utf-8").splitlines() if '"carry"' not in ln]
    log.write_text("\n".join(kept) + "\n", encoding="utf-8", newline="\n")


@pytest.mark.parametrize("proved_by", ["ship", "handback"])
@pytest.mark.parametrize("case", ["A moved on", "A merged by a rebase merge"])
def test_a_clean_restack_carries_when_the_judged_base_is_below_the_cr_below(
    stack3: World,  # noqa: F811
    case: str,
    proved_by: str,
) -> None:
    repo, chantier, (a, b, c) = stack3
    wa, wb = Path(a["worktree"]), Path(b["worktree"])
    main, a_tip, judged = _started_on_a(repo, a, b)
    judge(repo, b, judged, main)
    if case == "A moved on":
        new_base = commit(wa, "a2.txt", "a2\n", "A again")
        remote(repo, a["branch"], new_base)
        git_at(wb, "rebase", "-q", new_base)
        onto = a["branch"]
    else:  # A's commit cherry-picked onto main: origin/main moved, A recorded merged
        git_at(wa, "branch", "mainline", main)
        git_at(wa, "switch", "-q", "mainline")
        commit(wa, "m.txt", "m\n", "main moved")  # a new parent: the copy never equals A's tip
        git_at(wa, "cherry-pick", a_tip)
        new_base = sh("git", "rev-parse", "HEAD", cwd=wa)
        git_at(wa, "switch", "-q", a["branch"])
        remote(repo, "main", new_base)
        data = record(repo)
        data["crs"][0]["status"] = "merged"
        write_record(repo, data)
        git_at(wb, "rebase", "-q", "--onto", new_base, a_tip)
        onto = "main"
    carried, off = ship_off(chantier, b)
    assert not off, off
    (carry,) = events(repo, "carry")
    assert carry["base"] == new_base and carry["gate_from"] == carry["verdict_from"] == judged
    want = f"carried: long gate and verdict from {judged[:7]} (clean rebase onto "
    assert len(carried) == 1 and carried[0].startswith(want) and onto in carried[0], carried
    # A moved on: its new commit came below B and no run is over it, CR-103's top run covers it
    keys = [a["id"]] if case == "A moved on" else None  # a merged CR is crossed no more
    assert carry.get("gate_across") == keys
    remote(repo, b["branch"], sh("git", "rev-parse", "HEAD", cwd=wb))  # pushed
    if proved_by == "handback":
        _forget_the_carry(repo)  # the hand-back proves the same carry itself
    code, out, err = chantier("handback", b["id"], "ready", PR)
    assert code == 0, err
    (handed,) = events(repo, "handback")
    assert handed["gate_from"] == judged and handed.get("gate_across") == keys
    tail = f"; {a['id']} below since {judged[:7]} ({c['id']}'s run covers it) {PR}"
    assert any(tail in ln for ln in out) is (keys is not None), out
    assert any("below since" in ln for ln in out) is (keys is not None), out


@pytest.mark.parametrize("case", ["pushed", "local only", "three CRs"])
def test_a_clean_rebase_onto_the_crs_below_carries_with_no_stack_mark_and_the_pr_on_main(
    stack3: World,  # noqa: F811
    case: str,
) -> None:
    repo, chantier, (a, b, c) = stack3
    wa, wb, wc = Path(a["worktree"]), Path(b["worktree"]), Path(c["worktree"])
    main = sh("git", "rev-parse", "HEAD", cwd=repo)
    a_tip = commit(wa, "a.txt", "a\n", "A")
    remote(repo, a["branch"], a_tip)
    upper, wu, below = (c, wc, b) if case == "three CRs" else (b, wb, a)
    if case == "three CRs":
        git_at(wb, "rebase", "-q", a_tip)
        below_tip = commit(wb, "b.txt", "b\n", "B")
        remote(repo, b["branch"], below_tip)
    else:
        below_tip = a_tip
    judged = commit(wu, "u.txt", "u\n", "U")
    judge(repo, upper, judged, main)
    if case == "local only":
        git_at(wa, "commit", "--amend", "-qm", "A, reworded")
        below_tip = sh("git", "rev-parse", "HEAD", cwd=wa)  # the remote ref keeps the old tip
    git_at(wu, "rebase", "-q", below_tip)
    carried, off = ship_off(chantier, upper)
    new = sh("git", "rev-parse", "HEAD", cwd=wu)
    (carry,) = events(repo, "carry")
    assert carry["gate_from"] == carry["verdict_from"] == judged and carry["base"] == below_tip
    assert carry["head"] == new and not off
    since = f"below since {judged[:7]}"
    tail, keys = {
        # CR-101's push came below CR-102: the top's run covers it
        "pushed": (f"; {a['id']} {since} ({c['id']}'s run covers it)", [a["id"]]),
        "local only": ("", None),  # nothing git knows as pushed came below
        # CR-103 is the top: both pushed tips below it are not run over
        "three CRs": (f"; run owed at {new[:7]}: {a['id']}, {b['id']} {since}", [a["id"], b["id"]]),
    }[case]
    want = f"carried: long gate and verdict from {judged[:7]} (clean rebase onto {below['branch']})"
    assert carried == [want + tail]
    assert carry.get("gate_across") == keys and "gate_across_unread" not in carry
    # the Driver's facts box: open for the top that owes the run, ticked for the others
    passed = f"carried from {judged[:7]}"
    ticked = f"  [x] long gate passed {passed} (clean rebase onto {below['branch']})"
    box = {
        "pushed": f"{ticked}, across {a['id']}",
        "local only": ticked,
        "three CRs": f"  [ ] long gate passed ({passed}; run owed across {a['id']}, {b['id']})",
    }[case]
    assert box in chantier("handoff", upper["id"])[1]


def test_a_carry_over_an_inserted_cr_whose_tip_cannot_be_read_says_so(
    stack: World,  # noqa: F811
) -> None:
    repo, chantier, (a, b) = stack
    wa, wb = Path(a["worktree"]), Path(b["worktree"])
    main = sh("git", "rev-parse", "HEAD", cwd=repo)
    a_tip = commit(wa, "a.txt", "a\n", "A")
    judge(repo, b, commit(wb, "b.txt", "b\n", "B"), main)
    data = record(repo)
    data["crs"][0]["pr"] = "https://github.com/acme/demo/pull/6"  # pushed, no remote ref here
    write_record(repo, data)
    git_at(wb, "rebase", "-q", a_tip)
    remote(repo, "main", a_tip)
    code, out, err = chantier("ship", b["id"], PR)
    assert code == 0, err
    (carry,) = events(repo, "carry")
    unread = f"origin/{a['branch']} cannot be read"
    assert carry["gate_across_unread"] == unread and "gate_across" not in carry
    (line,) = [ln for ln in out if ln.startswith("carried:")]
    head = sh("git", "rev-parse", "HEAD", cwd=wb)[:7]
    assert line.endswith(f"; what it crossed could not be read: {unread}; run owed at {head}"), line


def test_a_carry_from_a_head_git_no_longer_holds_says_what_it_crossed_could_not_be_read(
    stack: World,  # noqa: F811
) -> None:
    repo, chantier, (a, b) = stack
    wa, wb = Path(a["worktree"]), Path(b["worktree"])
    main = sh("git", "rev-parse", "HEAD", cwd=repo)
    judged = commit(wb, "b.txt", "b\n", "B")
    judge(repo, b, judged, main)
    gone = "d" * 40  # the head the run happened at, pruned since: an earlier carry still names it
    old = {"t": "t", "actor": "driver", "cr": b["id"], "kind": "carry", "head": judged}
    with (changes(repo) / "4-batch" / "events.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(old | {"base": main, "gate_from": gone}) + "\n")
    a_tip = commit(wa, "a.txt", "a\n", "A")
    remote(repo, a["branch"], a_tip)
    git_at(wb, "rebase", "-q", a_tip)
    (line,), off = ship_off(chantier, b)
    assert not off, off
    carry = events(repo, "carry")[-1]
    unread = f"{gone[:7]} cannot be read"
    assert (carry["gate_from"], carry["gate_across_unread"]) == (gone, unread)
    assert "gate_across" not in carry
    head = sh("git", "rev-parse", "HEAD", cwd=wb)[:7]
    assert f"; what it crossed could not be read: {unread}; run owed at {head}" in line, line


A_HEAD = "a" * 40
B_HEAD = "b" * 40
OLD = "c" * 40


@pytest.mark.parametrize(("second", "stands"), [(A_HEAD, True), (B_HEAD, False)])
def test_a_second_conflict_ship_at_the_same_head_voids_nothing_more(
    monkeypatch: pytest.MonkeyPatch, second: str, stands: bool
) -> None:
    def ev(kind: str, head: str, **kw: Any) -> EventRecord:
        return EventRecord(
            t="2026-12-02T10:00:00Z", actor="driver", kind=kind, cr="CR-1", head=head, **kw
        )

    monkeypatch.setattr(
        driver_checks, "_carry_why", lambda r, b, c, j, w: (j.origin, "") if j else ("", "")
    )
    before = [
        ev("ship", A_HEAD, conflict=True),
        ev("verdict", A_HEAD, result="VERIFIED"),
        ev("carry", A_HEAD, verdict_from=OLD),
    ]
    after = [*before, ev("ship", second, conflict=True)]
    seen = [
        (
            judged_verdict(e),
            carry_at(e, A_HEAD, "verdict_from"),
            driver_checks._verdict_missing(None, None, CrEntry(id="CR-1", head=h), e),  # type: ignore[arg-type]
        )
        for e, h in ((before, A_HEAD), (after, second))
    ]
    assert seen[0][0] is not None and seen[0][1] is not None and seen[0][2][0] == ""
    if stands:
        assert seen[1] == seen[0]
    else:
        assert seen[1][0] is None and seen[1][1] is None
        assert "does not carry" in seen[1][2][0]
