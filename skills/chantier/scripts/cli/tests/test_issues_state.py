"""What a listened issue shows of its CR: from the CR's folder and the batch records, `issues
sync`, and the reminder line.

`issues.json` is the project's own."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from batch_helpers import changes, write_record
from conftest import Chantier
from test_issues_griller import URL, enter, folder, held, listened, refused, said

from chantier.core.repo import Repo
from chantier.forge import issue_claims, listening
from chantier.lifecycle import issue_sync

__all__ = ["listened"]  # the fixture, shared
NOW = "2026-12-05T00:00:00Z"

PR = "https://github.com/acme/demo/pull/9"


@pytest.mark.parametrize(
    ("rel", "state", "label"),
    [
        ("1-inbox/x", "inbox", None),
        ("2-backlog/P1/x", "backlog", "P1"),
        ("3-ready/x", "waiting", "P2"),
        ("4-batch/2-actives/x", "batch", "P2"),
        ("5-archives/2026-12/x", "delivered", "P2"),
        ("6-trash/x", "dropped", None),
    ],
)
def test_what_an_issue_shows_follows_its_cr_s_place(
    repo: Path, listened: Repo, rel: str, state: str, label: str | None
) -> None:
    here = folder(repo, rel)
    (here / "delivery.md").write_text(f"# Delivery\n\n- PR: {PR}\n", encoding="utf-8")
    entry = {"cr": rel, "synced": {"state": "backlog", "label": "P2", "pr": None}}
    assert issue_sync.wanted(listened, entry) == (state, label, PR)


@pytest.mark.parametrize(
    ("rel", "says", "shows"),
    [
        ("4-batch/2-actives/x", {"status": "working"}, ("batch", "P2")),
        ("4-batch/3-done/x", {"status": "merged"}, ("delivered", "P2")),
        ("4-batch/3-done/x", {"status": "done"}, ("delivered", "P2")),
        ("4-batch/3-done/x", {"status": "working", "abandoned": "stop"}, ("dropped", None)),
        ("5-archives/2026-12/x", {"result": "merged"}, ("delivered", "P2")),
        ("5-archives/2026-12/x", {"result": "abandoned"}, ("dropped", None)),
    ],
)
def test_a_batch_record_says_how_its_cr_ended_and_names_its_pr(
    repo: Path, listened: Repo, rel: str, says: dict[str, str], shows: tuple[str, str | None]
) -> None:
    folder(repo, rel)
    if rel.startswith("5-archives"):
        kept = changes(repo) / "5-archives" / "batches"
        kept.mkdir(parents=True)
        data = {"crs": [{"archive": rel, "pr": PR, **says}]}
        (kept / "batch-01.json").write_text(json.dumps(data), encoding="utf-8")
    else:
        (changes(repo) / "4-batch").mkdir(parents=True, exist_ok=True)
        entry = {"id": "CR-1", "path": rel, "pr": PR, **says}
        write_record(repo, {"id": "batch-01", "status": "running", "crs": [entry]})
    held = {"cr": rel, "synced": {"state": "backlog", "label": "P2", "pr": None}}
    assert issue_sync.wanted(listened, held) == (*shows, PR)


def reminded(chantier: Chantier, *command: object) -> list[str]:
    """The reminder lines of `next`, or of the command given."""
    code, out, err = chantier(*(command or ("next",)))
    assert code == 0, err
    return [line for line in out if line.startswith("issue: ")]


@pytest.mark.parametrize("command", [("status",), ("status", "--since", 0)])
def test_status_reminds_of_an_issue_behind_its_cr_while_listening(
    repo: Path, chantier: Chantier, listened: Repo, command: tuple[object, ...]
) -> None:
    folder(repo, "2-backlog/P2/x")
    (changes(repo) / "4-batch").mkdir(parents=True, exist_ok=True)
    write_record(repo, {"id": "batch-01", "status": "running", "crs": []})
    enter(listened, cr="2-backlog/P2/x")
    [line] = reminded(chantier, *command)
    assert line.startswith("issue: #42 (2-backlog/P2/x) shows nothing, now backlog, P2")
    enter(listened, synced={"state": "backlog", "label": "P2", "pr": None})
    assert reminded(chantier, *command) == []
    enter(listened, synced=None)
    listening.write(listened, listening.Listening(False, NOW, NOW))
    assert reminded(chantier, *command) == []


def test_an_issue_that_cannot_be_read_hides_no_other_reminder(
    repo: Path, chantier: Chantier, listened: Repo
) -> None:
    folder(repo, "2-backlog/P2/x")
    enter(listened, "1", cr="/outside/the/planning/folder")
    enter(listened, cr="2-backlog/P2/x")
    broken, line = reminded(chantier)
    assert broken.startswith("issue: #1 reminder not read: path must be inside")
    assert line.startswith("issue: #42 (2-backlog/P2/x) shows nothing, now backlog, P2")


def test_sync_prints_the_commands_records_them_and_reminds_when_the_cr_moves(
    repo: Path, chantier: Chantier, listened: Repo
) -> None:
    here = folder(repo, "2-backlog/P2/x")
    assert issue_claims.entry(listened, "42") is None  # never assigned: `sync` makes the entry
    out = said(chantier, "sync", str(here))
    assert "gh issue edit 42 --repo acme/demo --add-label P2" in out
    body = here / "work" / "issue-state.md"
    assert any(line.startswith("gh issue comment 42 --repo acme/demo --body-file") for line in out)
    text = body.read_bytes()
    assert not text.startswith(b"\xef\xbb\xbf")
    lines = text.decode("utf-8").splitlines()
    assert lines[:2] == ["<!-- chantier -->", "<!-- chantier state -->"]
    assert lines[2] == "State: backlog. Priority: P2" and lines[-1].startswith("— chantier")
    assert "$" not in "".join(lines) and "2-backlog" not in "".join(lines)
    assert "give the state comment's link" in refused(chantier, "sync", str(here), "--posted")
    for bad in (
        URL,
        f"{PR}#issuecomment-5",
        f"{URL}0#issuecomment-5",
        "https://github.com/acme/other/issues/42#issuecomment-5",
    ):
        text_of = refused(chantier, "sync", str(here), "--posted", bad)
        assert "not a comment's link of #42 on acme/demo" in text_of
    posted = f"{URL}#issuecomment-5"
    assert said(chantier, "sync", str(here), "--posted", posted) == []
    assert held(listened)["synced"] == {"state": "backlog", "label": "P2", "pr": None}
    assert reminded(chantier) == []

    trash = repo / ".agents" / "changes" / "6-trash"
    trash.mkdir(parents=True, exist_ok=True)
    here.rename(trash / "x")
    [line] = reminded(chantier)
    assert line.startswith("issue: #42 (6-trash/x) shows backlog, P2, now dropped")
    assert line.endswith("chantier issues sync 6-trash/x")
    out = said(chantier, "sync", str(trash / "x"))
    assert "gh issue edit 42 --repo acme/demo --remove-label P2" in out
    assert any(
        line.startswith("gh api -X PATCH repos/acme/demo/issues/comments/5 -F") for line in out
    )
    listening.write(listened, listening.Listening(False, NOW, NOW))
    assert reminded(chantier) == []
    assert "the listening is off" in refused(chantier, "sync", str(trash / "x"))
