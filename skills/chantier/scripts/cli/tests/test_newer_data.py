"""Data written by a newer chantier: the causes of the server's finding (a higher version only), the
ops a board then refuses, and the banner of the web client and of `chantier live`."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from live_world import drawn, fed
from test_board_prs import Board
from test_server_api import board, call, http

from chantier import __version__
from chantier.board import key as keys
from chantier.board.api import ops, topics, ws
from chantier.board.state import _history
from chantier.clients.tui.link import Event
from chantier.core import batch_records, newer_data, records, waits
from chantier.forge import issues_file, journal
from chantier.store.folder import FolderStore
from chantier.summaries import store as summaries

__all__ = ["board"]

HIGHER, OK, CONFLICT = "99.0.0", 200, 409
WEB = Path(newer_data.__file__).parents[1] / "clients" / "web"

# `(file under the planning folder, its text for a number)`, and the reader the server has for it
Reader = Callable[[FolderStore, Path], Any]


def _issues(store: FolderStore, changes: Path) -> Any:
    return issues_file.read(SimpleNamespace(store=store, changes=changes))  # type: ignore[arg-type]


RECORDS: dict[str, tuple[str, Callable[[int], Any], int, Reader]] = {
    "journal": (
        journal.FILE,
        lambda n: {"v": n},
        journal.VERSION,
        journal.read,
    ),
    "batch record": (
        "5-archives/batches/batch-1.json",
        lambda n: {"schema": n},
        batch_records.SCHEMA,
        lambda s, d: batch_records.read_record(s, d / "5-archives/batches/batch-1.json"),
    ),
    "history": (
        "5-archives/batches/batch-1.json",
        lambda n: {"schema": n},
        batch_records.SCHEMA,
        _history,
    ),
    "waits": (
        f"CR-1/{waits.FILE}",
        lambda n: {"schema": n, "waits": []},
        waits.SCHEMA,
        lambda s, d: waits.read_file(s, d / "CR-1"),
    ),
    "issues": (issues_file.FILE, lambda n: {"schema": n}, issues_file.SCHEMA, _issues),
    "summary": (
        f"CR-1/{records.SUMMARY_FILE}",
        lambda n: {"schema": n},
        records.SUMMARY_SCHEMA,
        lambda s, d: summaries.read(s, d / "CR-1"),
    ),
}


def _put(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.mark.parametrize("kind", RECORDS)
def test_a_record_of_a_higher_schema_is_newer_data_and_no_other(tmp_path: Path, kind: str) -> None:
    name, content, known, read = RECORDS[kind]
    for number in (known - 1, known, known + 1):
        _put(tmp_path / name, json.dumps(content(number)))
        with contextlib.suppress(Exception):  # a record the reader then refuses still counts
            read(FolderStore(tmp_path), tmp_path)
        assert (newer_data.found() is not None) == (number > known), number
    assert f"{known + 1}" in newer_data.found()["cause"]  # type: ignore[index]


@pytest.mark.parametrize(
    ("version", "newer"),
    [("0.0.1", False), (__version__, False), (HIGHER, True), ("not one", False)],
)
def test_a_higher_version_of_the_batch_or_the_build_is_newer_data(
    tmp_path: Path, version: str, newer: bool
) -> None:
    path = tmp_path / "4-batch" / "batch.json"
    _put(path, json.dumps({"version": version}))
    with contextlib.suppress(Exception):
        records.read_batch_json(FolderStore(tmp_path), path)
    assert (newer_data.found() is not None) == newer
    newer_data.reset()
    init = tmp_path / "__init__.py"
    _put(init, f'__version__ = "{version}"\nOTHER = "a change at the same version"\n')
    newer_data.BuildCheck(init)(0.0)
    assert (newer_data.found() is not None) == newer


def test_versions_compare_as_numbers_and_the_build_is_read_at_most_every_minute(
    tmp_path: Path,
) -> None:
    assert newer_data.higher("0.17.10", "0.17.9")
    assert not newer_data.higher("1.0", "1.0.0")
    init = tmp_path / "__init__.py"
    _put(init, f'__version__ = "{__version__}"\n')
    check = newer_data.BuildCheck(init)
    check(0.0)
    _put(init, f'__version__ = "{HIGHER}"\n')
    check(newer_data.CHECK_EVERY_S - 1)
    assert newer_data.found() is None
    check(newer_data.CHECK_EVERY_S)
    assert newer_data.found() is not None


def _hello(b: Board, secret: str, client: str) -> None:
    async def receive() -> dict[str, Any]:
        frame = {"t": "hello", "protocol": 1, "client": client, "key": secret}
        return {"type": "websocket.receive", "text": json.dumps(frame)}

    async def sent(*_: object) -> None:
        pass

    conn = SimpleNamespace(
        ctx=b.ctx,
        ws=SimpleNamespace(receive=receive),
        close=sent,
        fault=sent,
        post=lambda _: None,
    )
    asyncio.run(ws._hello(conn, None))  # type: ignore[arg-type]


def test_a_newer_client_counts_with_the_private_key_only(board: Board) -> None:
    read = board.ctx.key.read_current()
    ignored = [
        (read, f"chantier-live/{HIGHER}"),
        (board.key, f"curl/{HIGHER}"),
        (board.key, f"chantier-live/{__version__}"),
    ]
    for secret, client in ignored:
        _hello(board, secret, client)
        head = {keys.HEADER: secret, "user-agent": client}
        assert http(board, "POST", "/api/v1/call/board.get", {}, key=False, **head)[0] == OK
        assert newer_data.found() is None, client
    assert call(board, "board.get")[1]["data"]["newer"] is None
    rev = topics._board(board.ctx, None, None)[0]  # type: ignore[index]
    _hello(board, board.key, f"chantier-live/{HIGHER}")
    first = newer_data.found()
    assert first is not None and first["cause"] == f"a client runs chantier-live/{HIGHER}"
    newer_data.reset()
    agent = {"user-agent": f"chantier-remote/{HIGHER}"}
    http(board, "POST", "/api/v1/call/board.get", {}, key=True, **agent)
    got = call(board, "board.get")[1]["data"]["newer"]  # sticky: nothing newer in this call
    assert got["cause"] == f"a client runs chantier-remote/{HIGHER}"
    assert (got["running"], bool(got["since"])) == (__version__, True)
    assert topics._board(board.ctx, None, rev)[1] is not None  # type: ignore[index]
    # the planning sync's op passes to its handler (which has no planning sync here); a write does
    # not
    assert "newer chantier" not in json.dumps(call(board, "plansync.sync")[1])
    status, said = call(board, "journal.rescan", {"project": board.id})
    assert status == CONFLICT and "newer chantier" in said["error"]


ALLOWED = {
    *("board.get", "project.state", "project.tree", "project.file", "costs.get", "prs.get"),
    "batch.times",
    *("dashboard.get", "journal.get", "config.get", "history.get", "griller.get", "griller.stop"),
    *("griller.end", "seats.register", "costs.recompute", "plansync.sync", "board.stop"),
}


@pytest.mark.parametrize("name", sorted(ops.HANDLERS))
def test_a_board_that_met_newer_data_refuses_every_op_that_writes(name: str) -> None:
    assert ops.newer_refusal(name) is None
    newer_data.note_client(f"chantier-live/{HIGHER}")
    if name in ALLOWED:
        assert ops.newer_refusal(name) is None
        return
    after = (
        "is read-only: restart it on the server's machine (chantier board --restart there)"
        if name == "cli.run"
        else "is read-only until it is restarted on the newer build (chantier board --restart)"
    )
    refused = ops.call(None, name, {}, "write")  # type: ignore[arg-type]  # before anything is read
    assert (refused.status, refused.error) == (
        CONFLICT,
        f"refused: data written by a newer chantier; this board ({__version__}) {after}",
    )


@pytest.mark.parametrize("width", [60, 140])
def test_live_says_first_that_the_data_is_newer(width: int) -> None:
    m = fed([0.0])
    assert m.newer() == [] and "newer data:" not in drawn(m, width)
    found = {"since": "x", "running": "0.15.0", "cause": "a client runs chantier-live/99.0.0"}
    lead = "newer data: Some data was written by a newer version of chantier."
    for data, remedy in (
        ({"version": "0.15.0", "newer": found}, "restart the board (chantier board --restart)"),
        ({"version": HIGHER, "newer": None}, "update chantier and restart Chantier Live."),
    ):
        m.feed(Event("board", "board", {**data, "projects": [{"id": "p"}]}, "2030-01-01T00:00:00Z"))
        out = drawn(m, width)
        assert out.startswith("newer data:"), out
        said = " ".join(out.split())
        assert lead in said and remedy in said and " ".join(m.newer()[0].split()) in said


def test_the_web_notice_holds_the_banner_only_when_the_board_says_so() -> None:
    header = (WEB / "js" / "ui" / "header.js").read_text("utf-8")
    assert "newer ? newerNotice(newer) : ''" in header
    assert "t('notice.newer', { running: newer.running })" in header and "newer.cause" in header
    for language in ("en", "fr"):
        assert "'notice.newer':" in (WEB / "js" / "i18n" / f"{language}.js").read_text("utf-8")
    assert "## The newer-data notice" in (WEB / "DESIGN.md").read_text("utf-8")
    assert "b?.newer" in (WEB / "js" / "core" / "refresh.js").read_text("utf-8")
