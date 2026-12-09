"""The watcher's lines of `status`: the forge hub's, and the watchers of this project."""

from __future__ import annotations

from typing import Any

from chantier import __version__
from chantier.board.crs import followed_pr
from chantier.board.projects import project_name
from chantier.core.clock import age_minutes
from chantier.core.ended import ENDED
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.hub import autostart, batch_prs, journal, lock, state
from chantier.hub import times as hub_times
from chantier.launch import is_chantier_project
from chantier.plugin_files import is_dev_checkout

STALE_CYCLES = 3  # a last read older than this many cycles is stale (taken for the owner)
STALE = "; its last read of the forge is {at}, so a merge since then is not shown here"
MISSED = (
    "forge hub: {cr} {pr} merged on the forge at {at} in the hub's last read, the journal has no "
    "merged line for it; for the steering session: {then}"
)


def watch_lines(repo: Repo, d: BatchRecord) -> list[str]:
    """The hub's line (for the batch the hub follows only: running, or paused with open PRs, as
    `batch_prs.followed_batch` tells), then the watcher's: this session's pull command when it
    runs, one line per watcher of another session (its end wakes that session, not this one), the
    board's version when it is not this CLI's. When none of this session runs, `status` ends with
    `not_running_line`'s line, if it has one for this session: the Foreman's, or the Chief of
    Staff's (after the seat, when none is recorded or it cannot be told); none while another
    session holds the seat."""
    followed = d.status == "running" or (d.status == "paused" and batch_prs.to_read(d))
    lines = hub_lines(repo, d) if followed else []
    project = project_name(repo)
    if autostart.session_key() in lock.watchers(repo.git_dir, project):
        last = journal.last_seq(journal.read(repo.store, repo.changes)[0])
        pull = f"pull path: {autostart.pull_command(repo, last)}"
        if why := unsubscribed(repo):
            lines.append(
                f"watch: this session's watcher runs but is not subscribed to the forge hub "
                f"({why}); for the Chief of Staff: stop the stray server if one runs, run serve "
                f"--restart, then start the watcher again; {pull}"
            )
        else:
            lines.append(f"watch: this session's watcher runs; {pull}")
    if (f := foreman_line(repo, d)) is not None:
        lines.append(f)
    lines += [
        f"watch: session {s} runs a watcher too; its end wakes that session, not this one"
        for s in autostart.other_sessions(repo, project)
    ]
    return lines + board_lines(repo)


def unsubscribed(repo: Repo) -> str | None:
    """Why a watcher that runs is not what the forge hub observes, from the record alone: no hub
    runs, the hub sees no subscriber (the watcher is linked to another process), or the recorded
    server is not the hub's process. None when the hub observes."""
    hub = state.live_entry(repo.git_dir, state.HUB)
    if hub is None:
        return "no forge hub runs"
    server = state.live_entry(repo.git_dir, state.SERVER)
    if server is not None and server.get("pid") != hub.get("pid"):
        return f"the recorded server is PID {server.get('pid')}, the hub's is PID {hub.get('pid')}"
    if hub.get("idle"):
        return f"the hub, PID {hub.get('pid')}, sees no subscriber"
    return None


def foreman_line(repo: Repo, d: BatchRecord) -> str | None:
    """In the session of a running or paused batch in Foreman mode that is not the Foreman's
    (the Chief of Staff's): whether the Foreman's session holds a watcher of the project."""
    if d.status not in ("running", "paused") or not d.foreman_transcript:
        return None
    if d.steering == "direct":  # no Foreman's watcher in direct mode
        return None
    foreman = autostart.kept(d.foreman_transcript)
    if not foreman or foreman == autostart.session_key():
        return None
    runs = foreman in lock.watchers(repo.git_dir, project_name(repo))
    return "foreman watch: running" if runs else "foreman watch: not running"


def board_lines(repo: Repo) -> list[str]:
    """One line when the board that serves this surface is live and of another version."""
    found = autostart.board_clause(repo, __version__)
    if not found:
        return [c] if (c := foreign_build_clause(repo)) else []
    return [
        f"board: chantier {found} serves this surface, this is chantier {__version__}: it "
        "serves the watcher as that version; for the Chief of Staff: tell the user once to "
        "restart it"
    ]


def foreign_build_clause(
    repo: Repo, version: str = __version__, record: dict[str, Any] | None = None
) -> str:
    """In the dev mode only: what is said of the live `server` entry (or `record`) of this
    version that runs another build than this checkout's, else nothing. No advice."""
    if not (is_dev_checkout() and is_chantier_project(repo)):
        return ""
    if record is None:
        record = state.live_entry(repo.git_dir, state.SERVER)
    found = state.other_build(record, version, state.build_source())
    if not found:
        return ""
    if found == state.UNKNOWN:
        return (
            f"board runs a build of chantier {version} older than this notice "
            "(source unknown), not this checkout's"
        )
    return f"board runs another build of chantier {version} ({found}), not this checkout's"


