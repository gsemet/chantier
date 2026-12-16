"""The forge reader's read of a listening project's issues (`forge/issue_comments.py`): the argv of
its
two REST reads, which comments make a line and in what order, and what a failed read leaves.

`gh` is a stand-in at the connectors' one spawn point; no test reaches a forge."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import Chantier, sh

from chantier.connectors import run as run_mod
from chantier.core import clock
from chantier.core.repo import Repo
from chantier.forge import issue_comments, journal, listening, state
from chantier.forge.cycle import ForgeReader

ON = "2026-12-01T10:00:00Z"
NOW = "2026-12-05T00:00:00Z"
KEPT = 2  # the comments of the first test that make a line
URL = "https://github.com/acme/demo"
LABELLED = f"repos/acme/demo/issues?labels=chantier&state=all&since={ON}&per_page=100"
OWNER = "issues:\n  owner: Owner\n"


def comment(
    n: int,
    body: str = "/chantier please",
    author: str = "owner",
    at: str = "2026-12-02T10:00:00Z",
    updated: str | None = None,
) -> dict[str, Any]:
    return {
        "id": n,
        "html_url": f"{URL}/issues/7#issuecomment-{n}",
        "user": {"login": author},
        "created_at": at,
        "updated_at": updated or at,
        "body": body,
    }


class Gh:
    """`gh api`: the labelled issues (`found`), each one's comments, or a failure."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.found: list[dict[str, Any]] = []
        self.comments: dict[int, list[dict[str, Any]]] = {}
        self.calls: list[list[str]] = []
        self.failure = ""
        monkeypatch.setattr(run_mod, "shutil", SimpleNamespace(which=lambda p: p))
        monkeypatch.setattr(
            run_mod,
            "subprocess",
            SimpleNamespace(run=self.run, TimeoutExpired=subprocess.TimeoutExpired),
        )

    def run(self, argv: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv[1:])
        if self.failure:
            return subprocess.CompletedProcess(argv, 1, "", self.failure)
        path = argv[-1]
        if "/issues?" in path:
            answer = self.found
        else:
            answer = self.comments.get(int(path.split("/issues/")[1].split("/")[0]), [])
        return subprocess.CompletedProcess(argv, 0, json.dumps(answer), "")


@pytest.fixture
def gh(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Gh:
    """A listening project on GitHub whose owner is `Owner`, and no batch."""
    sh("git", "remote", "set-url", "origin", "git@github.com:acme/demo.git", cwd=repo)
    (repo / "chantier.yaml").write_text(OWNER, encoding="utf-8")
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(NOW)
    listening.write(Repo.find(), listening.Listening(True, ON, ON))
    return Gh(monkeypatch)


def lines(repo: Repo) -> list[dict[str, Any]]:
    return journal.read(repo.store, repo.changes)[0]


def read_at(repo: Repo) -> str:
    record, _ = listening.read(repo)
    assert record is not None
    return record.read_at


def hub_error(repo: Repo) -> str | None:
    projects = state.read(repo.git_dir)[state.FORGE]["projects"]
    return next((p.get("issues_error") for p in projects.values()), None)


def test_only_the_owners_new_unedited_chantier_comments_make_a_line_oldest_first(
    repo: Path, gh: Gh
) -> None:
    cr = repo / ".agents" / "changes" / "1-inbox" / "001-from-the-issue"
    cr.mkdir(parents=True)
    (cr / "01-intent.md").write_text(f"issue: {URL}/issues/7\n", encoding="utf-8")
    gh.found = [{"number": 7}, {"number": 8}, {"number": 9, "pull_request": {}}]
    gh.comments = {
        7: [
            comment(1, "/chantier\nrank it " + "x" * 400, at="2026-12-03T10:00:00Z"),
            comment(2, author="stranger"),
            comment(3, updated="2026-12-02T11:00:00Z"),
            comment(4, "<!-- chantier -->\n/chantier done"),
            comment(5, "/chantierx"),
            comment(6, "see /chantier"),
            comment(7, at="2026-11-30T10:00:00Z"),
        ],
        8: [comment(8, "  /chantier: go", at="2026-12-02T09:00:00Z")],
        9: [comment(9)],
    }
    found = Repo.find()
    reader = ForgeReader(found)
    reader.cycle(0.0)
    got = lines(found)
    assert gh.calls[0] == ["api", "--paginate", LABELLED]
    assert gh.calls[1:] == [
        ["api", "--paginate", f"repos/acme/demo/issues/{n}/comments?since={ON}&per_page=100"]
        for n in (7, 8)
    ]
    assert [(e["number"], e["comment"].rsplit("-", 1)[1]) for e in got] == [(8, "8"), (7, "1")]
    assert [e["audience"] for e in got] == [["project"], ["project"]]
    assert [e["folders"] for e in got] == [[], ["1-inbox/001-from-the-issue"]]
    assert (
        got[1]["text"].startswith("/chantier rank it x")
        and len(got[1]["text"]) == issue_comments.TEXT_CHARS
    )
    assert got[1]["issue"] == f"{URL}/issues/7" and got[1]["repository"] == "acme/demo"
    assert read_at(found) == NOW and hub_error(found) is None
    calls = len(gh.calls)
    reader.cycle(60.0)  # within `issues.every`: no read
    assert len(gh.calls) == calls
    listening.write(found, listening.Listening(True, ON, ON))
    reader.cycle(1800.0)  # the same answer again: no second line
    assert len(gh.calls) == 2 * calls and len(lines(found)) == KEPT


@pytest.mark.parametrize(
    ("case", "error"),
    [
        ("forge", "gh api repos/acme/demo/issues: HTTP 502"),
        ("owner", "set issues.owner in chantier.yaml (help issues)"),
        ("origin", "only GitHub issues are read; origin is git@gitlab.example.com:acme/demo.git"),
        ("off", None),
    ],
)
def test_what_is_not_read_leaves_read_at_and_names_why(
    repo: Path, gh: Gh, case: str, error: str | None
) -> None:
    found = Repo.find()
    if case == "forge":
        gh.failure = "HTTP 502\n"
    elif case == "owner":
        (repo / "chantier.yaml").write_text("issues:\n  every: 1h\n", encoding="utf-8")
    elif case == "origin":
        sh("git", "remote", "set-url", "origin", "git@gitlab.example.com:acme/demo.git", cwd=repo)
    else:
        listening.write(found, listening.Listening(False, ON, ON))
    ForgeReader(found).cycle(0.0)
    assert read_at(found) == ON and lines(found) == []
    assert hub_error(found) == error
    assert len(gh.calls) == (1 if case == "forge" else 0)


def test_the_line_says_who_wrote_what_where_and_for_whom(
    repo: Path, gh: Gh, chantier: Chantier
) -> None:
    gh.found = [{"number": 7}]
    gh.comments = {7: [comment(1)]}
    found = Repo.find()
    ForgeReader(found).cycle(0.0)
    assert journal.event_text(lines(found)[0]) == (
        f'/chantier comment by owner on {URL}/issues/7 (no CR yet): "/chantier please"; '
        "for the Chief of Staff: help issues"
    )
    assert issue_comments.audience(found, f"{URL}/issues/7") == ["project"]
