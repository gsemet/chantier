"""The line that tells a session to start its watcher, and the command it names.

The CLI never starts the watcher: each block it tells (streaming) or its end must wake the session
it is for, so it is that session's background task. The session is the Site Manager's, or, for a
running or paused batch that records this session as its Foreman (`foreman_batch`), the Foreman's.
A session that holds no watcher lock gets at most one line, the last of the output. The first case
that matches wins (`not_running_line`):

- a command run for a client of the Chantier Board, or a session that holds a watcher lock of the
  project: nothing;
- a session that holds a claim on an issue (its Griller): nothing;
- the batch's Foreman: the Foreman's line, whatever the seat;
- a session with no key: the Site Manager's line;
- `seat.json` cannot be read, or a seat with no transcript: the seat cannot be told, repair or take
  it first;
- no seat recorded: take the seat first;
- the seat is this session's: the Site Manager's line; another session's: nothing."""

from __future__ import annotations

import json
import os
import re

from chantier.board.projects import project_name
from chantier.core.errors import ChantierError
from chantier.core.files import rel_in
from chantier.core.records import BatchRecord, read_batch_json
from chantier.core.remote_wire import VIA_SERVER
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.forge import issue_claims, journal, lock, state
from chantier.plugin_files import cli_command, detect_host, own_transcript

NONE = "none"


def session_key() -> str:
    """This session's key for the watcher's lock: the host's session id kept to `[A-Za-z0-9-]`,
    else `none`. The planning sync (the watcher) and every reader use this one function."""
    try:
        host = detect_host()
    except ChantierError:  # no host known (a bare terminal): no session id either
        return NONE
    return re.sub(r"[^A-Za-z0-9-]", "", own_transcript(host) or "") or NONE


def holds_seat(transcript: str | None) -> bool:
    """The seat's transcript, kept as the watcher's key is, is this CLI run's own key."""
    kept = re.sub(r"[^A-Za-z0-9-]", "", transcript or "")
    return bool(kept) and kept == session_key()


DEV_PROJECT = "chantier"  # the project folder of chantier's own project in a planning surface


def dev_build(repo: Repo) -> tuple[str, str] | None:
    """The chantier dev session that holds its seat on this planning surface now, as (its session,
    its build): the surface's `chantier` project's `seat.json` names a session and a `build`, and
    that session's watcher lock is held now (a seat an ended session left behind claims nothing).
    None off a planning surface, and with no such seat."""
    if not repo.external:
        return None
    try:
        data = json.loads(
            (repo.surface_root / "projects" / DEV_PROJECT / "changes" / "seat.json").read_text(
                encoding="utf-8"
            )
        )
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    session, build = data.get("session"), data.get("build")
    transcript = re.sub(r"[^A-Za-z0-9-]", "", str(data.get("transcript") or ""))
    if not (isinstance(session, str) and session and isinstance(build, str) and build):
        return None
    if not transcript or transcript not in lock.watchers(repo.git_dir, DEV_PROJECT):
        return None
    return session, build


def other_dev_build(repo: Repo, own: str) -> tuple[str, str] | None:
    """`dev_build` when its build is not `own` (this process's `state.build_source()`): the guard
    that keeps another build from serving a surface a chantier dev session holds."""
    found = dev_build(repo)
    return found if found is not None and found[1] != own else None


def kept(value: str | None) -> str:
    """A transcript or session id kept to `[A-Za-z0-9-]`, as the watcher's key is."""
    return re.sub(r"[^A-Za-z0-9-]", "", value or "")


def open_record(repo: Repo) -> BatchRecord | None:
    """The batch running or paused, None with none, a closed one or an unreadable file."""
    path = repo.batches / "batch.json"
    if not repo.store.is_file(rel_in(repo.store.root, path)):
        return None
    try:
        d = read_batch_json(repo.store, path)
    except (OSError, ValueError, ChantierError):
        return None
    return d if d.status in ("running", "paused") else None


def records_foreman(d: BatchRecord | None, session: str | None = None) -> bool:
    """Whether the batch records this session (or `session`) as its Foreman: the batch's
    `foreman_transcript`, kept as the key is. Never with the key `none`, and never in a direct
    batch (`steering == "direct"`): the Site Manager steers it with its one watcher."""
    key = session_key() if session is None else session
    if d is None or d.steering == "direct":
        return False
    return key != NONE and kept(d.foreman_transcript) == key


def foreman_batch(repo: Repo) -> BatchRecord | None:
    """The running or paused batch that records this session as its Foreman, else None: what
    makes a `watch` run the Foreman's watcher, and the line it is told by the Foreman's."""
    d = open_record(repo)
    return d if records_foreman(d) else None


STREAM_HOSTS = frozenset({"claude"})  # the hosts whose reference runs the watcher streaming