def hub_lines(repo: Repo, d: BatchRecord) -> list[str]:
    """For the batch the hub follows: the hub's line, with `STALE` when its last read of this
    project is absent (no hub, idle, none yet) or older than `STALE_CYCLES` cycles, then one
    `MISSED` line per CR of its last read's `merged` that the record holds open and the journal
    holds no `merged@1` for. No forge call: the hub's recorded reads only."""
    record = state.live_entry(repo.git_dir, state.HUB)
    line = hub_line(repo, record)
    if (at := stale_at(repo, record)) is not None:
        line += STALE.format(at=at)
    return [line, *missed_lines(repo, d, _mine(repo, record))]


def stale_at(repo: Repo, record: dict[str, Any] | None) -> str | None:
    """With `record` the live `hub` entry (None: no hub runs): when the hub's last read of this
    project is absent (no hub, idle, none yet) or older than `STALE_CYCLES` cycles, that read's
    time (`none yet` for none); None for a recent read. The watcher's net asks the server for a
    read on the same bound."""
    at = _mine(repo, record).get("read_at")
    age = _age_s(at)
    if (
        record is None
        or record.get("idle")
        or age is None
        or age > STALE_CYCLES * hub_times.cycle_s()
    ):
        return str(at or "none yet")
    return None


def merged_then(e: dict[str, Any], epoch: str = "") -> str:
    """What the steering session does on a merge it reads of the forge, as
    `schemas.merged_text` says: check the forge, then `order merged`, or, merged into another CR's
    branch that has not landed, tell the user and record nothing."""
    if e.get("into_cr") and not e.get("landed_with"):
        return (
            f"check the forge: not landed, tell the user, record nothing until {e['into_cr']} lands"
        )
    return f"check the forge, then order merged {e.get('cr')}{epoch}"


def missed_lines(repo: Repo, d: BatchRecord, mine: dict[str, Any]) -> list[str]:
    """The `MISSED` lines of a hub entry's `merged` (none in an entry an older hub wrote). The
    journal is read only when there is a candidate."""
    found = mine.get("merged")
    if not isinstance(found, list) or not found:
        return []
    crs = {c.id: c for c in d.crs}
    candidates = [
        m
        for m in found
        if isinstance(m, dict)
        and m.get("batch") == d.id
        and (c := crs.get(str(m.get("cr")))) is not None
        and c.status not in ENDED
        and followed_pr(c) is not None
        and m.get("pr") == followed_pr(c)
    ]
    if not candidates:
        return []
    seen = journal.seen_merged(journal.read(repo.store, repo.changes)[0], d)
    return [
        MISSED.format(
            cr=m["cr"], pr=m["pr"], at=m.get("merged_at") or "an unknown time", then=merged_then(m)
        )
        for m in candidates
        if m["cr"] not in seen
    ]


def _mine(repo: Repo, record: dict[str, Any] | None) -> dict[str, Any]:
    """This project's entry in the hub's record, empty for none."""
    found = ((record or {}).get("projects") or {}).get((repo.project_dir or repo.root).name)
    return found if isinstance(found, dict) else {}


def _age_s(at: object) -> float | None:
    """How old a recorded read is, in seconds; None for none or an unreadable time."""
    try:
        minutes = age_minutes(at) if isinstance(at, str) else None
    except ValueError:
        return None
    return None if minutes is None else minutes * 60


def hub_line(repo: Repo, record: dict[str, Any] | None = None) -> str:
    """The forge hub of this surface on this machine (the surface server): its PID, and its last
    read of this project, or `idle` while no client is subscribed to it. `record`: the live `hub`
    entry, read here when not given."""
    if record is None:
        record = state.live_entry(repo.git_dir, state.HUB)
    if record is None:
        return "forge hub: none running"
    mine = _mine(repo, record)
    read = (
        "idle (no client subscribed)"
        if record.get("idle")
        else f"last read {mine.get('read_at') or 'none yet'}"
    )
    line = f"forge hub: PID {record['pid']}, the surface server, {read}"
    if mine.get("error"):
        line += (
            f"; last read failed at {mine.get('error_at') or 'an unknown time'}: {mine['error']}"
        )
    other = state.other_version(record, __version__)
    return f"{line}; hub is chantier {other}" if other else line
