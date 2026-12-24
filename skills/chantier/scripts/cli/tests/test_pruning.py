"""A pruning CR (`kind: pruning` in its specification): how it joins, which Driver `take` names,
how it hands back with no PR and what `judge` names, where it stands in a stack, and what
`validate` says of its lines."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import FROM_AGENTS_MD, host, prepared, record
from conftest import Chantier
from test_driver_prompt import brief_of
from test_no_pr_readers import FOUND, batch, entry
from test_place_base import REPO

from chantier.board.crs import _open_after as board_open_after
from chantier.board.crs import base_of
from chantier.core import no_pr
from chantier.core.no_pr_record import NoPr
from chantier.core.repo import Repo
from chantier.stacks import _open_after, chain, stack_base, start_base
from chantier.status.judge_words import _study_part, findings_ask

REPORT = "x/1-slug/04-pruning-report.md"
JOINED = (
    "refused: {cr} is a pruning (kind: pruning in its specification); it cannot join as a {kind}"
)


def pruning(repo: Path, chantier: Chantier, title: str, extra: str = "") -> Path:
    folder = prepared(repo, chantier, title)
    spec = f"# {title}\n\nkind: pruning\n{extra}\nPrune it.\n"
    (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
    return folder


def test_a_pruning_cr_joins_as_pruning_and_its_driver_is_the_pruning_driver(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    first = pruning(repo, chantier, "Prune it")
    code, _, err = chantier("open", first, prepared(repo, chantier, "Change it"), *FROM_AGENTS_MD)
    assert code == 0, err
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    assert [c["kind"] for c in record(repo)["crs"]] == ["pruning", "change"]
    later = pruning(repo, chantier, "Later")
    code, _, err = chantier("order", "add", "--note", later)
    assert code == 0, err
    assert record(repo)["crs"][-1]["kind"] == "pruning"
    other = pruning(repo, chantier, "Never a release")
    code, _, err = chantier("order", "add", "--note", other, "--release")
    assert code != 0 and JOINED.format(cr="CR-104", kind="release") in err, err
    code, out, err = chantier("take", "CR-101", "--epoch", 1)
    assert code == 0, err
    assert " brief pruning-driver CR-101 --lease " in "\n".join(out)
    short, facts = brief_of(chantier, out)
    assert short[0].startswith('chantier pruning-driver for CR-101 "Prune it" of batch ')
    workers = next(ln for ln in facts if ln.startswith("workers: "))
    assert "verifier" in workers and any(ln.startswith("Team: ") for ln in facts)
    code, out, err = chantier("handback", "CR-101", "ready", "04-pruning-report.md", "--no-pr")
    assert code == 0, err
    assert "CR-101 findings ready" in "\n".join(out) and "verdict" in "\n".join(out)
    code, out, err = chantier("judge", "CR-101", "--epoch", 1)
    assert code == 0, err
    asked = next(ln for ln in out if ln.startswith("ask: "))
    assert "a pruning campaign; its report: " in asked and "04-pruning-report.md;" in asked


def test_judge_names_the_pruning_report_in_the_merge_ask_and_the_no_pr_ask(tmp_path: Path) -> None:
    repo = Repo(tmp_path, tmp_path / ".git", {})
    c = entry("CR-1", "ready", kind="pruning", pr="https://example.com/pr/1")
    part = _study_part(repo, c)
    assert part.startswith("a pruning campaign; its report: ") and part.endswith(f"{REPORT};")
    back = entry("CR-1", "ready", kind="pruning", no_pr=NoPr(**{**FOUND, "warnings": []}))
    ask = findings_ask(repo, batch("parallel", back), back)
    assert f"{REPORT}; verdict: " in ask and "a pruning campaign; its report: " in ask
    assert not no_pr.is_study(c) and no_pr.is_pruning(c)


@pytest.mark.parametrize("status", ["working", "ready", "merged"])
def test_a_pruning_cr_stands_in_no_stack_and_its_base_is_the_default_branch(status: str) -> None:
    fields: dict[str, Any] = {"branch": "b1", "pr": "https://example.com/pr/1"}
    c = entry("CR-1", status, kind="pruning", **fields)
    above = entry("CR-2", "ready", after=["CR-1"], pr="https://example.com/pr/2", branch="b2")
    d = batch("stack", c, above)
    assert [x.id for x in chain(d)] == ["CR-2"]
    waits = ["CR-1"] if status != "merged" else []
    assert [x.id for x in _open_after(d, above)] == waits
    assert [x.id for x in board_open_after(d, above)] == waits
    series = d.model_copy(update={"mode": "series"})
    for x in (c, above):
        assert base_of(d, x, REPO)["on"] == base_of(series, x, REPO)["on"] == "main"
        assert stack_base(d, x, REPO) == start_base(series, x, REPO) == "main"


def test_validate_names_both_kinds_and_a_pr_line_beside_a_pruning_kind(
    repo: Path, chantier: Chantier
) -> None:
    both = prepared(repo, chantier, "Both kinds")
    (both / "03-change-spec.md").write_text(
        "# Both kinds\n\nkind: pruning\nkind: study\n\nX.\n", encoding="utf-8"
    )
    stray = pruning(repo, chantier, "Stray line", "pr: yes\n")
    code, out, err = chantier("validate")
    assert code == 0, err
    said = [ln for ln in out if both.name in ln and "`kind: pruning` and `kind: study`" in ln]
    assert len(said) == 1, out
    said = [ln for ln in out if stray.name in ln and "`pr: yes` has no effect with a" in ln]
    assert len(said) == 1 and "kind: pruning" in said[0], out
