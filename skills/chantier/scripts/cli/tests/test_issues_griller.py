"""The issue Griller's side of `issues`: `assign`, `claim` and `release` with their refusals, whom a
comment's line is for, its watcher, and the model lists it
borrows (its spend: `test_issues_budget.py`; what its
issue shows: `test_issues_state.py`).

`issues.json` is the project's own; the three hosts' sessions are made up."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import write_seat
from conftest import Chantier, sh
from watch_fakes import FakeBoard, served

from chantier import __version__
from chantier.board.seats import SEAT_CHECK_S
from chantier.core import clock
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.forge import issue_claims, issue_comments, issues_file, journal, listening
from chantier.forge import lock as hub_lock
from chantier.forge.watch import EVENTS, Watch
from chantier.forge.watch_cmd import run
from chantier.forge.watch_reads import Rules, seat_moved
from chantier.host_rows import load_rows
from chantier.plugin_sessions import session_roles
from chantier.roles_data import load_roles, roles_file

NOW = "2026-12-05T00:00:00Z"
LATER = "2026-12-06T01:00:00Z"  # 25 h on
URL = "https://github.com/acme/demo/issues/42"
SESSION = "sess-griller"
BOTH = 2  # sessions
QUIET_BY = 600  # fake seconds by which the watcher tells what came


def configure(repo: Path, budget: object = 5) -> None:
    text = f"issues:\n  owner: someone\n  budget: {budget}\n"
    (repo / "chantier.yaml").write_text(text, encoding="utf-8")


def be(monkeypatch: pytest.MonkeyPatch, session: str, host: str = "claude") -> None:
    monkeypatch.setenv("CHANTIER_HOST", host)
    var = "T3CODE_THREAD_ID" if host == "t3code" else "CLAUDE_CODE_SESSION_ID"
    monkeypatch.setenv(var, session)


@pytest.fixture
def listened(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    """A project listening to `acme/demo`'s issues, at a fixed time."""
    sh("git", "remote", "set-url", "origin", "https://github.com/acme/demo.git", cwd=repo)
    configure(repo)
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(NOW)
    be(monkeypatch, SESSION)
    found = Repo.find()
    listening.write(found, listening.Listening(True, NOW, NOW))
    return found


def folder(repo: Path, rel: str, link: str | None = URL) -> Path:
    here = repo / ".agents" / "changes" / rel
    here.mkdir(parents=True, exist_ok=True)
    line = f"issue: {link}\n" if link else ""
    (here / "01-intent.md").write_text(f"# From the issue\n{line}\nDo it.\n", encoding="utf-8")
    return here


def enter(found: Repo, number: str = "42", **values: Any) -> None:
    def change(record: dict[str, Any] | None) -> dict[str, Any] | None:
        held = {**issue_claims.entry_of(record, number), **values}
        return issue_claims.with_entry(record, number, held)

    issues_file.update(found, change)


def held(found: Repo, number: str = "42") -> dict[str, Any]:
    entry = issue_claims.entry(found, number)
    assert entry is not None
    return entry


def refused(chantier: Chantier, *words: str) -> str:
    code, out, err = chantier("issues", *words)
    assert code != 0 and not out, out
    return err


def said(chantier: Chantier, *words: str) -> list[str]:
    code, out, err = chantier("issues", *words)
    assert code == 0, err
    return out


