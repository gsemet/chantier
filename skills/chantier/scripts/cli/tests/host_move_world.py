"""A batch resumed on another host, as a test prepares it: a session of one host, its claim, the
Claude transcripts and T3 Code's store. Every id and transcript is made up."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from batch_helpers import changes, record, write_record
from conftest import Chantier
from cost_world import msg, slug
from t3_world import write_store
from test_batch_end import patch

OWN_VARS = {
    "claude": "CLAUDE_CODE_SESSION_ID",
    "t3code": "T3CODE_THREAD_ID",
    "copilot": "COPILOT_AGENT_SESSION_ID",
}
SESSION = {"claude": "uuid-claude", "t3code": "thread-t3", "copilot": "uuid-copilot"}
CHIEF = "thread-chief"
AGENT = {"claude": "claude-coder", "t3code": "t3-coder"}
DRIVER = {"claude": "drvclaude", "t3code": "task-t3"}
BEFORE, MOVED = "2020-01-01T00:00:00Z", "2020-01-03T00:00:00Z"  # the two stints' starts
OLD_CALL, NEW_CALL = "2020-01-02T00:00:00.000Z", "2020-01-04T00:00:00.000Z"


def on(monkeypatch: pytest.MonkeyPatch, name: str, own: str | None = None) -> None:
    """Run as a session of the host `name` whose own id is `own`."""
    for var in ("CHANTIER_HOST", "CLAUDE_CODE_ENTRYPOINT", *OWN_VARS.values()):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("CHANTIER_HOST", name)
    monkeypatch.setenv(OWN_VARS[name], SESSION[name] if own is None else own)


def claim(chantier: Chantier, name: str, epoch: int) -> None:
    for args in (("set", "s-typed"), ("transcript", SESSION[name])):
        code, _, err = chantier("foreman", *args, "--epoch", epoch)
        assert code == 0, err


@dataclass
class Files:
    """The Claude transcripts and T3 Code's store of the test."""

    repo: Path
    projects: Path
    data: Path

    def transcript(self, name: str, calls: int, when: str, agent: str | None = None) -> None:
        """`calls` priced calls at `when` in `<name>.jsonl`, or its subagent `agent`'s."""
        folder = self.projects / slug(self.repo)
        path = folder / f"{name}.jsonl"
        if agent:
            path = folder / name / "subagents" / f"agent-{agent}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for i in range(calls):
                f.write(msg(f"{path.stem}-{when}-{i}", 300, timestamp=when))

    def store(
        self, native: str = "uuid-t3", driven: bool = True, thread: str = "thread-t3"
    ) -> None:
        write_store(
            self.data,
            [(thread, "claudeAgent", native), ("thread-drv", "claudeAgent", "uuid-drv")],
            [("task-t3", "thread-t3", "thread-drv", "Drive Beta")] if driven else [],
        )


def stamp_stints(repo: Path) -> None:
    """Put the batch's opening and its two claims at fixed times, around the made-up calls."""
    data = record(repo)
    claims = data["foreman_claims"]
    claims[0]["since"], claims[1]["since"] = BEFORE, MOVED
    write_record(repo, {**data, "created": BEFORE})


def merged(repo: Path, cr_id: str) -> None:
    """The CR merged, its folder moved to `3-done` as a merge leaves it."""
    held = next(c for c in record(repo)["crs"] if c["id"] == cr_id)["path"]
    to = changes(repo) / "4-batch" / "3-done" / Path(held).name
    to.parent.mkdir(exist_ok=True)
    (changes(repo) / held).rename(to)
    patch(repo, cr_id, status="merged", path=f"4-batch/3-done/{to.name}")


def end_turn(files: Files, name: str) -> None:
    """The transcript `name`'s last turn has ended: its session handed back."""
    path = files.projects / slug(files.repo) / f"{name}.jsonl"
    text = path.read_text("utf-8")
    path.write_text(text.replace('"usage":', '"stop_reason": "end_turn", "usage":'), "utf-8")
