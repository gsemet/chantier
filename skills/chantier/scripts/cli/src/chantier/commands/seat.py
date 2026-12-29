"""`chantier foreman` and `chantier seat`.

`foreman transcript` records this session's own id whole when it ends with `:` followed by the
value given (T3 Code's `mcp:<uuid>` for `<uuid>`), so that the watcher's key and the record
agree.

On T3 Code, `foreman set` and `foreman transcript` record this session's own thread id, whatever
value is typed, and say so when the two differ. A command a Board runs for a profile records the
typed value.

`foreman set` from a session on another host moves the batch there (`host_move`)."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

from chantier.board.start_lines import recorded_progress_lines
from chantier.commands.arrival_line import arrival_lines
from chantier.commands.host_move import follow_claim, session_host
from chantier.commands.plansync_line import plansync_lines
from chantier.commands.session_title import chief_title
from chantier.core.batch import check_epoch, read_batch, require_epoch, resolve_batch
from chantier.core.clock import now
from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import write_json
from chantier.core.records import ClaimRecord, SeatRecord, chief_sessions
from chantier.core.remote_wire import VIA_SERVER
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.forge import state
from chantier.forge.autostart import holds_seat, no_seat_line, not_running_line, open_record
from chantier.host_rows import load_rows
from chantier.lifecycle.session import RenderedBatch
from chantier.lifecycle.stages import changes_lock
from chantier.plugin_files import detect_host, is_dev_mode, own_transcript


def foreman(args: argparse.Namespace) -> list[str]:
    repo = Repo.find()
    batch = resolve_batch(repo, args.batch)
    if args.action == "get":
        d = read_batch(repo, batch)
        return [f"{d.foreman or 'none'} epoch {d.foreman_epoch}"]
    if args.action == "set":
        if not args.value:
            raise ChantierError("foreman set <session-id> --epoch <n>", EXIT_USAGE)
        require_epoch(args.epoch, "foreman set <session-id> --epoch <n>")
    else:
        require_epoch(args.epoch, "foreman transcript <transcript id> --epoch <n>")
    with RenderedBatch(repo, batch, actor="foreman") as b:
        if args.action == "set":
            return _claim(repo, b, args)
        check_epoch(b, args.epoch)
        return _transcript(repo, b, args)


def _claim(repo: Repo, b: RenderedBatch, args: argparse.Namespace) -> list[str]:
    current = b.record.foreman_epoch
    if args.epoch != current + 1:  # one number per Foreman: the first to claim it runs it
        raise ChantierError(
            f"Foreman n°{args.epoch} of {b.id} cannot be claimed: the batch is at "
            f"Foreman n°{current}; stop now",
            EXIT_CONFLICT,
        )
    session = _claimed(args.value)
    b.record.foreman = session
    b.record.foreman_epoch = args.epoch
    b.record.foreman_transcript = None
    b.log("foreman", None, session=session, epoch=b.record.foreman_epoch)
    epoch = b.record.foreman_epoch
    out = [f"foreman {session} epoch {epoch}"]
    if session != args.value:
        out.append(_recorded_own(args.value))
    hosted, moved = follow_claim(repo, b)
    follow = (
        "next: read whole the brief your prompt names, if not done yet; with no such prompt (you "
        f"steer in direct mode), run $CHANTIER brief foreman --batch {b.id} --epoch {epoch} "
        "and read its file whole"
    )
    if moved:
        follow += (
            f"; if the brief's `=== host rows:` line does not name {moved}, run $CHANTIER brief "
            f"foreman --batch {b.id} --epoch {epoch} again and read its file whole"
        )
    return [*out, *hosted, follow]


def _recorded_own(typed: str) -> str:
    return f"recorded this session's own thread id ($T3CODE_THREAD_ID), not {typed}"


def _claimed(typed: str) -> str:
    """The id `foreman set` and `foreman transcript` record: on T3 Code, this session's own
    thread id when the host gives one, else `typed`. Under a Board (a profile's command) the
    environment is not the typing session's: `typed`."""
    if os.environ.get(VIA_SERVER):
        return typed
    try:
        host = detect_host()
    except ChantierError:  # no host known (a bare terminal): nothing to compare with
        return typed
    return (own_transcript(host) if host == "t3code" else None) or typed


def _whole_id(value: str, claimed: str | None) -> str:
    """This session's own id when it ends with `:` followed by `value`, else `value`, as with no
    host or no session id. A record that already holds `value` is not corrected."""
    if claimed == value:
        return value
    try:
        own = own_transcript(detect_host())
    except ChantierError:  # no host known (a bare terminal): nothing to compare with
        return value
    return own if own and own.endswith(f":{value}") else value


def _transcript(repo: Repo, b: RenderedBatch, args: argparse.Namespace) -> list[str]:
    if not args.value:
        raise ChantierError("foreman transcript <transcript id>", EXIT_USAGE)
    claimed = b.record.foreman_transcript
    own = _claimed(args.value)  # a record that holds the typed value is left as it is
    value = args.value if claimed == args.value else _whole_id(own, claimed)
    if claimed and claimed != value:
        # One number, one Foreman: a second session that starts as Foreman must not take over.
        raise ChantierError(
            f"Foreman n°{b.record.foreman_epoch} of {b.id} is already run "
            f"by transcript {claimed}; stop now",
            EXIT_CONFLICT,
        )
    b.record.foreman_transcript = value
    if value not in b.record.foreman_transcripts:  # a relay keeps the earlier ones
        b.record.append("foreman_transcripts", value)
    claims = b.record.foreman_claims
    if not claims or claims[-1].transcript != value:
        # each steering stint is priced from its claim to the next one, a returning session too
        host = session_host() or b.record.host
        b.record.append("foreman_claims", ClaimRecord(transcript=value, since=now(), host=host))
    out = [f"transcript {value}"]
    if own != args.value and value == own:
        out.append(_recorded_own(args.value))
    watch: list[str] = []
    chief = b.record.chief_transcript
    if b.record.steering == "direct" and chief and value != chief:
        b.record.steering = "foreman"  # a Foreman took the batch over from the Chief of Staff
        b.log("steering", None, steering="foreman", transcript=value)
    elif b.record.steering == "foreman" and chief and value == chief:
        b.record.steering = "direct"  # the Chief of Staff took the batch over from its Foreman
        b.log("steering", None, steering="direct", transcript=value)
        n = b.record.foreman_epoch
        out.append(f"steering direct: the Chief of Staff steers {b.id} as Foreman n°{n}")
        watch = not_running_line(repo)
    b.log("foreman-transcript", None, transcript=value)
    return out + _batch_link(repo) + watch


def _batch_link(repo: Repo) -> list[str]:
    """The progress link lines of a taken seat or steering, with a batch running or paused."""
    return recorded_progress_lines(repo) if open_record(repo) is not None else []


def _own_watch_line(repo: Repo, transcript: str | None) -> list[str]:
    """The `watch: not running` line (`not_running_line`) when the seat's transcript, kept as the
    watcher's key is, is this CLI run's own key (the seat is this session's) and no watcher of it
    runs: `seat get` and `seat take` print none otherwise."""
    return not_running_line(repo) if holds_seat(transcript) else []


def _get(repo: Repo) -> list[str]:
    held = read_seat(repo)
    if not held:
        shown = [*plansync_lines(repo), *no_seat_line(repo, None), *arrival_lines(repo)]
        return ["seat none", *shown]
    return [
        f"seat {held.session} env {held.env or 'unknown'} "
        f'title "{held.title or ""}" link {held.link or "unknown"}',
        f"transcript {held.transcript or 'unknown'}",
        *_own_watch_line(repo, held.transcript),
        *plansync_lines(repo),
        *no_seat_line(repo, held.transcript),
        *arrival_lines(repo),
    ]


def _leave(repo: Repo, path: Path, session: str) -> list[str]:
    held = read_seat(repo)
    if not held:
        return ["seat none"]
    if held.session != session:
        raise ChantierError(f"the seat is held by {held.session}", EXIT_PRECONDITION)
    path.unlink()
    return ["seat none"]


def _record_transcript(repo: Repo, transcript: str) -> list[str]:
    """The batch's files exist until `close`: it is the (single) non-closed batch."""
    lines = []
    for batch_id in repo.batch_ids():
        with RenderedBatch(repo, batch_id, actor="chief-of-staff") as b:
            if transcript != b.record.chief_transcript:
                _set_chief(b, transcript)
                lines.append(f"{b.id}: Chief of Staff transcript {transcript}")
    return lines


def _set_chief(b: RenderedBatch, transcript: str) -> None:
    seen = chief_sessions(b.record)  # before the old one is replaced
    if transcript not in seen:
        seen.append(transcript)
    b.record.chief_transcript = transcript
    b.record.chief_transcripts = seen
    b.log("chief", None, transcript=transcript)


_BARE = re.compile(r"[\w./:-]+")  # a word neither a POSIX shell nor PowerShell reads into
# each ends a single-quoted PowerShell string
_APOSTROPHES = "'\u2018\u2019\u201a\u201b"
# each is read, by one of the two shells, between double quotes
_READ_IN_DOUBLE = '"$`\\!\u201c\u201d\u201e'


def _pieces(value: str) -> list[str]:
    """`value` as the quoted pieces of one word that a POSIX shell and PowerShell read alike:
    double quotes when nothing is read between them, else single quotes with each run of
    apostrophes between double quotes."""
    if _BARE.fullmatch(value):
        return [value]
    if not set(value) & set(_READ_IN_DOUBLE):
        return [f'"{value}"']
    parts = re.split(f"([{_APOSTROPHES}]+)", value)
    return [f'"{p}"' if i % 2 else f"'{p}'" for i, p in enumerate(parts) if p]


def _option(flag: str, value: str) -> str:
    """PowerShell joins several quoted pieces into one argument only after a bare start."""
    pieces = _pieces(value)
    return flag + ("=" if len(pieces) > 1 else " ") + "".join(pieces)


def _title_lines(repo: Repo, host: str, args: argparse.Namespace) -> list[str]:
    """A `seat take` with no title: the exact one, the host's means to rename, and the same take
    with it (`--env` and `--link` kept: a take writes the whole record)."""
    title = chief_title(repo, args.env)
    (row,) = [r for r in load_rows(host) if r.capability == "set-own-title"]
    words = ["".join(_pieces(args.session))]
    words += [_option("--env", args.env)] if args.env else []
    words += [_option("--title", title)]
    # Windows PowerShell 5.1 drops a `"` it passes to a program: a markdown link reads `&quot;`
    words += [_option("--link", args.link.replace('"', "&quot;"))] if args.link else []
    return [
        f'title: none given; this session\'s title is "{title}"',
        "rename it now ($CHANTIER host set-own-title): " + row.means[0].replace("<title>", title),
        f"then: $CHANTIER seat take {' '.join(words)}",
    ]


def _take(repo: Repo, path: Path, args: argparse.Namespace) -> list[str]:
    held = read_seat(repo)
    if held and held.session not in (args.session, args.over):
        raise ChantierError(
            f"the seat is held by {held.session} "
            f"({held.link or 'unknown'}): take it over only on the "
            f"user's word, with --over {held.session}",
            EXIT_PRECONDITION,
        )
    host = detect_host()
    transcript = own_transcript(host)
    record = SeatRecord(
        session=args.session,
        transcript=transcript,
        env=args.env,
        title=args.title or None,
        link=args.link,
        **({"build": state.build_source()} if is_dev_mode(repo) else {}),
    )
    write_json(path, record.to_data())
    return [
        f"seat {args.session}",
        *(_record_transcript(repo, transcript) if transcript else []),
        *([] if args.title else _title_lines(repo, host, args)),
        *_batch_link(repo),
        *_own_watch_line(repo, transcript),
        *plansync_lines(repo),
    ]


def seat(args: argparse.Namespace) -> list[str]:
    """The repository's Chief of Staff session: it records a session and refuses a silent
    take-over; who may take it is the cards' to say."""
    repo = Repo.find()
    path = repo.changes / "seat.json"
    if args.action == "get":
        return _get(repo)
    if not args.session:
        raise ChantierError(f"seat {args.action} <session-id>", EXIT_USAGE)
    with changes_lock(repo):
        if args.action == "leave":
            return _leave(repo, path, args.session)
        lines = _take(repo, path, args)
    # outside the lock: the told mark takes the same, non-re-entrant lock
    return [*lines, *arrival_lines(repo)]
