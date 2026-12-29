"""A batch resumed on another host, between Claude Code and T3 Code: `foreman set` moves it, the
Foreman is started the new host's way, its own id is the watcher's key, and each steering stint is
priced by its own host. Every id and transcript is made up."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from batch_helpers import (
    events,
    open_batch,
    record,
    set_host,
    write_record,
)
from conftest import Chantier
from cost_world import call_usd, money
from host_move_world import (
    AGENT,
    BEFORE,
    CHIEF,
    DRIVER,
    NEW_CALL,
    OLD_CALL,
    SESSION,
    Files,
    claim,
    end_turn,
    merged,
    on,
    stamp_stints,
)
from test_batch_end import patch
from test_driver_prompt import brief_path
from watch_fakes import served

from chantier.core.errors import EXIT_CONFLICT
from chantier.core.remote_wire import VIA_SERVER
from chantier.core.repo import Repo
from chantier.forge.watch import Watch
from chantier.plugin_files import read_timing

CONFIG = """hosts:
  claude:
    roles:
      coder:
        agent: claude-coder
    timing:
      steering_wake: 40m
  t3code:
    roles:
      coder:
        agent: t3-coder
    timing:
      steering_wake: 20m
"""
MOVES = [("claude", "t3code"), ("t3code", "claude")]


@pytest.fixture
def files(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Files:
    found = Files(repo, tmp_path / "claude-projects", tmp_path / "t3")
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(found.projects))
    monkeypatch.setenv("CHANTIER_T3CODE_DATA", str(found.data))
    return found


@pytest.mark.parametrize(("old", "new"), MOVES)
def test_a_claim_from_the_other_host_moves_the_batch(  # noqa: PLR0913, PLR0917 - C1-C4
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    files: Files,
    old: str,
    new: str,
) -> None:
    (repo / "chantier.yaml").write_text(CONFIG, encoding="utf-8")
    ids = open_batch(repo, chantier, monkeypatch, "Alpha", "Beta", on=old, seat=False)
    on(monkeypatch, old)
    claim(chantier, old, 1)
    assert chantier("take", ids[0], "--epoch", 1)[0] == 0
    assert chantier("agents", "set", ids[0], DRIVER[old], "--epoch", 1)[0] == 0
    data = record(repo)
    del data["foreman_claims"][0]["host"]  # as a claim recorded before this had none
    write_record(repo, data)

    on(monkeypatch, new)
    code, out, err = chantier("foreman", "set", "s-typed", "--epoch", 2)
    assert code == 0, err
    assert out.count(f"host: batch-01 moved from {old} to {new}") == 1
    assert any(ln.startswith("warning: no user file sets a model") and new in ln for ln in out)
    assert f"does not name {new}" in out[-1] and "brief foreman" in out[-1]
    data = record(repo)
    assert data["host"] == new
    assert data["playbook"]["roles"]["coder"]["agent"] == AGENT[new]
    assert data["timing"] == read_timing(Repo.find(), new)[0]
    assert data["foreman_claims"][0]["host"] == old
    assert [e["host"] for e in events(repo) if e["kind"] == "host"] == [new]

    code, rows, err = chantier("host", "start-driver")
    assert code == 0 and rows[0] == f"host: {new} (batch-01)", err
    assert ("delegate_task" in "\n".join(rows)) == (new == "t3code")
    code, out, err = chantier("brief", "foreman", "--epoch", 2)
    assert code == 0, err
    assert f"=== host rows: {new}" in brief_path(out).read_text("utf-8")

    typed = "uuid-claude" if new == "t3code" else SESSION[new]
    code, out, err = chantier("foreman", "transcript", typed, "--epoch", 2)
    assert code == 0 and out[0] == f"transcript {SESSION[new]}", err
    said = f"recorded this session's own thread id ($T3CODE_THREAD_ID), not {typed}"
    assert (out[1:2] == [said]) == (new == "t3code")
    if new == "t3code":
        check_watcher(repo, chantier, monkeypatch)

    check_cost(chantier, files, ids, old, new)


def check_cost(chantier: Chantier, files: Files, ids: list[str], old: str, new: str) -> None:
    """One Foreman stint and one Driver on each host cost the sum of the four, and the
    batch closes."""
    repo = files.repo
    assert chantier("take", ids[1], "--epoch", 2)[0] == 0
    assert chantier("agents", "set", ids[1], DRIVER[new], "--epoch", 2)[0] == 0
    stamp_stints(repo)
    when = {old: OLD_CALL, new: NEW_CALL}
    files.transcript("uuid-claude", 1, when["claude"])
    files.transcript("uuid-claude", 2, when["claude"], agent=DRIVER["claude"])
    files.transcript("uuid-t3", 3, when["t3code"])
    files.transcript("uuid-drv", 4, when["t3code"])
    files.store()
    code, out, err = chantier("cost", "--batch", "batch-01")
    assert code == 0, (out, err)
    text = "\n".join(out)
    spent = "\n".join(ln for ln in out if not ln.startswith("Chief of Staff"))  # none ran here
    assert money(out[0]) == pytest.approx(10 * call_usd(300), abs=1e-3), text
    assert "10 model calls" in out[0] and "unknown" not in spent and "at least" not in spent, text
    assert "On T3 Code:" in "\n".join(chantier("cost", "--explain", "--batch", "batch-01")[1])

    for cr_id in ids:
        assert chantier("agents", "set", cr_id, "-", "--epoch", 2)[0] == 0
        merged(repo, cr_id)
    code, out, err = chantier("pause", "--epoch", 2)
    assert code == 0, err
    if new == "claude":  # `close` reads the Foreman's transcript at its end
        end_turn(files, "uuid-claude")
    code, out, err = chantier("close", "--yes")
    assert code == 0, (out, err)


def check_watcher(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> None:
    """The watcher's key is the Foreman's thread: its own session is told to start it, the Chief
    of Staff's sees it run."""
    write_record(repo, {**record(repo), "chief_transcripts": [CHIEF]})
    code, out, err = chantier("status")
    assert code == 0, err
    (line,) = [ln for ln in out if ln.startswith("watch: not running")]
    assert line.startswith("watch: not running: for the Foreman, start in the background: ")
    assert " watch --after " in line
    on(monkeypatch, "t3code", CHIEF)
    assert "foreman watch: not running" in chantier("status")[1]
    on(monkeypatch, "t3code")
    found = Repo.find()
    w = Watch(found, 0, board=served(found))
    w.start()
    on(monkeypatch, "t3code", CHIEF)
    assert "foreman watch: running" in chantier("status")[1]
    w.close()
    on(monkeypatch, "t3code")


