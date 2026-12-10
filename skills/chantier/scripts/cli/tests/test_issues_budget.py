"""An issue Griller's spend against `issues.budget`: every recorded session priced by its own
id, the 80 % warning once per limit, the stop at 100 % or on a spend not read, and the user's
yes, recorded once."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from conftest import Chantier
from cost_world import call_usd, msg, slug
from t3_world import write_store
from test_cost_copilot import FAKE_USAGE, call, command
from test_issues_griller import NOW, SESSION, be, configure, enter, held, listened, said

from chantier.core.repo import Repo

__all__ = ["listened"]  # the fixture, shared
WARNED = 1.3  # a budget whose 80 % the sessions have passed
BOTH = 2  # the yeses

# a Claude session (two calls and its subagent's one), a T3 Code thread (three), Copilot ($1)
TOTAL = 5 * call_usd(300) + call_usd(900) + 1.0


def sessions(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    projects, data = tmp_path / "claude-projects", tmp_path / "t3"
    here = projects / slug(repo)
    subagents = here / "uuid-claude" / "subagents"
    subagents.mkdir(parents=True)
    (here / "uuid-claude.jsonl").write_text(msg("a", 300) + msg("b", 300), encoding="utf-8")
    (subagents / "agent-x.jsonl").write_text(msg("s", 900), encoding="utf-8")
    meta = json.dumps({"agentType": "general-purpose"})
    (subagents / "agent-x.meta.json").write_text(meta, encoding="utf-8")
    calls = "".join(msg(f"t{i}", 300) for i in range(3))
    (here / "uuid-t3.jsonl").write_text(calls, encoding="utf-8")
    write_store(data, [("mcp:thread-g", "claudeAgent", "uuid-t3")], [])
    records = tmp_path / "usage.jsonl"
    records.write_text(json.dumps(call(None, 1.0)) + "\n", encoding="utf-8")
    env = {
        "CHANTIER_CLAUDE_PROJECTS": str(projects),
        "CHANTIER_T3CODE_DATA": str(data),
        "COPILOT_HOME": str(tmp_path / "copilot-home"),
        "CHANTIER_SESSION_USAGE": command(sys.executable, str(FAKE_USAGE)),
        "FAKE_USAGE_RECORDS": str(records),
        "FAKE_USAGE_SESSION": "uuid-copilot",
        "FAKE_USAGE_EXIT": "0",
        "FAKE_USAGE_ERROR": " ",
        "UV_INDEX": "https://example.invalid/simple",
        "FAKE_EXPECT_UV_INDEX": "https://example.invalid/simple",
    }
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    ids = {"claude": "uuid-claude", "t3code": "mcp:thread-g", "copilot": "uuid-copilot"}
    return [{"host": h, "key": h, "id": i} for h, i in ids.items()]


def test_the_budget_counts_every_session_warns_once_and_stops_at_its_limit(
    repo: Path,
    chantier: Chantier,
    listened: Repo,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enter(listened, session=SESSION, last_at=NOW, sessions=sessions(repo, tmp_path, monkeypatch))
    assert 0.8 * WARNED <= TOTAL < WARNED
    configure(repo, WARNED)
    spent = f"issues: #42 spent ${TOTAL:.2f} of ${WARNED} (the issue Griller's sessions only)"
    out = said(chantier, "budget", "42")
    assert out[0] == spent and "budget-80 (help issues)" in out[1]
    assert said(chantier, "budget", "42") == [spent]  # once per limit
    configure(repo, 5)
    assert len(said(chantier, "budget", "42")) == 1
    assert "nothing recorded" in said(chantier, "budget", "42", "--raise")[0]
    configure(repo, 1)
    stop = said(chantier, "budget", "42")[1]
    assert stop.startswith("next: post the blocked comment once") and "budget-limit" in stop
    out = said(chantier, "budget", "42", "--raise")  # the claiming session's own yes
    assert out[0] == "issues: #42 limit raised to $2"
    assert "#42 raised, then answer" in out[1] and held(listened)["raised"] == 1
    assert "nothing recorded" in said(chantier, "budget", "42", "--raise")[0]
    assert held(listened)["raised"] == 1
    configure(repo, 0.5)
    be(monkeypatch, "sess-chief")  # the Chief of Staff's yes
    out = said(chantier, "budget", "42", "--raise")
    assert "[chief-of-staff→issue-griller] #42 go on" in out[1] and held(listened)["raised"] == BOTH


@pytest.mark.parametrize("claiming", [SESSION, None])  # None: released, or `assign --over`
def test_a_session_whose_spend_is_not_read_stops_until_one_yes(
    repo: Path, chantier: Chantier, listened: Repo, claiming: str | None
) -> None:
    lost = {"host": "claude", "key": SESSION, "id": "uuid-gone"}
    enter(listened, session=claiming, last_at=NOW, sessions=[lost])
    out = said(chantier, "budget", "42")
    assert out[0].startswith("issues: #42 spend not read:") and "uuid-gone" not in "\n".join(out)
    assert "spend-unread" in out[1] and "$0.00" not in "\n".join(out)
    said(chantier, "budget", "42", "--raise")
    assert held(listened)["unread_yes"] == SESSION
    assert len(said(chantier, "budget", "42")) == 1  # the yes holds for this Griller session
    assert "nothing recorded" in said(chantier, "budget", "42", "--raise")[0]
    assert held(listened)["raised"] == 1
    later = {**lost, "key": "sess-later"}  # a new Griller session asks again
    enter(listened, session=later["key"], sessions=[lost, later])
    assert "spend-unread" in said(chantier, "budget", "42")[1]


@pytest.mark.parametrize("wrong", [0, "plenty"])
def test_a_budget_that_is_not_a_positive_number_is_named_and_keeps_the_shipped_one(
    repo: Path, chantier: Chantier, listened: Repo, wrong: object
) -> None:
    enter(listened, session=SESSION, last_at=NOW)
    configure(repo, wrong)
    assert said(chantier, "budget", "42")[0].startswith("issues: #42 spent $0.00 of $5 ")
    _, out, err = chantier("playbook")
    warning = f'chantier.yaml:3: issues: "budget" is a number of USD above 0, found "{wrong}"'
    assert warning in "\n".join(out) + err
