"""`close` past what cannot be read, on the user's word: `--stopped` for a held transcript that is
gone or cut, never for one that runs or whose unit holds a live lease, and `--unpriced` for an
unread `.meta.json` or Copilot events. Made-up transcripts; nothing published keeps a path."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batch_helpers import changes, open_batch, record, write_record
from conftest import PLUGIN_ROOT, Chantier
from cost_world import msg, slug
from t3_world import CHIEF, STEER, t3_world

from chantier.core.errors import EXIT_PRECONDITION, ChantierError

NOW, CHIEF_ID = "uuid-now", "uuid-chief"
DRIVER = "held-1"
LATER, PAST = "2999-01-01T00:00:00Z", "2000-01-01T00:00:00Z"
FLAGS = ((), ("--yes",), ("--unpriced",), ("--unpriced", "--yes"))
FIRST = "First settle every other cause named here"
_END = {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text"}]}
ENDED = msg("f0", 300) + json.dumps({"type": "assistant", "message": _END}) + "\n"
CUT = msg("f0", 300) + '{"type": "assist'
RUNNING = msg("a0", 300)
GONE = "its transcript cannot be read: the file is missing"
NOT_READ = "its transcript cannot be read: its last line is not complete JSON"


class World:
    """A paused Claude batch of one merged CR, steered by `uuid-now`."""

    def __init__(
        self,
        repo: Path,
        chantier: Chantier,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        self.repo, self.chantier, self.tmp = repo, chantier, tmp_path
        self.folder = tmp_path / "claude-projects" / slug(repo)
        monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(tmp_path / "claude-projects"))
        (self.cr,) = open_batch(repo, chantier, monkeypatch, "Held", seat=False)
        data = record(repo)
        done = changes(repo) / "4-batch" / "3-done"
        done.mkdir(exist_ok=True)
        entry = data["crs"][0]
        folder = changes(repo) / entry["path"]
        folder.rename(done / folder.name)
        entry.update(status="merged", path=f"4-batch/3-done/{folder.name}")
        claims = [{"transcript": NOW, "since": data["created"]}]
        data.update(status="paused", foreman_transcripts=[NOW], foreman_claims=claims)
        write_record(repo, data)

    def transcript(self, name: str, text: str, meta: str | None = None) -> Path:
        path = self.folder / f"{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if meta is not None:
            path.with_suffix(".meta.json").write_text(meta, encoding="utf-8")
        return path

    def hold(self, **lease: str) -> None:
        """The CR's Driver is recorded, with a lease when one is given."""
        data = record(self.repo)
        data["crs"][0]["agent"] = DRIVER
        if lease:
            data["crs"][0]["lease"] = {"n": 1, "taken": PAST, "renewed": PAST, **lease}
        write_record(self.repo, data)