STAYS = "host: batch-01 stays on {}: {}"
NOT_COPILOT = "a batch does not move to or from copilot"


@pytest.mark.parametrize(
    ("held", "claimer", "own", "case", "line"),
    [
        ("claude", "claude", None, "same", None),
        ("t3code", "t3code", None, "same", None),
        ("claude", "copilot", None, "copilot", STAYS.format("claude", NOT_COPILOT)),
        ("copilot", "t3code", None, "copilot", STAYS.format("copilot", NOT_COPILOT)),
        ("claude", "t3code", None, "board", None),
        ("claude", "t3code", None, "epoch", None),
        (
            "claude",
            "t3code",
            CHIEF,
            "chief",
            STAYS.format("claude", "a batch does not change host in direct mode"),
        ),
    ],
)
def test_a_claim_that_does_not_move_the_batch(  # noqa: PLR0913, PLR0917 - one state per row
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    held: str,
    claimer: str,
    own: str | None,
    case: str,
    line: str | None,
) -> None:
    (repo / "chantier.yaml").write_text(CONFIG, encoding="utf-8")
    open_batch(repo, chantier, monkeypatch, "Alpha", on=held, seat=False)
    write_record(repo, {**record(repo), "chief_transcripts": [CHIEF]})
    before = record(repo)
    on(monkeypatch, claimer, own)
    if case == "board":
        monkeypatch.setenv(VIA_SERVER, "1")
    code, out, err = chantier("foreman", "set", "s-typed", "--epoch", 5 if case == "epoch" else 1)
    assert code == (EXIT_CONFLICT if case == "epoch" else 0), err
    assert [ln for ln in out if ln.startswith(("host: ", "warning: "))] == ([line] if line else [])
    assert not out or out[-1].endswith("and read its file whole")
    after = record(repo)
    for key in ("host", "timing", "playbook"):
        assert after.get(key) == before.get(key), key


