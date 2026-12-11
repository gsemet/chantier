"""A stop of the board's server (`should_exit`, as `server.stop`) with a client that would keep it:
the real server of `test_server_api_ws.py`, one per case, and a raw socket as the client."""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from test_server_api_ws import HELLO, WAIT_S, Served, board

from chantier.board import key as keys
from chantier.board.api import times


def wait_until(done: Callable[[], object]) -> None:
    deadline = time.monotonic() + WAIT_S
    while not done() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert done()


def deaf_socket(stub: Served) -> socket.socket:
    """A WebSocket past `welcome` that reads nothing more, with more queued for it than the
    network holds: its close frame is never written."""
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    sock.settimeout(WAIT_S)
    sock.connect(("127.0.0.1", stub.port))
    head = (
        "GET /api/v1/ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
        "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
        f"{keys.HEADER}: {stub.key}\r\n\r\n"
    )
    sock.sendall(head.encode())
    answer = b""
    while b"\r\n\r\n" not in answer:  # the 101: a frame sent before it waits for more bytes
        answer += sock.recv(4096)
    hello = json.dumps(HELLO).encode()
    sock.sendall(bytes([0x81, 0x80 | len(hello), 0, 0, 0, 0]) + hello)  # a zero mask
    while b"welcome" not in answer:
        answer += sock.recv(4096)
    for _ in range(2):
        stub.ctx.sockets[0].post({"t": "tick", "now": "x" * (8 * 1024 * 1024)})
    time.sleep(0.2)
    return sock


def held_poll(stub: Served) -> socket.socket:
    """A long-poll held: it asks for a topic at the rev that stands."""
    revs: list[str] = []
    first = stub.ctx.push.subscribe("board", {}, lambda event: revs.append(event["rev"]))
    stub.ctx.push.unsubscribe(first)
    body = json.dumps({"subs": [{"key": "b", "topic": "board", "args": {}, "rev": revs[0]}]})
    head = (
        f"POST /api/v1/poll HTTP/1.1\r\nHost: x\r\n{keys.HEADER}: {stub.key}\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
    )
    sock = socket.create_connection(("127.0.0.1", stub.port), timeout=WAIT_S)
    sock.sendall((head + body).encode())
    wait_until(stub.ctx.push.watching)
    return sock


@pytest.mark.parametrize("client", [deaf_socket, held_poll])
def test_a_stop_ends_the_server_within_its_bound_whatever_a_client_does(
    client: Callable[[Served], socket.socket],
    repo_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(times, "STOP_GRACE_S", 0.3)
    # a long-poll held for 30 s, far past `WAIT_S`
    with board(repo_template, tmp_path / "proj", "0.2:30:5:1") as (stub, thread), client(stub):
        stub.ctx.stop()
        thread.join(WAIT_S)
        assert not thread.is_alive()
        # nor does a worker thread still hold a long-poll: the process would wait for it
        wait_until(lambda: not stub.ctx.push.watching())