@pytest.fixture
def world(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> World:
    return World(repo, chantier, monkeypatch, tmp_path)


def _files(repo: Path) -> dict[str, bytes]:
    root = changes(repo)
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _archive(repo: Path, tmp_path: Path, *sessions: str) -> tuple[dict[str, Any], str]:
    """The closed batch's record and page, checked to hold no path and none of `sessions`."""
    path = changes(repo) / "5-archives" / "batches" / "batch-01.json"
    kept = path.read_text(encoding="utf-8")
    page = path.with_suffix(".md").read_text(encoding="utf-8")
    where = str(tmp_path)
    for secret in (where, json.dumps(where)[1:-1], tmp_path.as_posix(), "claude-projects"):
        assert secret not in kept + page, secret
    for session in sessions:
        assert session not in kept + page, session
    return json.loads(kept), page


def _refused(chantier: Chantier, *args: str) -> str:
    code, out, err = chantier("close", *args)
    assert code == EXIT_PRECONDITION and "Nothing was deleted." in err and not out, (code, out, err)
    return err


def _closes(chantier: Chantier, *args: str) -> list[str]:
    code, out, err = chantier("close", *args)
    assert code == 0, (out, err)
    return out


@pytest.mark.parametrize("case", [(None, GONE), (CUT, NOT_READ)], ids=["gone", "cut"])
def test_stopped_passes_the_current_foreman_whose_transcript_cannot_be_read(
    world: World, case: tuple[str | None, str]
) -> None:
    text, public = case
    if text:
        world.transcript(NOW, text)
    for flags in FLAGS:
        err = _refused(world.chantier, *flags)
        assert f"transcript {NOW} cannot be read" in err, err
        assert f"`chantier close --stopped {NOW}" in err and "<" not in err, err
        assert "refuse until then" not in err, err
    code, _, err = world.chantier("close", "--stopped", NOW)
    assert code != 0 and "cannot be priced" in err, err
    assert f"`chantier close --stopped {NOW}` again" in err, err
    assert f"`chantier close --stopped {NOW} --unpriced`" in err, err
    assert f"`chantier close --stopped {NOW} --unpriced --yes`" in err, err
    out = _closes(world.chantier, "--stopped", NOW, "--unpriced")
    declared = f"declared stopped on the user's word: {NOW}: its transcript cannot be read: "
    assert any(line.startswith(declared) for line in out), out
    assert out[-1] == f"ask the user, then `chantier close --stopped {NOW} --unpriced --yes`"
    _closes(world.chantier, "--stopped", NOW, "--unpriced", "--yes")
    data, page = _archive(world.repo, world.tmp, NOW)
    (entry,) = data["stopped_agents"]
    assert entry.pop("declared")
    assert entry == {"agent": "the current Foreman", "cause": public}
    assert f"Declared stopped on the user's word: the current Foreman ({public})" in page
    assert data["closed_unpriced"]


@pytest.mark.parametrize(
    "case",  # (the spelling given, the Driver's own file if any, its public cause)
    [
        (DRIVER, None, "not found"),
        (f"agent-{DRIVER}", None, "not found"),
        (DRIVER, "", "it holds no user or assistant record"),
    ],
    ids=["id", "agent-id", "empty"],
)
def test_stopped_passes_a_held_driver_and_the_total_is_a_floor(
    world: World, case: tuple[str, str | None, str]
) -> None:
    name, text, why = case
    world.transcript(NOW, ENDED)
    if text is not None:
        world.transcript(f"{NOW}/subagents/agent-{DRIVER}", text)
    world.hold()
    err = _refused(world.chantier)
    shown = f"agent-{DRIVER}" if text is not None else DRIVER
    assert f"`chantier close --stopped {shown}`" in err and "cannot be read" in err, err
    if text is None:
        assert f"`--stopped {DRIVER}` on the user's word" in err, err
        assert f"agents set {world.cr} - --epoch <n>" in err, err
    _closes(world.chantier, "--stopped", name, "--yes")  # a floor needs no --unpriced
    data, page = _archive(world.repo, world.tmp, NOW)
    cause = f"its transcript cannot be read: {why}"
    (entry,) = data["stopped_agents"]
    assert entry["agent"] == shown and entry["cause"] == cause and "transcript" not in entry
    assert "closed_unpriced" not in data
    assert "at least" in page and f"the Driver of {world.cr}: {cause}" in page, page
    assert data["crs"][0]["cost_usd"] is None, data["crs"][0]


def test_a_held_qa_driver_with_no_transcript_is_named_by_its_order(world: World) -> None:
    world.transcript(NOW, ENDED)
    data = record(world.repo)
    sent = data["created"]
    order = {"id": "O-1", "kind": "qa", "cr": "-", "note": "x", "sent": sent, "done": sent}
    write_record(world.repo, {**data, "orders": [{**order, "agent": DRIVER}]})
    out = _closes(world.chantier, "--stopped", DRIVER)
    assert any(line.startswith("Total: at least $") for line in out), out
    _closes(world.chantier, "--stopped", DRIVER, "--yes")
    _, page = _archive(world.repo, world.tmp, NOW)
    assert "the QA driver of O-1: its transcript cannot be read: not found" in page, page


def test_no_flag_passes_a_running_agent_or_the_stack_agent(world: World) -> None:
    world.transcript(f"{NOW}/subagents/agent-{DRIVER}", RUNNING)  # the Foreman's own is gone
    world.hold()
    before = _files(world.repo)
    for flags in FLAGS:
        err = _refused(world.chantier, "--stopped", NOW, *flags)
        assert f"agent-{DRIVER} still runs" in err, err
        assert _files(world.repo) == before, flags
    err = _refused(world.chantier)  # the way past the Foreman's waits for the running Driver
    assert f"{FIRST}: these commands refuse until then." in err, err
    assert _files(world.repo) == before
    err = _refused(world.chantier, "--stopped", "nobody")
    assert f"still running: agent-{DRIVER}; cannot be read: {NOW}." in err, err
    assert _files(world.repo) == before
    write_record(world.repo, {**record(world.repo), "stack_agent": "stacker"})
    before = _files(world.repo)
    for flags in FLAGS:
        err = _refused(world.chantier, "--stopped", "stacker", *flags)
        assert "the stack agent is a record cause no flag passes" in err, err
        assert _files(world.repo) == before, flags
    err = _refused(world.chantier, "--stopped", f"agent-{DRIVER}")  # only the stack agent is left
    assert f"{FIRST}: these commands refuse until then." in err, err
    assert _files(world.repo) == before


@pytest.mark.parametrize(
    "case",  # (whose subagent's `.meta.json` is unread, the one running agent declared)
    [
        (NOW, NOW),
        (NOW, f"agent-{DRIVER}"),
        (CHIEF_ID, f"agent-{DRIVER}"),
        (None, f"agent-{DRIVER}"),
    ],
    ids=["meta-foreman-runs", "meta-driver-runs", "chief-meta-driver-runs", "no-meta"],
)
def test_a_running_agent_passed_beside_an_unread_meta_json_keeps_no_path(
    world: World, case: tuple[str | None, str]
) -> None:
    owner, name = case
    foreman = name == NOW
    world.transcript(NOW, RUNNING if foreman else ENDED)
    if not foreman:
        world.transcript(f"{NOW}/subagents/{name}", RUNNING)
        world.hold()
    if owner:
        world.transcript(owner, RUNNING if foreman and owner == NOW else ENDED)
        world.transcript(f"{owner}/subagents/agent-other", ENDED, meta="{")
    write_record(world.repo, {**record(world.repo), "chief_transcripts": [CHIEF_ID]})
    world.transcript(CHIEF_ID, ENDED)
    flags = ("--unpriced",) if owner else ()
    _closes(world.chantier, "--stopped", name, *flags, "--yes")
    path = changes(world.repo) / "5-archives" / "batches" / "batch-01.json"
    if not owner:  # a close that was already possible records as before
        (entry,) = json.loads(path.read_text(encoding="utf-8"))["stopped_agents"]
        assert entry["agent"] == name and entry["transcript"].endswith(f"{name}.jsonl"), entry
        return
    data, _ = _archive(world.repo, world.tmp, NOW, CHIEF_ID)
    (entry,) = data["stopped_agents"]
    assert entry.pop("declared") and entry.pop("cause")
    assert entry == {"agent": "the current Foreman" if foreman else name}


def test_two_running_files_of_one_agent_passed_by_its_name_keep_no_path(world: World) -> None:
    world.transcript(NOW, ENDED)
    for session in ("uuid-before", NOW):
        world.transcript(f"{session}/subagents/agent-{DRIVER}", RUNNING)
    world.transcript("uuid-before", ENDED)
    world.hold()
    write_record(world.repo, {**record(world.repo), "foreman_transcripts": ["uuid-before", NOW]})
    _closes(world.chantier, "--stopped", DRIVER, "--yes")
    data, _ = _archive(world.repo, world.tmp, NOW, "uuid-before")
    (entry,) = data["stopped_agents"]
    assert entry["agent"] == f"agent-{DRIVER}" and "transcript" not in entry, entry


@pytest.mark.parametrize("kept", ["expiry", "gate"])
def test_a_live_lease_keeps_an_unreadable_transcript(
    world: World, monkeypatch: pytest.MonkeyPatch, kept: str
) -> None:
    world.transcript(NOW, ENDED)
    world.hold(expires=LATER if kept == "expiry" else PAST)
    if kept == "gate":
        slot = SimpleNamespace(holder=SimpleNamespace(cr=world.cr), slot=SimpleNamespace(lock=None))
        monkeypatch.setattr("chantier.gate_slots.slot_of", lambda _repo, _cr: slot)
        monkeypatch.setattr("chantier.gate_slots.holder_alive", lambda *_: True)
    before = _files(world.repo)
    for flags in FLAGS:
        for named in ((), ("--stopped", DRIVER)):
            err = _refused(world.chantier, *named, *flags)
            assert f"lease 1 of {world.cr}: live until" in err, err
            assert "once the lease is no longer live" in err, err
            assert "agents set" not in err and "chantier close --stopped" not in err, err
            assert ("gate running" in err) == (kept == "gate"), err
    assert _files(world.repo) == before


def test_an_ended_lease_does_not_keep_it(world: World) -> None:
    world.transcript(NOW, ENDED)
    world.hold(expires=LATER, ended=PAST)
    _closes(world.chantier, "--stopped", DRIVER, "--yes")


def test_unpriced_closes_past_an_unread_meta_json(world: World) -> None:
    world.transcript(NOW, ENDED)
    world.transcript(f"{NOW}/subagents/agent-other", ENDED, meta="{")
    before = _files(world.repo)
    for flags in ((), ("--yes",)):
        with pytest.raises(ValueError, match="Expecting") as raised:
            world.chantier("close", *flags)
        assert not isinstance(raised.value, ChantierError)
    assert _files(world.repo) == before
    cause = "a subagent's metadata in the Foreman session cannot be read"
    out = _closes(world.chantier, "--unpriced")
    assert f"Spent: unknown: {cause}" in out, out
    _closes(world.chantier, "--unpriced", "--yes")
    data, _ = _archive(world.repo, world.tmp, NOW)
    assert data["closed_unpriced"]["cause"] == cause


def test_unpriced_keeps_the_total_when_only_the_chief_of_staffs_meta_json_is_unread(
    world: World,
) -> None:
    world.transcript(NOW, ENDED)
    world.transcript(CHIEF_ID, ENDED)
    world.transcript(f"{CHIEF_ID}/subagents/agent-other", ENDED, meta="{")
    write_record(world.repo, {**record(world.repo), "chief_transcripts": [CHIEF_ID]})
    with pytest.raises(ValueError, match="Expecting"):
        world.chantier("close", "--yes")
    cause = "a subagent's metadata in the Chief of Staff session cannot be read"
    _closes(world.chantier, "--unpriced", "--yes")
    data, page = _archive(world.repo, world.tmp, NOW, CHIEF_ID)
    assert "closed_unpriced" not in data and "final cost unknown" not in page
    assert data["cost_usd"] > 0 and data["cost_receipt"]["outside_unknown"] == cause
    assert set(data["cost_receipt"]["shares"]) == {"orchestration", "chief"}  # kept whole
    assert f"unknown ({cause})" in page, page


def test_unpriced_closes_past_an_unread_meta_json_on_t3_code(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    w = t3_world(repo, chantier, monkeypatch, tmp_path)
    for i, cr in enumerate(w.ids, 1):
        assert w.chantier("order", "drop", cr, "--note", "trash")[0] == 0
        assert w.chantier("cancel", cr, "--epoch", "1")[0] == 0
        assert w.chantier("order", "done", f"O-{i}", "--epoch", "1")[0] == 0
    assert w.chantier("pause", "--epoch", "1")[0] == 0
    subagents = w.projects / slug(repo) / "uuid-steer" / "subagents"
    subagents.mkdir(parents=True)
    (subagents / "agent-other.jsonl").write_text(ENDED, encoding="utf-8")
    (subagents / "agent-other.meta.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="Expecting"):
        w.run("close", "--yes")
    code, out, err = w.run("close", "--unpriced", "--yes")
    assert code == 0, (out, err)
    data, _ = _archive(repo, tmp_path, STEER, CHIEF, "uuid-steer", "uuid-chief")
    cause = data["closed_unpriced"]["cause"]
    assert cause == "a subagent's metadata in the Foreman session cannot be read", cause


def test_unpriced_closes_past_copilot_events_that_cannot_be_decoded(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = world.tmp / "copilot-home"
    events = home / "session-state" / NOW / "events.jsonl"
    events.parent.mkdir(parents=True)
    events.write_bytes(b"\xff\xfe not utf-8\n")
    # the fake usage command, as in `test_cost_copilot.py`: no helper through uv, no network
    usage = world.tmp / "copilot-usage.jsonl"
    call: dict[str, Any] = {"agent_id": None, "model": "gpt-5.6-luna", "llm_calls": 1}
    call.update(estimated_usd=1.0, cost_source="billed")
    usage.write_text(json.dumps(call) + "\n", encoding="utf-8")
    fake = [sys.executable, str(PLUGIN_ROOT / "scenario" / "fake_session_usage.py")]
    index = "https://example.invalid/simple"
    env = {
        "COPILOT_HOME": str(home),
        "CHANTIER_SESSION_USAGE": subprocess.list2cmdline(fake)
        if sys.platform == "win32"
        else shlex.join(fake),
        "FAKE_USAGE_RECORDS": str(usage),
        "FAKE_USAGE_SESSION": NOW,
        "FAKE_USAGE_EXIT": "0",
        "FAKE_USAGE_ERROR": " ",
        "UV_INDEX": index,
        "FAKE_EXPECT_UV_INDEX": index,
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    write_record(world.repo, {**record(world.repo), "host": "copilot"})
    err = _refused_unpriced(world.chantier)
    assert "cannot be priced" in err, err
    _closes(world.chantier, "--unpriced", "--yes")
    data, _ = _archive(world.repo, world.tmp, NOW)
    assert data["closed_unpriced"]["cause"] == "the events of a steering session cannot be read"


def _refused_unpriced(chantier: Chantier) -> str:
    code, _, err = chantier("close", "--yes")
    assert code != 0 and "Nothing was deleted." in err, err
    return err