def test_a_transcript_two_hosts_stints_reach_is_priced_once(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, files: Files
) -> None:
    open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    on(monkeypatch, "claude")
    claim(chantier, "claude", 1)
    on(monkeypatch, "t3code")
    claim(chantier, "t3code", 2)
    stamp_stints(repo)
    files.transcript("uuid-claude", 2, OLD_CALL)
    files.transcript("uuid-claude", 1, NEW_CALL)
    files.store("uuid-claude", driven=False)  # the thread resumed the Claude session
    code, out, err = chantier("cost", "--batch", "batch-01")
    assert code == 0, (out, err)
    assert "3 model calls" in out[0], out


@pytest.mark.parametrize("valid", [True, False], ids=["a-model-set", "not-valid"])
def test_the_warnings_of_a_move(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, valid: bool
) -> None:
    open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    set_host(repo, "claude", playbook={"roles": {"coder": {"agent": "old-coder"}}})
    text = "hosts:\n  t3code:\n    roles:\n      coder:\n        model: [claude-sonnet-5-6]\n"
    (repo / "chantier.yaml").write_text(text if valid else "hosts: [\n", encoding="utf-8")
    on(monkeypatch, "t3code")
    code, out, err = chantier("foreman", "set", "s-typed", "--epoch", 1)
    assert code == 0, err
    warnings = [ln for ln in out if ln.startswith("warning: ")]
    data = record(repo)
    assert data["host"] == "t3code"
    if valid:
        assert not warnings, out
        return
    (warning,) = warnings
    assert "keeps the shipped team and timing of t3code" in warning, warning
    assert "chantier.yaml" in warning, warning
    assert "playbook" not in data and "timing" not in data


@pytest.mark.parametrize(("held", "session"), MOVES)
def test_before_the_claim_the_foreman_is_started_the_calling_sessions_way(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, held: str, session: str
) -> None:
    (repo / "chantier.yaml").write_text(CONFIG, encoding="utf-8")
    open_batch(repo, chantier, monkeypatch, "Alpha", on=held, seat=False)
    on(monkeypatch, session)
    before = record(repo)
    code, rows, err = chantier("host", "start-foreman")
    assert code == 0 and rows[0] == f"host: {session} (this session)", err
    assert chantier("host", "start-driver")[1][0] == f"host: {held} (batch-01)"
    offered = ["--offered", "claudeAgent/claude-sonnet-5-6"] if session == "t3code" else []
    code, out, err = chantier("brief", "foreman", "--epoch", 1, *offered)
    assert code == 0, err
    assert any(ln.startswith("=== start") for ln in out), out
    text = brief_path(out).read_text("utf-8")
    check_brief(text, session)
    wake = {"claude": "40", "t3code": "20"}[session]
    assert f"{wake} min" in text or f"{wake}m" in text, text
    assert record(repo) == before

    cases = (
        {"steering": "direct"},
        {"foreman_transcript": SESSION[session]},  # the recorded Foreman
    )
    for fields in cases:
        write_record(repo, {**before, **fields})
        assert chantier("host", "start-foreman")[1][0] == f"host: {held} (batch-01)", fields
        code, out, err = chantier("brief", "foreman", "--epoch", 1)
        assert code == 0, (fields, err)
        check_brief(brief_path(out).read_text("utf-8"), held)
    write_record(repo, before)
    on(monkeypatch, "copilot")
    assert chantier("host", "start-foreman")[1][0] == f"host: {held} (batch-01)"
    code, out, err = chantier("brief", "foreman", "--epoch", 1)
    assert code == 0, err
    check_brief(brief_path(out).read_text("utf-8"), held)
    assert record(repo) == before


def check_brief(text: str, name: str) -> None:
    """The Foreman's brief holds the host rows and the team of the host `name`."""
    assert f"=== host rows: {name}" in text
    assert f"team: coder agent={AGENT.get(name)} " in text, text


