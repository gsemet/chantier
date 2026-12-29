"""Shared helpers of the tests that open a batch and call the CLI in-process."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from conftest import Chantier, sh

from chantier.board import key as board_key
from chantier.board import start_lines
from chantier.core import clock
from chantier.core.records import BatchRecord, read_batch_json
from chantier.core.repo import Repo
from chantier.forge import state

FROM_AGENTS_MD = ("--default-branch", "main")  # what the Chief of Staff read in the rules
DEMO_WORDS = ["--kind", "asked", "--crs", "CR-990", "--commit", "HEAD", "--record-cr", "CR-990"]


def host(monkeypatch: pytest.MonkeyPatch, name: str = "claude") -> None:
    """Run as the given host, outside VS Code."""
    monkeypatch.setenv("CHANTIER_HOST", name)
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "claude-desktop")


def points_for(role: str) -> list[str]:
    """The words `brief` needs for `role` beyond the others: the retro critic's points file,
    written in the folder above the working folder, so outside the planning folder, and the demo
    driver's four options, naming an archived CR folder made here."""
    if role == "demo-driver":
        (changes(Path.cwd()) / "5-archives" / "261201-1000-990-demo-record").mkdir(
            parents=True, exist_ok=True
        )
        return DEMO_WORDS
    if role != "retro-critic":
        return []
    path = Path.cwd().parent / "retro-points.md"
    path.write_text("- [chantier] a problem: its fix\n", encoding="utf-8")
    return ["--points", str(path)]


def prepared(repo: Path, chantier: Chantier, title: str, issue: bool = False) -> Path:
    """File a CR in the inbox and give it a spec; returns its folder. The helper stands for the
    Chief of Staff's own session: the `arrived@1` line another session's run leaves is dropped.
    With `issue`, the spec names an issue of the repository, then `origin`'s on GitHub, as an
    issue Griller's must."""
    journal = changes(repo) / "forge-journal.jsonl"
    size = journal.stat().st_size if journal.is_file() else None
    _, out, _ = chantier("file", title)
    if size is None and journal.is_file():
        journal.unlink()
    elif size is not None:
        with journal.open("r+b") as kept:
            kept.truncate(size)
    folder = repo / out[0].removeprefix("filed ").split(";")[0]
    link = ""
    if issue:
        sh("git", "remote", "set-url", "origin", "https://github.com/acme/demo.git", cwd=repo)
        link = "issue: https://github.com/acme/demo/issues/7\n"
    spec = f"# {title}\n{link}\nDo it.\n"
    (folder / "03-change-spec.md").write_text(spec, encoding="utf-8")
    return folder


def name_gate(repo: Path, name: str, command: str) -> None:
    """The long gate `name` in the code repository's root `chantier.yaml`: what `gate` runs."""
    (repo / "chantier.yaml").write_text(
        f"long_gate:\n  commands:\n    {name}: {command}\n", encoding="utf-8"
    )


def changes(repo: Path) -> Path:
    return repo / ".agents" / "changes"


def record(repo: Path) -> dict[str, Any]:
    """The open batch's record."""
    path = changes(repo) / "4-batch" / "batch.json"
    data: dict[str, Any] = json.loads(path.read_text("utf-8"))
    return data


def batch_of(repo: Path) -> BatchRecord:
    """The open batch's record, read as the CLI reads it."""
    return read_batch_json(Repo.find().store, changes(repo) / "4-batch" / "batch.json")


def write_record(repo: Path, data: dict[str, Any]) -> None:
    (changes(repo) / "4-batch" / "batch.json").write_text(json.dumps(data), encoding="utf-8")


def set_host(repo: Path, host: str, **more: Any) -> None:
    """The record as a batch opened and claimed on `host`: its claims carry it too."""
    data = record(repo)
    claims = [{**c, "host": host} for c in data.get("foreman_claims", [])]
    write_record(repo, {**data, "host": host, "foreman_claims": claims, **more})


def write_seat(repo: Path, transcript: str | None) -> None:
    """A recorded seat of a session whose transcript is `transcript`."""
    changes(repo).mkdir(parents=True, exist_ok=True)
    data = {"session": "s-seat", "transcript": transcript}
    (changes(repo) / "seat.json").write_text(json.dumps(data), encoding="utf-8")


def open_batch(  # noqa: PLR0913 - keyword options of one prepared state
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    *titles: str,
    args: tuple[object, ...] = (),
    seat: bool = True,
    on: str = "claude",
) -> list[str]:
    """Open a batch of the titled CRs as the Foreman on the host `on`; returns the CR ids."""
    host(monkeypatch, on)
    folders = [prepared(repo, chantier, t) for t in titles]
    code, _, err = chantier("open", *map(str, folders), *FROM_AGENTS_MD, *args)
    assert code == 0, err
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    if seat:
        assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    return [c["id"] for c in record(repo)["crs"]]


def has(out: list[str], line: str) -> bool:
    """A role line, whatever escalation ends it."""
    return any(ln == line or ln.startswith(f"{line} escalation=") for ln in out)


def events(repo: Path) -> list[dict[str, Any]]:
    """The open batch's events, oldest first."""
    path = changes(repo) / "4-batch" / "events.jsonl"
    return [json.loads(x) for x in path.read_text("utf-8").splitlines()]


def open_bare(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, *args: object
) -> str:
    """Open a batch with no CR unless `args` names one (born paused); returns its id."""
    host(monkeypatch)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "uuid-chief")
    code, _, err = chantier("open", *args, *FROM_AGENTS_MD)
    assert code == 0, err
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    return str(record(repo)["id"])


DEAD = 2_000_000_000  # a PID no process has


def name_server(git_dir: Path, pid: int = 0, version: str = "9.9.9") -> None:
    """The `server` entry of `server.json`: of this process by default, else of a PID (`DEAD`)."""
    entry = {
        "pid": pid or os.getpid(),
        "host": "127.0.0.1",
        "port": 1,
        "version": version,
        "served": "x",
        "started": clock.now(),
    }
    state.modify(git_dir, lambda data: data.__setitem__(state.BOARD, entry))


def recorded_board(port: int = 4321) -> str:
    """A live Chantier Board on the record (this process's PID) with its keys; the read key."""
    home = Repo.find()
    board_key.load_or_create(home)
    state.write_board(home.git_dir, "127.0.0.1", port, "1", "x")
    return board_key.public_key(home)


def progress_links(out: list[str]) -> list[str]:
    """The addresses an output declares, each on its own line right under the instruction."""
    links = [out[i + 1] for i, x in enumerate(out) if x == start_lines.DECLARE]
    assert all(x.startswith("progress link: ") and x.endswith("#t3progress") for x in links), out
    assert len(links) == sum("#t3progress" in x for x in out), out
    return [x.removeprefix("progress link: ") for x in links]
