"""A board whose accept fails (Windows: `WinError 64`, a client gone before it was accepted, after
which asyncio closes the listening socket): it listens again at the same port, its open
connections kept; with the port taken meanwhile it says so and stops. The real server of
`test_server_api_ws.py`, one per case, the failure raised as the proactor reads the completion of
its own accept."""

from __future__ import annotations

import errno
import gc
import importlib
import json
import logging
import socket
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from api_client import settled
from test_board_stop import wait_until
from test_server_api_ws import OK, WAIT_S, Served, board, next_of

from chantier.board import binding
from chantier.board.api import times

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the proactor loop is Windows'")

SEAM = "0.2:1:0.3:1"


def knock(stub: Served) -> None:
    socket.create_connection(("127.0.0.1", stub.port), timeout=WAIT_S).close()


def fail_accepts(monkeypatch: pytest.MonkeyPatch, stub: Served, count: int) -> None:
    """The next `count` accepts fail as on Windows: asyncio's own `accept`, with the task it starts
    on the same future, and the OSError raised as the completion is read. The accept already
    waiting takes a client first; each failure then takes one `knock`."""
    IocpProactor = importlib.import_module("asyncio.windows_events").IocpProactor

    real = IocpProactor._register
    left = [count]

    def gone(*_: Any) -> Any:
        raise OSError(22, "The specified network name is no longer available", None, 64)

    def register(self: Any, ov: Any, obj: Any, callback: Any) -> Any:
        if left[0] and callback.__name__ == "finish_accept":
            left[0] -= 1
            callback = gone
        return real(self, ov, obj, callback)

    monkeypatch.setattr(IocpProactor, "_register", register)
    knock(stub)


def said(capsys: pytest.CaptureFixture[str]) -> Callable[..., str]:
    """Waits until stderr has held `text` `times` times, and gives all of it."""
    err: list[str] = [""]

    def wait(text: str, count: int = 1) -> str:
        def seen() -> bool:
            err[0] += capsys.readouterr().err
            return err[0].count(text) >= count

        wait_until(seen)
        return err[0]

    return wait


def test_after_a_failed_accept_the_port_serves_and_an_open_socket_still_gets_events(
    repo_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    wait = said(capsys)
    with board(repo_template, tmp_path / "proj", SEAM) as (stub, _):
        ws = stub.welcomed()
        args = {"project": stub.ctx.projects.home_id}
        ws.send(json.dumps({"t": "sub", "id": "p", "topic": "project", "args": args}))
        assert next_of(ws, "result")["status"] == OK
        first = next_of(ws, "event")
        fail_accepts(monkeypatch, stub, 1)
        knock(stub)
        wait("the board still listens")
        gc.collect()  # asyncio reports an unread task as it collects it
        assert not [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
        stub.welcomed().close()  # a new client, on the same port
        idea = stub.repo.changes / "1-inbox" / "idea" / "intake"
        idea.mkdir(parents=True)
        (idea / "request.md").write_text("an idea\n", encoding="utf-8")
        settled(stub.ctx)
        assert next_of(ws, "event", lambda f: f["rev"] != first["rev"])


def test_failures_in_a_row_keep_it_listening_and_it_then_stops_and_frees_its_port(
    repo_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(binding, "REOPEN_GAP_S", 0.05)
    monkeypatch.setattr(times, "STOP_GRACE_S", 0.3)
    wait = said(capsys)
    with board(repo_template, tmp_path / "proj", SEAM) as (stub, thread):
        fail_accepts(monkeypatch, stub, 4)
        for failure in range(1, 5):
            knock(stub)
            wait("the board still listens", failure)
        stub.welcomed().close()
        stub.ctx.stop()
        thread.join(WAIT_S)
        assert not thread.is_alive()
        binding._open("127.0.0.1", stub.port).close()


def test_a_port_taken_after_a_failed_accept_is_said_and_the_board_stops(
    repo_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    real = binding._open
    others: list[socket.socket] = []

    def taken(host: str, port: int) -> socket.socket:
        others.append(real(host, port))  # another program listens there first
        return real(host, port)

    monkeypatch.setattr(times, "STOP_GRACE_S", 0.3)
    wait = said(capsys)
    with board(repo_template, tmp_path / "proj", SEAM) as (stub, thread):
        monkeypatch.setattr(binding, "_open", taken)
        fail_accepts(monkeypatch, stub, 1)
        knock(stub)
        err = wait("the board stops")
        assert f"port {stub.port} cannot be listened on again" in err
        thread.join(WAIT_S)
        assert not thread.is_alive()
    for other in others:
        other.close()


def test_refusals_other_than_a_held_port_are_tried_five_times_and_the_board_stops(
    repo_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tries: list[int] = []

    def refused(host: str, port: int) -> socket.socket:
        tries.append(port)
        raise OSError(errno.ENOBUFS, "no buffer space")

    monkeypatch.setattr(binding, "REOPEN_GAP_S", 0.05)
    monkeypatch.setattr(times, "STOP_GRACE_S", 0.3)
    wait = said(capsys)
    with board(repo_template, tmp_path / "proj", SEAM) as (stub, thread):
        monkeypatch.setattr(binding, "_open", refused)
        fail_accepts(monkeypatch, stub, 1)
        knock(stub)
        err = wait("the board stops")
        assert "no buffer space): the board stops" in err
        thread.join(WAIT_S)
        assert not thread.is_alive()
    assert tries == [stub.port] * 5
