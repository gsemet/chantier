"""`handback ready` refuses a hand-back with a text the cards require missing: the draft text of a
PR left a draft on another base, and `gaps:` when the body's Known gaps lists one."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batch_helpers import changes, record, write_record
from conftest import SKILL, Chantier, sh
from test_carry_ship import (  # noqa: F401  (stack is a fixture)
    PR,
    events,
    judge,
    remote,
    stack,
)
from test_gate_carry import commit, git_at

from chantier.commands import delivery, driver_checks, handback_text
from chantier.commands.crs import work
from chantier.commands.tree import Tree
from chantier.core.batch import read_batch
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, CrEntry, GateWaiver
from chantier.core.repo import Repo

DRAFT: dict[str, Any] = {"pr_draft": True, "pr_base": "b103"}
ON_MAIN: dict[str, Any] = {"pr_draft": True, "pr_base": "main"}
RELEASE: dict[str, Any] = {"kind": "release"}
SAID = f"{PR} draft on b103: waits for CR-103"
AFTER = "<details>\n<summary>Details</summary>\n\n## Test plan\n\n- [ ] CI\n\n</details>\n"


def body(under: str, heading: str = "## Known gaps") -> str:
    return f"## Summary\n\n- A change.\n\n{heading}\n\n{under}\n\n{AFTER}"


GAP = body("- No Linux run: none at hand.")
BOTH = ["draft", "gaps"]
# id: (the CR's fields, the PR body or None for no file, the hand-back text, the causes refused)
CASES: dict[str, tuple[dict[str, Any], str | bytes | None, str, list[str]]] = {
    "draft, link only": (DRAFT, None, PR, ["draft"]),
    "draft, empty what": (DRAFT, None, f"{PR} draft on b103: waits for", ["draft"]),
    "draft, `;` for what": (DRAFT, GAP, f"{PR} draft on b103: waits for ; gaps: x", ["draft"]),
    "draft, `gaps:` for what": (DRAFT, GAP, f"{PR} draft on b103: waits for gaps: x", ["draft"]),
    "draft, empty base": (DRAFT, None, f"{PR} draft on : waits for CR-103", ["draft"]),
    "gap, link only": ({}, GAP, PR, ["gaps"]),
    "gap, empty `gaps:`": ({}, GAP, f"{PR} gaps:", ["gaps"]),
    "gap, other markers": ({}, body("* one"), PR, ["gaps"]),
    "gap, plus": ({}, body("+ one"), PR, ["gaps"]),
    "gap, numbered": ({}, body("1. one"), PR, ["gaps"]),
    "gap, indented under prose": ({}, body("Left:\n  - one"), PR, ["gaps"]),
    "gap, a None with more": ({}, body("- None for the scenario: x"), PR, ["gaps"]),
    "gap, heading in capitals": ({}, body("- one", "## KNOWN GAPS"), PR, ["gaps"]),
    "gap, to the file's end": ({}, "## Known gaps\n- one\n", PR, ["gaps"]),
    "gap, not UTF-8": ({}, b"## Known gaps\n\n- \xff\n", PR, ["gaps"]),
    "gap, a fix CR": ({"kind": "fix"}, GAP, PR, ["gaps"]),
    "run 7's CR-104: both": (DRAFT, GAP, PR, BOTH),
    "complete": (DRAFT, GAP, f"{SAID}; gaps: No Linux run: none at hand.", []),
    "gaps sent, none listed": ({}, body("None"), f"{PR} gaps: one", []),
    "out of draft": ({**DRAFT, "pr_draft": False}, None, PR, []),
    "a draft on the default branch": (ON_MAIN, None, PR, []),
    "base not recorded": ({"pr_draft": True}, None, PR, []),
    "draft state not recorded": ({"pr_base": "b103"}, None, PR, []),
    "None": ({}, body("None"), PR, []),
    "None. as a bullet": ({}, body("- None.\n- None"), PR, []),
    "None, then thematic breaks": ({}, body("None\n\n* * *\n\n- - -"), PR, []),
    "comment only": ({}, body("<!-- Each thing:\n- one bullet -->"), PR, []),
    "prose only": ({}, body("The Linux run is not made."), PR, []),
    "no heading": ({}, "## Summary\n\n- A change.\n", PR, []),
    "no file": ({}, None, PR, []),
    "bullets after the next heading": ({}, body("None\n\n## Changes\n\n- one"), PR, []),
    "bullets in a one-line fold": (
        {},
        body("None\n\n<details><summary>x</summary>\n- one"),
        PR,
        [],
    ),
    "bullets after the fold": ({}, body("None\n\n</details>\n- one"), PR, []),
    "release, a draft": ({**RELEASE, **DRAFT}, GAP, PR, ["draft"]),
    "release, a gap in its body": ({**RELEASE, **DRAFT}, GAP, SAID, []),
}


@pytest.mark.parametrize("case", CASES)
def test_the_refusals_name_each_text_missing(
    case: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fields, written, text, want = CASES[case]
    if written is not None:
        data = written if isinstance(written, bytes) else written.encode("utf-8")
        (tmp_path / "pr-body.md").write_bytes(data)
    monkeypatch.setattr(handback_text, "work", lambda *_: tmp_path)
    repo: Any = SimpleNamespace(config={"default_branch": "main"})
    c = CrEntry(id="CR-104", order=4, pr=PR, **fields)
    lines = handback_text.text_missing(repo, c, text)
    assert all(x.startswith("refused: ") for x in lines), lines
    assert ["draft" if " is a draft on " in x else "gaps" for x in lines] == want, lines


WAIVER = GateWaiver(order="O-1", scope="cr", note="the user said so", follow_up="gate-on-main")


@pytest.mark.parametrize(("no_gate", "waiver"), [("a rule", None), (None, WAIVER)])
def test_no_gate_and_a_waiver_leave_the_text_refusals(
    no_gate: str | None, waiver: GateWaiver | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = Tree(Path(), "a" * 40, "", "a" * 40)
    monkeypatch.setattr(driver_checks, "tree_of", lambda *_: tree)
    monkeypatch.setattr(driver_checks, "cr_events", lambda *_: [])  # no long gate passed
    monkeypatch.setattr(driver_checks, "last_verdict", lambda *_: "VERIFIED")
    monkeypatch.setattr(handback_text, "body_text", lambda *_: GAP)
    c = CrEntry(id="CR-104", order=4, head="a" * 40, worktree=".", pr=PR, **DRAFT)
    c.gate_waiver = waiver
    repo: Any = SimpleNamespace(config={"remote": "origin", "default_branch": "main"})
    b: Any = SimpleNamespace(id="batch-1", record=BatchRecord(id="batch-1", crs=[c]))
    with pytest.raises(ChantierError) as refused:
        driver_checks.handback_refusals(repo, b, c, (PR, no_gate, False))
    lines = str(refused.value).splitlines()  # the two text lines, and none for the long gate
    assert lines == handback_text.text_missing(repo, c, PR) and len(lines) == len(BOTH), lines


@pytest.mark.parametrize(("base", "refused"), [("develop", False), ("main", True)])
def test_the_default_branch_is_the_configured_one(base: str, refused: bool) -> None:
    repo: Any = SimpleNamespace(config={"default_branch": "develop"})
    c = CrEntry(id="CR-1", order=1, kind="release", pr=PR, pr_draft=True, pr_base=base)
    assert bool(handback_text.text_missing(repo, c, PR)) is refused


def test_the_shipped_pr_template_holds_no_gap_until_a_bullet_is_added() -> None:
    card = (SKILL / "references" / "topics" / "pr-template-body.md").read_text(encoding="utf-8")
    template = re.search(r"^```markdown\n(.*?)^```$", card, re.M | re.S)
    assert template is not None and "\n## Known gaps\n" in template[1]
    assert handback_text.known_gaps(template[1]) == []
    added = template[1].replace("\n## Known gaps\n", "\n## Known gaps\n\n- One thing left.\n")
    assert handback_text.known_gaps(added) == ["One thing left."]


def test_a_refused_hand_back_writes_nothing_and_the_whole_text_is_then_accepted(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, chantier, (a, b) = stack
    wa, wb = Path(a["worktree"]), Path(b["worktree"])
    remote(repo, "main", sh("git", "rev-parse", "HEAD", cwd=repo))
    a_tip = commit(wa, "a.txt", "a\n", "A")
    remote(repo, a["branch"], a_tip)
    git_at(wb, "rebase", "-q", a_tip)
    head = commit(wb, "b.txt", "b\n", "B")
    remote(repo, b["branch"], head)
    judge(repo, b, head, a_tip)
    monkeypatch.setattr(delivery, "read_state", lambda link: (a["branch"], True, ""))
    assert chantier("ship", b["id"], PR)[0] == 0
    here = Repo.find()
    folder = work(here, read_batch(here, record(repo)["id"]).crs[1])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "pr-body.md").write_text(GAP, encoding="utf-8")
    lease = record(repo)["crs"][1]["lease"]
    code, _, err = chantier("handback", b["id"], "ready", PR)
    assert code == EXIT_PRECONDITION, err
    assert err.removeprefix("error: ").splitlines() == [
        f"refused: {PR} is a draft on {a['branch']}: the hand-back text names it: handback "
        f"{b['id']} ready {PR} draft on {a['branch']}: waits for <what>",
        'refused: work/pr-body.md\'s Known gaps is not "None": the hand-back text ends with '
        "gaps: <gap>; <gap> (each bullet's first sentence, in order)",
    ], err
    assert not events(repo, "handback")
    assert record(repo)["crs"][1]["status"] == "working"
    assert record(repo)["crs"][1]["lease"] == lease
    text = f"{PR} draft on {a['branch']}: waits for {a['id']}; gaps: No Linux run: none at hand."
    code, out, err = chantier("handback", b["id"], "ready", text)
    assert code == 0, err
    assert out[0].endswith(text) and record(repo)["crs"][1]["status"] == "ready"
    assert [e["note"] for e in events(repo, "handback")] == [text]


@pytest.mark.parametrize("case", ["no PR above", "a PR stacked on it", "a release CR"])
def test_a_no_gate_hand_back_is_recorded_and_reminds_of_the_local_run(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],  # noqa: F811
    case: str,
) -> None:
    repo, chantier, (a, b) = stack
    cr, at = (a, 0) if case == "a PR stacked on it" else (b, 1)
    wt = Path(cr["worktree"])
    remote(repo, "main", sh("git", "rev-parse", "HEAD", cwd=repo))
    head = commit(wt, "x.txt", "x\n", "X")
    remote(repo, cr["branch"], head)
    assert chantier("ship", cr["id"], PR)[0] == 0
    data = record(repo)
    if case == "a PR stacked on it":
        data["crs"][1] |= {"pr": PR, "pr_base": cr["branch"]}
    if case == "a release CR":
        data["crs"][at]["kind"] = "release"
    write_record(repo, data)
    verdict = {"t": "t", "actor": "driver", "kind": "verdict", "cr": cr["id"], "head": head}
    log = changes(repo) / "4-batch" / "events.jsonl"
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(verdict | {"result": "VERIFIED"}) + "\n")
    code, out, err = chantier("handback", cr["id"], "ready", PR, "--no-gate", "docs only")
    assert code == 0, err
    assert record(repo)["crs"][at]["status"] == "ready" and events(repo, "handback")
    owed = [ln for ln in out if ln.startswith("owed: ")]
    want = (
        f"owed: if the project's rules ask a local run, local gate {cr['id']} at {head[:7]}: "
        "not run; --no-gate (docs only) does not stand for it (help local-gate)"
    )
    assert owed == ([want] if case == "no PR above" else [])