def test_assign_claim_and_release_hold_an_issue_for_one_session(
    repo: Path, chantier: Chantier, listened: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = str(folder(repo, "1-inbox/issue-42"))
    other = str(folder(repo, "1-inbox/plain", link=None))
    listening.write(listened, listening.Listening(False, NOW, NOW))
    assert "the listening is off (help issues)" in refused(chantier, "assign", "42", item)
    listening.write(listened, listening.Listening(True, NOW, NOW))
    assert "has no issue: line naming #42" in refused(chantier, "assign", "42", other)
    assert "#42 has no assignment" in refused(chantier, "claim", "42")
    assert issue_claims.entry(listened, "42") is None  # a refusal writes nothing
    assert said(chantier, "assign", "42", item)[0] == "issues: #42 assigned to 1-inbox/issue-42"
    assert "a Griller is starting for #42 since" in refused(chantier, "assign", "42", item)

    be(monkeypatch, "mcp:thread-g", "t3code")
    said(chantier, "claim", "42")
    mine = {"host": "t3code", "key": "mcpthread-g", "id": "mcp:thread-g"}
    assert held(listened)["sessions"] == [mine] and held(listened)["session"] == mine["key"]
    clock.fix("2026-12-05T01:00:00Z")
    said(chantier, "claim", "42")
    assert held(listened)["sessions"] == [mine]
    assert held(listened)["last_at"] == "2026-12-05T01:00:00Z"
    listening.write(listened, listening.Listening(True, NOW, LATER))  # the forge reader's own write
    assert held(listened)["session"] == mine["key"]

    be(monkeypatch, "sess-other")
    assert "is held by session mcpthread-g" in refused(chantier, "claim", "42")
    assert "is held by session mcpthread-g, not this one" in refused(chantier, "release", "42")
    text = refused(chantier, "assign", "42", item)
    assert "has its Griller (session mcpthread-g" in text and "assign --over" in text
    said(chantier, "assign", "42", item, "--over")
    assert held(listened)["session"] is None and held(listened)["sessions"] == [mine]
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert "this session has no id" in refused(chantier, "claim", "42")
    be(monkeypatch, "sess-other")
    said(chantier, "claim", "42")
    assert [s["key"] for s in held(listened)["sessions"]] == [mine["key"], "sess-other"]
    assert said(chantier, "release", "42") == ["issues: #42 released"]
    assert held(listened)["session"] is None and len(held(listened)["sessions"]) == BOTH


def test_concurrent_writes_of_issues_json_keep_each_other(listened: Repo) -> None:
    numbers = [str(n) for n in range(1, 9)]
    with ThreadPoolExecutor(len(numbers)) as pool:
        list(pool.map(lambda n: enter(listened, n, raised=int(n)), numbers))
    found = issue_claims.entries(issues_file.read(listened)[0])
    assert {n: e["raised"] for n, e in found.items()} == {n: int(n) for n in numbers}


@pytest.mark.parametrize(
    ("claimed", "locked", "at", "mine"),
    [
        (True, True, NOW, True),
        (True, True, LATER, False),
        (True, False, NOW, False),
        (False, True, NOW, False),
    ],
)
def test_a_comment_s_line_goes_to_the_griller_that_holds_and_watches_the_issue(
    listened: Repo, claimed: bool, locked: bool, at: str, mine: bool
) -> None:
    if claimed:
        enter(listened, session=SESSION, last_at=NOW)
    watching = hub_lock.WatcherLock(listened.git_dir, listened.root.name, SESSION)
    if locked:
        assert watching.acquire()
    clock.fix(at)
    try:
        want = [f"session:{SESSION}"] if mine else [journal.PROJECT]
        assert issue_comments.audience(listened, URL) == want
    finally:
        watching.release()


def comment(number: int, *audience: str) -> dict[str, Any]:
    return {
        "type": "issue-comment@1",
        "repository": "acme/demo",
        "number": number,
        "issue": f"https://github.com/acme/demo/issues/{number}",
        "comment": f"https://github.com/acme/demo/issues/{number}#issuecomment-{number}",
        "author": "someone",
        "text": "/chantier please",
        "at": NOW,
        "folders": [],
        "audience": list(audience),
    }


def griller(found: Repo, board: FakeBoard) -> Watch:
    return Watch(found, 0, __version__, Rules(stream=True), board)


def test_the_issue_griller_s_watcher_tells_only_its_comments_and_ends_with_its_claim(
    listened: Repo,
) -> None:
    enter(listened, session=SESSION, last_at=NOW)
    none = FakeBoard(listened)  # no board running: it starts none
    lines, _ = run(griller(listened, none))
    assert "no board running" in lines[-1] and none.spawned == []

    board = served(listened)
    w = griller(listened, board)
    journal.append(listened, [comment(42, f"session:{SESSION}"), comment(7, "project")], "forge")
    reason, t = None, 0
    while reason is None and t < QUIET_BY:
        reason, t = w.poll(float(t)), t + 1
    assert reason == EVENTS and board.registered == [] and board.spawned == []
    told = w.tell(float(t))
    assert "issues/42" in told[0] and not any("issues/7" in line for line in told)
    assert not any(line.startswith("state: ") for line in told)
    assert w.lines(EVENTS)[-1].startswith("watch: issue #42 still listened to:")
    w.close()


@pytest.mark.parametrize(
    ("change", "at", "line"),
    [
        ({"session": "someone-else"}, NOW, "watch: issue #42: not your claim any more: end"),
        ({}, LATER, "watch: issue #42: no /chantier comment for 24 h: chantier issues release 42"),
    ],
)
def test_the_issue_griller_s_watcher_ends_once_its_claim_is_gone_or_old(
    listened: Repo, change: dict[str, Any], at: str, line: str
) -> None:
    enter(listened, session=SESSION, last_at=NOW)
    w = griller(listened, served(listened))
    assert w.poll(0.0) is None
    enter(listened, **change)
    clock.fix(at)
    reason = w.poll(100.0)
    assert reason is not None and w.lines(reason)[-1].startswith(line)
    w.close()


@pytest.mark.parametrize("served_too", [True, False])
def test_the_issue_griller_s_watcher_never_ends_on_another_session_s_seat(
    repo: Path, listened: Repo, served_too: bool
) -> None:
    write_seat(repo, "sess-chief")
    assert seat_moved(listened, SESSION)  # what ends any other session's watcher
    enter(listened, session=SESSION, last_at=NOW)
    board = served(listened) if served_too else FakeBoard(listened)
    w = griller(listened, board)
    reason = [w.poll(t) for t in (0.0, SEAT_CHECK_S, 3 * 3600.0)][-1]
    if served_too:
        assert reason is None
    else:  # with no board it says so, never that the seat moved
        assert reason is not None and "no board running" in w.lines(reason)[-1]
    w.close()


@pytest.mark.parametrize(
    ("holder", "served_too", "line"),
    [
        (SESSION, True, "watch: issue #42: no /chantier comment for 24 h"),
        (SESSION, False, "watch: issue #42: no /chantier comment for 24 h"),
        (None, True, "watch: issue #42: not your claim any more: end"),
        (None, False, "watch: issue #42: not your claim any more: end"),
    ],
)
def test_a_griller_s_watcher_restarted_after_its_claim_went_says_so(
    repo: Path, listened: Repo, holder: str | None, served_too: bool, line: str
) -> None:
    mine = {"host": "claude", "key": SESSION, "id": SESSION}
    enter(listened, session=holder, last_at=NOW, sessions=[mine])
    clock.fix(LATER)
    board = served(listened) if served_too else FakeBoard(listened)
    lines, _ = run(griller(listened, board))
    assert lines[-1].startswith(line) and board.spawned == []
    write_seat(repo, SESSION)  # the seat's watcher is never a Griller's
    assert griller(listened, board).griller is None


def test_the_issue_griller_borrows_the_board_griller_s_lists(
    repo: Path, chantier: Chantier, listened: Repo
) -> None:
    code, _, err = chantier("models", "set", "issue-griller", "opus", "--host", "claude")
    assert code != 0
    assert "issue-griller uses board-griller's list: set that role" in err
    assert "opus" not in (repo / "chantier.yaml").read_text(encoding="utf-8")
    code, out, err = chantier("models", "issue-griller", "--host", "claude")
    assert code == 0 and re.search(r"\(board-griller's list\)", "\n".join(out)), err
    sessions = session_roles("claude")
    assert "foreman" in sessions and "issue-griller" not in sessions
    here = folder(repo, "1-inbox/issue-42")
    lists = "hosts:\n  claude:\n    roles:\n      board-griller:\n        model: [haiku]\n"
    (repo / "chantier.yaml").write_text(lists, encoding="utf-8")
    code, out, err = chantier("brief", "issue-griller", str(here))
    assert code == 0, err
    start = out[next(i for i, x in enumerate(out) if x.startswith("=== start")) :]
    assert any("haiku" in x for x in start), start
    code, out, err = chantier("help", "--for", "issue-griller")
    listed = "\n".join(out)
    assert code == 0 and "issues" in listed and "ticket-summary" in listed, err


def test_each_host_says_how_an_issue_griller_starts_and_only_t3_code_runs_one() -> None:
    for host in ("claude", "copilot", "t3code"):
        rows = {r.capability: r.roles for r in load_rows(host)}
        assert "start-issue-griller" in rows
        named = {c for c, roles in rows.items() if "issue-griller" in roles}
        want = (
            {"own-session-id", "message-site-manager", "run-watcher"} if host == "t3code" else set()
        )
        assert named == want, host


@pytest.mark.parametrize(
    ("new", "why"),
    [
        ("models_of: board-griller\n    session_model: true", "do not go together"),
        ("models_of: nobody", "is not a role with lists of its own"),
        ("models_of: issue-griller", "is not a role with lists of its own"),
    ],
)
def test_a_models_of_that_cannot_be_followed_is_refused(tmp_path: Path, new: str, why: str) -> None:
    text = roles_file().read_text(encoding="utf-8")
    assert "models_of: board-griller" in text
    wrong = tmp_path / "roles.yaml"
    wrong.write_text(text.replace("models_of: board-griller", new), encoding="utf-8")
    with pytest.raises(ChantierError, match=why):
        load_roles(wrong)