def test_a_t3_driver_still_held_after_a_move_to_claude_code(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, files: Files
) -> None:
    held = "thread:delegated-task:command%3Amcp%3Aalpha"
    ids = open_batch(repo, chantier, monkeypatch, "Alpha", on="t3code", seat=False)
    on(monkeypatch, "t3code", "mcp:launch:thread-t3")
    assert chantier("foreman", "set", "s-typed", "--epoch", 1)[0] == 0
    assert chantier("foreman", "transcript", "s-typed", "--epoch", 1)[0] == 0
    assert chantier("take", ids[0], "--epoch", 1)[0] == 0
    assert chantier("agents", "set", ids[0], held, "--epoch", 1)[0] == 0
    on(monkeypatch, "claude")
    claim(chantier, "claude", 2)
    files.store(driven=False, thread="mcp:launch:thread-t3")
    files.transcript("uuid-claude", 1, NEW_CALL)  # the new Foreman's own, at its turn's end
    end_turn(files, "uuid-claude")

    code, out, err = chantier("status")
    assert code == 0, err
    out = chantier("status", "--refresh")[1]
    assert f"activity {ids[0]} not measured" in out, "\n".join(out)
    assert not any("stopped from outside" in ln for ln in out), out
    code, out, err = chantier("pause", "--epoch", 2)
    assert code != 0 and f"live {ids[0]}" in err, (out, err)

    patch(repo, ids[0], status="merged")
    code, out, err = chantier("pause", "--epoch", 2)
    assert code == 0, err
    code, out, err = chantier("close", "--yes")  # with a live lease, its end is waited for
    assert code != 0 and held in err and "no transcript found" in err, (out, err)
    assert "once the lease is no longer live" in err and "uuid-claude" not in err, err
    lease = next(c for c in record(repo)["crs"] if c["id"] == ids[0])["lease"]
    patch(repo, ids[0], lease={**lease, "expires": BEFORE})
    code, out, err = chantier("close", "--yes")
    assert code != 0 and held in err and "no transcript found" in err, (out, err)
    assert f"agents set {ids[0]} - --epoch" in err and "--stopped" in err, err
    assert "mcp:launch" not in err, err
    assert chantier("agents", "set", ids[0], "-", "--epoch", 2)[0] == 0
    code, out, err = chantier("close", "--yes")
    assert "no transcript found" not in err and held not in err, (out, err)


def test_a_t3_chief_of_staff_taking_over_leaves_the_replaced_foreman_apart(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, files: Files
) -> None:
    (cr_id,) = open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    write_record(repo, {**record(repo), "chief_transcript": CHIEF, "chief_transcripts": [CHIEF]})
    on(monkeypatch, "claude")
    claim(chantier, "claude", 1)
    on(monkeypatch, "t3code", CHIEF)
    assert chantier("foreman", "set", "s-typed", "--epoch", 2)[0] == 0
    code, out, err = chantier("foreman", "transcript", CHIEF, "--epoch", 2)
    assert code == 0 and any(ln.startswith("steering direct: ") for ln in out), (out, err)
    assert record(repo)["host"] == "claude"
    stamp_stints(repo)
    files.transcript("uuid-claude", 1, OLD_CALL)  # its turn never ended
    files.transcript("uuid-chief", 1, NEW_CALL)
    files.store("uuid-chief", driven=False, thread=CHIEF)

    merged(repo, cr_id)
    code, out, err = chantier("pause", "--epoch", 2)
    assert code == 0, err
    code, out, err = chantier("close", "--yes")
    assert code == 0, (out, err)


def test_cost_of_an_old_record_with_no_claims_reads_the_batch_s_host(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, files: Files
) -> None:
    open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    on(monkeypatch, "claude")
    claim(chantier, "claude", 1)
    data = record(repo)
    del data["foreman_claims"]
    write_record(repo, {**data, "created": BEFORE})
    files.transcript("uuid-claude", 2, OLD_CALL)
    code, out, err = chantier("cost", "--batch", "batch-01")
    assert code == 0 and "2 model calls" in out[0], (out, err)
    assert "On T3 Code:" not in json.dumps(out)
