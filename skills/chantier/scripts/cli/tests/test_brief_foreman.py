"""`brief foreman`: the printed prompt is the Foreman's whole start prompt, and what it needs beyond
it is in the brief file."""

from __future__ import annotations

import socket
from pathlib import Path
from types import SimpleNamespace

import pytest
from batch_helpers import (
    FROM_AGENTS_MD,
    changes,
    host,
    open_batch,
    prepared,
    write_seat,
)
from conftest import PLUGIN_ROOT, Chantier, load_script
from test_brief import _norm, _part, _run
from test_driver_prompt import PROJECT_SECTION, brief_path, prompt_of


@pytest.mark.parametrize("on", ["claude", "copilot", "t3code"])
def test_the_foremans_prompt_is_whole_as_brief_prints_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, on: str
) -> None:
    host(monkeypatch, on)
    monkeypatch.setattr(socket, "gethostname", lambda: "BattleStation")
    folder = prepared(repo, chantier, "One")
    code, opened, err = chantier("open", str(folder), *FROM_AGENTS_MD)
    assert code == 0, err
    start = (
        "start the Foreman with the output of `brief foreman --batch <b> --epoch <n>` above "
        "`=== start`, passed unchanged"
    )
    assert opened[1].endswith(start)
    monkeypatch.setenv("CHANTIER_BATCH", "batch-01")
    code, claimed, err = chantier("foreman", "set", "local_foreman_t", "--epoch", 1)
    assert code == 0, err
    assert (
        "next: read whole the brief your prompt names, if not done yet; with no such prompt (you "
        "steer in direct mode), run $CHANTIER brief foreman --batch batch-01 --epoch 1 and read "
        "its file whole"
    ) in claimed
    write_seat(repo, None)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "not-the-seat")  # the seat's id, not the caller's
    out = _run(chantier, "foreman", None, None)
    path = brief_path(out)
    project = f"{repo.name[:1].upper()}{repo.name[1:]}"
    first = "chantier Foreman n°1 of batch batch-01, for the Chief of Staff"
    rest = [
        f"session title: [Battle] ⚙️ {project} · Foreman (Batch 01)",
        f"Read {path.as_posix()} whole, first.",
    ]
    assert prompt_of(out) == [f"{first} s-seat.", *rest]
    assert path.parts[-5:] == ("chantier", "briefs", repo.name, "batch-01", "none-foreman.md")
    kit = PLUGIN_ROOT / "evals" / "kit" / "behaviour.py"
    if kit.is_file():  # the eval audit reads the printed first line as a Foreman's
        run = SimpleNamespace(meta_type=None, first_line=prompt_of(out)[0], main=True)
        assert load_script("behaviour", kit).role_of(run) == "foreman"
    (changes(repo) / "seat.json").unlink()
    code, out, err = chantier("brief", "foreman", "--epoch", "2")
    assert code == 0, err
    assert prompt_of(out)[0] == "chantier Foreman n°2 of batch batch-01, for the Chief of Staff."
    assert "epoch: 2" in _part(_norm(path), "=== facts", "=== host rows: ")


@pytest.mark.parametrize("configured", [True, False], ids=["configured", "bare"])
def test_the_foremans_brief_file_holds_what_its_prompt_leaves_out(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, configured: bool
) -> None:
    if configured:
        (repo / "chantier.yaml").write_text(
            "hosts:\n  claude:\n    roles:\n      coder:\n        skills: [jira]\n"
            "    timing:\n      steering_wake: 60m\n      cache_ttl: 5m\n",
            encoding="utf-8",
        )
        with (repo / "AGENTS.md").open("a", encoding="utf-8") as f:
            f.write(PROJECT_SECTION)
    open_batch(repo, chantier, monkeypatch, "One")
    out = _run(chantier, "foreman", None, None)
    facts = _part(_norm(brief_path(out)), "=== facts", "=== host rows: ")
    starts = [ln.split(" ")[0] for ln in prompt_of(out)]  # none of the facts below
    assert starts == ["chantier", "session", "Read"]
    assert any(ln.startswith("CLI ($CHANTIER): ") for ln in facts)
    assert f"Repository: {repo.resolve().as_posix()}" in facts
    team = [ln for ln in facts if ln.startswith("team: ")]
    wanted = [
        "team: coder skills=jira [repository]",
        "team: review step docs-review: `docs-reviewer`, after the Inspector: every new option "
        "is documented in README.md",
        "team: review step style-review: `strict-reviewer`, after the Inspector: the house style",
    ]
    assert team == (wanted if configured else [])
    cold = [ln for ln in facts if ln.endswith("each wake starts cold")]
    assert len(cold) == configured
