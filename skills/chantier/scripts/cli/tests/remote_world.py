"""A main machine with its Board, and other machines that logged in under a name, all in-process:
the client's HTTP call goes to the real op, and `cli.run`'s child runs `chantier` here."""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from api_client import call_op
from batch_helpers import batch_of, open_batch, record
from conftest import Chantier, sh
from test_board_prs import Board

from chantier import cli
from chantier.board import cli_run, key
from chantier.clients import remote
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo

ORIGIN = "git@gitlab.example.com:acme/demo.git"
BOARD_URL = "http://10.0.0.5:9000/"
COMMIT = ("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "--quiet")


def _child(command: list[str], **run: Any) -> subprocess.CompletedProcess[bytes]:
    """`cli.run`'s process, here: its folder, environment and stdin, its output captured."""
    out, err = io.StringIO(), io.StringIO()
    with pytest.MonkeyPatch.context() as m:
        m.chdir(run["cwd"])
        for name in set(os.environ) - set(run["env"]):
            m.delenv(name)
        for name, value in run["env"].items():
            m.setenv(name, value)
        m.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(run["input"]), encoding="utf-8"))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(command[3:])  # after `python -m chantier`
    return subprocess.CompletedProcess(
        command, code, out.getvalue().encode(), err.getvalue().encode()
    )


class Machine:
    """Another machine: its own clone, under another folder name, and its own profiles file."""

    def __init__(self, world: Remote, name: str) -> None:
        self.world, self.name = world, name
        base = world.tmp / name.lower()
        self.clone, self.config = base / "my-copy", base / "config"
        sh("git", "clone", "--quiet", str(world.source), str(self.clone))
        sh("git", "remote", "set-url", "origin", ORIGIN, cwd=self.clone)

    @contextlib.contextmanager
    def here(self, folder: Path | None = None) -> Iterator[None]:
        with self.world.monkeypatch.context() as m:
            m.chdir(folder or self.clone)
            m.setenv("CHANTIER_CONFIG_HOME", str(self.config))
            yield

    def run(self, *args: object) -> tuple[int, list[str], str]:
        with self.here():
            return self.world.chantier(*args)

    def login(self, *extra: str, read_only: bool = False) -> tuple[int, list[str], str]:
        secret = self.world.read_key if read_only else self.world.board.key
        link = f"{BOARD_URL}?k={secret}"
        project = self.world.repo.name
        return self.run("login", link, "--environment", self.name, "--project", project, *extra)

    def worktree(self, cr: str = "CR-101") -> Path:
        """The CR's worktree there, created as its Driver does."""
        entry = self.world.entry(cr)
        path = Path(entry["places"][self.name]["worktree"])
        if not path.is_dir():
            sh(
                "git",
                "worktree",
                "add",
                "--quiet",
                "-b",
                entry["branch"],
                str(path),
                cwd=self.clone,
            )
        return path

    def commit(self, name: str) -> str:
        path = self.worktree()
        (path / name).write_text("x\n", encoding="utf-8")
        sh("git", "add", name, cwd=path)
        sh(*COMMIT, "-m", name, cwd=path)
        return sh("git", "rev-parse", "HEAD", cwd=path)


class Remote:
    """The main machine: a running batch of one CR, served by its Board."""

    def __init__(
        self, repo: Path, tmp: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.repo, self.tmp, self.chantier, self.monkeypatch = repo, tmp, chantier, monkeypatch
        open_batch(repo, chantier, monkeypatch, "Widget")
        self.source = repo  # what another machine clones
        self.serve()

    def serve(self) -> None:
        """Serve the project's Board, its commands reached by the other machines."""
        repo, monkeypatch = self.repo, self.monkeypatch
        self.board = Board(repo, [], monkeypatch)
        self.read_key = key.public_key(Repo.find(readonly=True))
        monkeypatch.setattr(remote, "post", self._post)
        monkeypatch.setattr(
            cli_run,
            "subprocess",
            SimpleNamespace(run=_child, TimeoutExpired=subprocess.TimeoutExpired),
        )

    def _post(self, _: str, secret: str, op: str, body: dict[str, Any], __: float) -> remote.Reply:
        with self.monkeypatch.context() as m:
            m.chdir(self.repo)  # the Board serves the main machine's folder
            status, data = call_op(self.board.ctx, secret, op, body)
        access = "read" if secret == self.read_key else "write"
        if status == 200:  # noqa: PLR2004 - HTTP OK
            return remote.Reply(status, access, data, None)
        return remote.Reply(status, access, None, str(data.get("error")))

    def entry(self, cr: str = "CR-101") -> dict[str, Any]:
        return next(c for c in record(self.repo)["crs"] if c["id"] == cr)

    def take(self, *args: object) -> tuple[int, list[str], str]:
        return self.chantier("take", "CR-101", "--epoch", 1, *args)


def stacked_on(world: Remote, below: str) -> BatchRecord:
    """The record as a stack whose CR-101 sits on a CR-100 shipped at `below`."""
    d = batch_of(world.repo)
    d.mode, d.crs[0].status, d.crs[0].stacked = "stack", "working", True
    under = {"id": "CR-100", "order": 0, "status": "ready", "head": below, "branch": "below"}
    d.crs.insert(0, d.crs[0].model_copy(update={**under, "environment": None, "places": {}}))
    return d
