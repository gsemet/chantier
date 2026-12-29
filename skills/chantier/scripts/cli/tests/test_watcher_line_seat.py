"""The `watch: not running` line by the seat, finding 8 (the seat named before the watcher) followed
to the end, and finding 7: `foreman transcript` records the session's own id whole, so the
Foreman's session gets the Foreman's line and watcher (CR-566). With them, the progress link a
T3 Code session declares: the outputs that hold it."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import (
    DEAD,
    FROM_AGENTS_MD,
    events,
    host,
    open_batch,
    prepared,
    progress_links,
    record,
    recorded_board,
    write_seat,
)
from conftest import Chantier
from test_board_running import _prepare_board
from test_watcher_autostart import _paused
from watch_fakes import FakeBoard, served, serving

from chantier import cli
from chantier.board import start_lines
from chantier.core.errors import EXIT_CONFLICT, EXIT_USAGE
from chantier.core.remote_wire import VIA_SERVER
from chantier.core.repo import Repo
from chantier.forge import autostart, feed, journal, state
from chantier.forge.watch import END, SEAT, Watch
from chantier.plugin_files import cli_command

ME, OTHER = "s-me", "s-other"
VAR = "CLAUDE_CODE_SESSION_ID"
CHIEF = "watch: not running: for the Chief of Staff, "
UUID = "5f0c2d4e-1111-2222-3333-444455556666"
HEX = "0123456789abcdef0123456789abcdef"

# (case, the seat's transcript, "none" for no seat or a raw file, the line said)
SEAT_CASES = [
    ("foreman-with-another-s-seat", OTHER, "foreman"),
    ("no-session-key", OTHER, "plain"),
    ("bad-json", "raw:{not json", "seat.json cannot be read"),
    ("wrong-types", 'raw:{"session": ["x"]}', "seat.json cannot be read"),
    ("read-error", ME, "seat.json cannot be read"),
    ("no-seat", "none", "take"),
    ("seat-with-no-transcript", None, "no session transcript recorded"),
    ("seat-with-an-empty-transcript", "", "no session transcript recorded"),
    ("seat-held", ME, "plain"),
    ("another-s-seat", OTHER, None),
]


@pytest.mark.parametrize("case", SEAT_CASES, ids=[c[0] for c in SEAT_CASES])
def test_the_line_by_the_seat(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: tuple[Any, ...]
) -> None:
    name, transcript, said = case
    host(monkeypatch)
    monkeypatch.setenv(VAR, "" if name == "no-session-key" else ME)
    if said == "foreman":
        monkeypatch.setenv(VAR, OTHER)  # the batch's Chief of Staff, else the claim goes direct
        open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
        assert chantier("foreman", "set", "s-foreman", "--epoch", 1)[0] == 0
        monkeypatch.setenv(VAR, ME)
        assert chantier("foreman", "transcript", ME, "--epoch", 1)[0] == 0
    if transcript is not None and transcript.startswith("raw:"):
        write_seat(repo, None)
        path = repo / ".agents" / "changes" / "seat.json"
        path.write_text(transcript.removeprefix("raw:"), encoding="utf-8")
    elif transcript != "none":
        write_seat(repo, transcript)
    if name == "read-error":

        def unreadable(_repo: Repo) -> None:
            raise OSError("no access")

        monkeypatch.setattr(autostart, "read_seat", unreadable)
    found = Repo.find()
    n = journal.last_seq(journal.read(found.store, found.changes)[0])
    program = cli_command(found)
    watch = f"{program} watch --after {n} --stream"
    tail = (
        f"start in the background: {watch}; after the user's no, at each user message: "
        f"{program} watch --once --after {n}"
    )
    if said is None:
        expected = []
    elif said == "foreman":
        expected = [f"watch: not running: for the Foreman, start in the background: {watch}"]
    elif said == "plain":
        expected = [CHIEF + tail]
    elif said == "take":
        take = f"take the seat first ({program} seat take <session id>), then "
        expected = [CHIEF + take + tail]
    else:
        expected = [
            f"{CHIEF}the seat cannot be told ({said}): repair or take it first (`help seat`), "
            f"another session's only on the user's word, then {tail}"
        ]
        assert "seat take" not in expected[0]
    assert autostart.not_running_line(found) == expected


def test_open_with_no_seat_names_the_seat_first_and_that_watcher_then_starts(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    monkeypatch.setenv(VAR, ME)
    folder = prepared(repo, chantier, "Alpha")
    code, out, err = chantier("open", str(folder), *FROM_AGENTS_MD)
    assert code == 0, err
    last = out[-1]
    assert last.startswith(f"{CHIEF}take the seat first (")
    assert last.index(" seat take <session id>)") < last.index(" watch --after ")
    command = re.search(r" watch --after (\d+) --stream;", last)
    assert command is not None
    assert chantier("seat", "take", "s-chief")[0] == 0
    found = Repo.find()
    board = FakeBoard(found, starts=serving)
    w = Watch(found, int(command[1]), board=board)
    w.start()  # `Ended` (no seat for the project) would be raised here
    w.close()
    assert board.spawned == [[*feed.board_argv(found, "s-chief")]]


# (host, this session's own id, the value given, the value recorded)
CLAIMS = [
    ("t3code", f"mcp:{UUID}", UUID, f"mcp:{UUID}"),
    ("t3code", f"mcp:launch:{HEX}", HEX, f"mcp:launch:{HEX}"),
    ("t3code", f"mcp:{UUID}", f"mcp:{UUID}", f"mcp:{UUID}"),
    ("t3code", f"mcp:{UUID}", "s-unrelated", f"mcp:{UUID}"),  # T3 Code: its own, whatever typed
    ("t3code", f"mcp:{UUID}", UUID[9:], f"mcp:{UUID}"),
    ("claude", UUID, UUID, UUID),
    ("copilot", UUID, UUID, UUID),
    ("claude", None, UUID, UUID),  # no session id
    (None, None, UUID, UUID),  # no host
]
OWN_VARS = {"t3code": "T3CODE_THREAD_ID", "claude": VAR, "copilot": "COPILOT_AGENT_SESSION_ID"}


@pytest.mark.parametrize("case", CLAIMS)
def test_foreman_transcript_records_the_session_s_own_id_whole(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: tuple[str | None, ...]
) -> None:
    name, own, given, recorded = case
    assert given is not None and recorded is not None
    open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    assert chantier("foreman", "set", "s-foreman", "--epoch", 1)[0] == 0
    write_seat(repo, "mcp:another-thread")
    for var in ("CHANTIER_HOST", "CLAUDE_CODE_ENTRYPOINT", *OWN_VARS.values()):
        monkeypatch.delenv(var, raising=False)
    if name is not None:
        monkeypatch.setenv("CHANTIER_HOST", name)
        if own is not None:
            monkeypatch.setenv(OWN_VARS[name], own)
    for _ in range(2):  # a repeat with the same value is accepted
        code, out, err = chantier("foreman", "transcript", given, "--epoch", 1)
        assert code == 0 and out[0] == f"transcript {recorded}", err
        told = [] if recorded == given else [NOT_OWN.replace("s-typed", given)]
        assert [ln for ln in out if ln.startswith("recorded ")] == told
        assert out[1 : len(told) + 1] == told
    data = record(repo)
    assert data["foreman_transcript"] == recorded
    assert data["foreman_transcripts"] == [recorded]
    assert [c["transcript"] for c in data["foreman_claims"]] == [recorded]
    found = Repo.find()
    if own is None or autostart.kept(recorded) != autostart.session_key():
        return
    (line,) = autostart.not_running_line(found)
    assert line.startswith("watch: not running: for the Foreman, start in the background: ")
    assert line.endswith(" --stream") == (name == "claude")
    w = Watch(found, 0, board=served(found))
    assert w.foreman == data["id"]
    w.start()
    got = [w.poll(0.0), w.poll(600.0)]
    w.close()
    assert SEAT not in got and END not in got


NOT_OWN = "recorded this session's own thread id ($T3CODE_THREAD_ID), not s-typed"
MODEL_WARNING = (
    "warning: no user file sets a model for any role on {}: the shipped lists apply "
    "($CHANTIER models shows them)"
)
# (case, host, this session's own id, the value given to `foreman set`, the value recorded)
SETS = [
    ("the-same", "t3code", f"mcp:{UUID}", f"mcp:{UUID}", f"mcp:{UUID}"),
    ("another", "t3code", f"mcp:{UUID}", "s-typed", f"mcp:{UUID}"),
    ("no-own-id", "t3code", "", "s-typed", "s-typed"),
    ("under-a-board", "t3code", f"mcp:{UUID}", "s-typed", "s-typed"),  # a profile's command
    ("claude", "claude", UUID, "s-typed", "s-typed"),
    ("copilot", "copilot", UUID, "s-typed", "s-typed"),
    ("no-host", None, None, "s-typed", "s-typed"),
]


def _foremen(repo: Path) -> list[str]:
    """The sessions of the batch's `foreman` events."""
    return [e["session"] for e in events(repo) if e["kind"] == "foreman"]