def watch_command(repo: Repo, n: int, streaming: bool = False, seatless: bool = False) -> str:
    """The watcher's command from cursor `n`: streaming (`--stream`) when the watcher that prints
    it runs so (`streaming`), whatever the host, and on a host whose reference runs it so (Claude
    Code, through `Monitor`); else the plain form, with no host too. `seatless`: with `--no-seat`,
    the seatless watcher's own."""
    mode = " --no-seat" if seatless else ""
    return f"{cli_command(repo)} watch{mode} --after {n}" + _stream(streaming)


NO_SEAT_LINE = (
    "watch (no seat): for an isolated Griller, on the user's yes, in the background: {watch}"
)


def surface_watch_command(repo: Repo, streaming: bool = False, start: bool = False) -> str:
    """The surface watch's command; `start`: it may start the Board, on the user's yes."""
    board = " --start-board" if start else ""
    return f"{cli_command(repo, surface=True)} watch --surface{board}" + _stream(streaming)


def _stream(streaming: bool) -> str:
    try:
        stream = streaming or detect_host() in STREAM_HOSTS
    except ChantierError:  # no host known (a bare terminal): the plain form
        stream = False
    return " --stream" if stream else ""


def no_seat_line(repo: Repo, transcript: str | None) -> list[str]:
    """What `seat` adds for a session that does not hold the seat (`transcript`: the seat's) while
    no Chantier Board runs, so no planning sync either: the seatless watcher's command. A server
    with no
    live planning sync gets none: the watcher would only link to it."""
    if not repo.external or holds_seat(transcript):
        return []
    if any(state.live_entry(repo.git_dir, name) for name in (state.BOARD, state.PLANSYNC)):
        return []
    n = journal.last_seq(journal.read(repo.store, repo.changes)[0])
    return [NO_SEAT_LINE.format(watch=watch_command(repo, n, seatless=True))]


def other_sessions(repo: Repo, project: str) -> list[str]:
    """The sessions other than this one that hold a watcher of the project now."""
    me = session_key()
    return [s for s in lock.watchers(repo.git_dir, project) if s != me]


def board_clause(repo: Repo, version: str) -> str:
    """What the start line and `status` say of a live Chantier Board of another version, else
    nothing."""
    return state.other_version(state.live_entry(repo.git_dir, state.BOARD), version) or ""


def pull_command(repo: Repo, n: int) -> str:
    """The pull path: the journal's lines past `n`, with no process and no forge read."""
    return f"{cli_command(repo)} watch --once --after {n}"


_FOR_CHIEF = "watch: not running: for the Site Manager, "
_THEN = "start in the background: {watch}; after the user's no, at each user message: {pull}"
NOT_RUNNING = _FOR_CHIEF + _THEN
TAKE_SEAT_FIRST = _FOR_CHIEF + "take the seat first ({cli} seat take <session id>), then " + _THEN
SEAT_UNTOLD = (
    _FOR_CHIEF
    + "the seat cannot be told ({why}): repair or take it first (`help seat`), another "
    + "session's only on the user's word, then "
    + _THEN
)


def _watched(repo: Repo) -> bool:
    """A session whose watcher is held, or an issue's Griller (a live claim): it is not the
    seat's session nor a Foreman."""
    key = session_key()
    if key in lock.watchers(repo.git_dir, project_name(repo)):
        return True
    return key != NONE and bool(issue_claims.claimed(repo, key))


def not_running_line(repo: Repo) -> list[str]:
    """The line for a session whose watcher does not run, whatever the batch's status (a batch
    running, paused or none), else nothing. In the Foreman's session of a running or paused batch
    it names the Foreman's watcher, with no pull path, whatever the seat. Any other session reads
    the seat as the watcher's seat rule does (`watch_seat.seat_rule`): with no key, or holding the
    seat, the Site Manager's line; with no seat, or one that cannot be told, the line says so
    first; with another session's seat, none. A command that runs for a client of the surface
    server (`CHANTIER_VIA_SERVER`) prints none: this machine's watcher says nothing of that
    client's Site Manager. An issue's Griller (a live claim) gets none either."""
    if os.environ.get(VIA_SERVER):
        return []
    if _watched(repo):
        return []
    n = journal.last_seq(journal.read(repo.store, repo.changes)[0])
    if foreman_batch(repo) is not None:  # no user message to pull at: no pull-path clause
        return [
            "watch: not running: for the Foreman, start in the background: "
            + watch_command(repo, n)
        ]
    line, why = NOT_RUNNING, ""
    if session_key() != NONE:
        try:
            seat = read_seat(repo)
        except (ChantierError, OSError, ValueError):  # never fails the command that prints it
            line, why = SEAT_UNTOLD, "seat.json cannot be read"
        else:
            if seat is None:
                line = TAKE_SEAT_FIRST
            elif not kept(seat.transcript):
                line, why = SEAT_UNTOLD, "no session transcript recorded"
            elif not holds_seat(seat.transcript):
                return []  # the seat is another session's: this one needs no watcher
    return [
        line.format(
            cli=cli_command(repo),
            why=why,
            watch=watch_command(repo, n),
            pull=pull_command(repo, n),
        )
    ]
