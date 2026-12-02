"""A clean restack carries the pass and the verdict even when the gate recorded a base below the
CR below (the judged commits then hold that CR's own): in-process on a prepared repository. A
second `ship --conflict` at the same head voids nothing more (CR-558), on the events alone."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import record, write_record
from conftest import Chantier, sh
from test_carry_ship import (  # noqa: F401  (stack3 is a fixture)
    PR,
    events,
    judge,
    remote,
    ship_off,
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


@pytest.mark.parametrize("case", ["A moved on", "A merged by a rebase merge"])
def test_a_clean_restack_carries_when_the_judged_base_is_below_the_cr_below(
    stack3: World,  # noqa: F811
    case: str,
) -> None:
    repo, chantier, (a, b, _) = stack3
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
    remote(repo, b["branch"], sh("git", "rev-parse", "HEAD", cwd=wb))  # pushed
    code, _, err = chantier("handback", b["id"], "ready", PR)
    assert code == 0, err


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