@pytest.mark.parametrize("case", SETS, ids=[c[0] for c in SETS])
def test_foreman_set_records_the_t3code_thread_id(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: tuple[str | None, ...]
) -> None:
    name, hosted, own, given, recorded = case
    open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    for var in ("CHANTIER_HOST", "CLAUDE_CODE_ENTRYPOINT", *OWN_VARS.values()):
        monkeypatch.delenv(var, raising=False)
    if hosted is not None and own is not None:
        monkeypatch.setenv("CHANTIER_HOST", hosted)
        monkeypatch.setenv(OWN_VARS[hosted], own)
    if name == "under-a-board":
        monkeypatch.setenv(VIA_SERVER, "1")
    code, out, err = chantier("foreman", "set", given, "--epoch", 2)
    assert code == EXIT_CONFLICT and not out, err
    assert record(repo)["foreman"] is None and not _foremen(repo)
    code, out, err = chantier("foreman", "set", given, "--epoch", 1)
    assert code == 0, err
    said = [] if recorded == given else [NOT_OWN]
    if hosted == "t3code" and name != "under-a-board":  # a `claude` batch: it moves with it
        said.append("host: batch-01 moved from claude to t3code")
        said.append(MODEL_WARNING.format("t3code"))
    elif hosted == "copilot":
        said.append("host: batch-01 stays on claude: a batch does not move to or from copilot")
    assert out[:-1] == [f"foreman {recorded} epoch 1", *said]
    assert out[-1].startswith("next: ")
    assert record(repo)["foreman"] == recorded
    assert _foremen(repo) == [recorded]


def test_a_record_that_holds_the_bare_id_is_left_as_it_is(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Alpha", seat=False)
    assert chantier("foreman", "set", "s-foreman", "--epoch", 1)[0] == 0
    assert chantier("foreman", "transcript", UUID, "--epoch", 1)[0] == 0
    host(monkeypatch, "t3code")
    monkeypatch.setenv("T3CODE_THREAD_ID", f"mcp:{UUID}")
    code, out, err = chantier("foreman", "transcript", UUID, "--epoch", 1)
    assert code == 0 and out[0] == f"transcript {UUID}", err
    assert record(repo)["foreman_transcript"] == UUID


DECLARING = [
    "open",
    "open-empty",
    "seat-take",
    "seat-take-paused",
    "transcript",
    "transcript-paused",
]
SILENT = [
    "seat-take-no-batch",
    "status",
    "next",
    "take",
    "seat-get",
    "seat-leave",
    "foreman-set",
]


def _on_t3code(
    repo: Path, chantier: Chantier, mp: pytest.MonkeyPatch, command: str
) -> tuple[object, ...]:
    """The state `command` runs in on T3 Code, and its arguments."""
    host(mp, "t3code")
    if command == "open":
        return ("open", str(prepared(repo, chantier, "Alpha")), *FROM_AGENTS_MD)
    if command == "open-empty":
        return ("open", *FROM_AGENTS_MD)
    if command == "seat-take-no-batch":
        return ("seat", "take", "s-chief")
    cr = open_batch(repo, chantier, mp, "Alpha", on="t3code")[0]
    if command.endswith("-paused") or command == "take":
        _paused(repo, chantier, mp)
    if command in ("seat-get", "seat-leave"):
        assert chantier("seat", "take", "s-chief")[0] == 0
    what = command.removesuffix("-paused")
    return {
        "seat-take": ("seat", "take", "s-chief"),
        "transcript": ("foreman", "transcript", "uuid-foreman", "--epoch", 1),
        "status": ("status",),
        "next": ("next",),
        "take": ("take", cr, "--epoch", 1),
        "seat-get": ("seat", "get"),
        "seat-leave": ("seat", "leave", "s-chief"),
        "foreman-set": ("foreman", "set", "s-next", "--epoch", 2),
    }[what]


@pytest.mark.parametrize("command", DECLARING + SILENT)
def test_on_t3code_only_these_outputs_declare_the_progress_link(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    read = recorded_board()
    argv = _on_t3code(repo, chantier, monkeypatch, command)
    code, out, err = chantier(*argv)
    assert code == 0, err
    link = f"http://127.0.0.1:4321/?k={read}&p={repo.name}#t3progress"
    assert progress_links(out) == ([link] if command in DECLARING else [])
    if command == "open":
        assert out[-1].startswith("watch: not running")


@pytest.mark.parametrize("why", ["no-board", "dead-board", "no-read-key", "via-server"])
def test_on_t3code_with_no_link_to_give_the_output_is_as_before_and_no_error(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, why: str
) -> None:
    recorded_board()
    argv = _on_t3code(repo, chantier, monkeypatch, "seat-take")
    assert chantier(*argv)[0] == 0  # the first take marks what it tells once
    whole = chantier(*argv)[1]
    (link,) = progress_links(whole)
    git_dir = Repo.find().git_dir
    if why == "no-board":
        state.modify(git_dir, lambda data: data.pop("board"))
    elif why == "dead-board":
        state.modify(git_dir, lambda data: data["board"].update(pid=DEAD))
    elif why == "no-read-key":
        state.modify(git_dir, lambda data: data.pop("read_key"))
    else:  # run for a client: it prints no watcher line either
        monkeypatch.setenv("CHANTIER_VIA_SERVER", "1")
        whole = [x for x in whole if not x.startswith("watch:")]
    code, out, err = chantier(*argv)
    assert code == 0, err
    assert out == [x for x in whole if x not in (start_lines.DECLARE, f"progress link: {link}")]


def test_the_ten_line_cut_of_an_open_keeps_both_lines_and_the_watcher_line(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorded_board()
    host(monkeypatch, "t3code")
    folders = [str(prepared(repo, chantier, f"CR number {n}")) for n in range(6)]
    code, out, err = chantier("open", *folders, *FROM_AGENTS_MD)
    assert code == 0, err
    assert len(out) == cli.MAX_LINES and any("more lines" in x for x in out)
    assert len(progress_links(out)) == 1 and out[-1].startswith("watch: not running")


HOSTS: dict[str, tuple[dict[str, str], bool]] = {  # its environment, and whether it declares
    "t3code": ({"T3CODE_THREAD_ID": "mcp:thread"}, True),
    "named-t3code": ({"CHANTIER_HOST": "t3code"}, True),
    "claude": ({"CLAUDE_CODE_ENTRYPOINT": "cli"}, False),
    "copilot": ({"COPILOT_CLI": "1"}, False),
    "bare-terminal": ({}, False),
}


@pytest.mark.parametrize("command", ["open", "board"])
@pytest.mark.parametrize("name", HOSTS)
def test_the_host_matrix_of_the_progress_link(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, name: str, command: str
) -> None:
    env, declares = HOSTS[name]
    if command == "board":
        _prepare_board(repo, chantier, monkeypatch, (False, None, None))
        argv: tuple[str, ...] = ("board", "--port", "0")
    else:
        recorded_board()
        argv = ("open", *FROM_AGENTS_MD)
    for var, value in env.items():
        monkeypatch.setenv(var, value)
    code, out, err = chantier(*argv)
    if command == "open" and not env:  # an `open` needs a host, with or without a link
        assert (code, out) == (EXIT_USAGE, []) and "cannot tell the host" in err
        return
    assert code == 0, err
    assert len(progress_links(out)) == declares
