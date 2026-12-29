"""The spend rows of a batch recorded on T3 Code, read through T3 Code's store.

A session recorded on `t3code` is a T3 thread; the store names the Claude transcript of each of
its Claude provider's parts, which the Claude reading prices unchanged. A Driver is a thread of
its own, started by `delegate_task`: the task id `agents set` records ties it to its CR. A part
that cannot be read is an `unknown: <whose thread>: <cause>` entry of the row's `unpriced`, so
every figure it touches reads `at least`, or `unknown` when nothing of it could be read; never a
$0.00 and never a guess. A cause names the thread's role, never its id.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from chantier.commands.cost.pricing import add_unpriced, steering_windows
from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.core.records import BatchRecord, chief_sessions
from chantier.costs.sessions import Scope, session_costs
from chantier.costs.t3code import CLAUDE_PROVIDER, NOT_AS_READ, StoreError, T3Store, Task
from chantier.costs.transcripts import empty_row, found_transcript
from chantier.rails import UNKNOWN_PART

UNTIED = "agents not tied to a CR"
T3_TASK = "T3 Code task"
MAX_DEPTH = 5  # tasks started by tasks, followed down from a Driver or a steering thread
Windows = tuple[tuple[str, str], ...]
CHIEF_THREAD = "the Chief of Staff's thread"


class T3Unknown(ChantierError):
    """A steering thread of a T3 Code batch that cannot be read: nothing to price, with the
    cause (`cause`, one line, no id)."""

    def __init__(self, transcripts: str, cause: str):
        super().__init__(f"no priced calls in the {transcripts}: {cause}", EXIT_EXTERNAL, cause)
        self.cause = cause


def unknown(who: str, cause: str) -> dict[str, int]:
    """A part that could not be read, as an entry of a row's `unpriced`."""
    return {f"{UNKNOWN_PART}{who}: {cause}": 1}


def causes(un: dict[str, Any]) -> str:
    """The causes of the parts not read, on one line."""
    return "; ".join(m.removeprefix(UNKNOWN_PART) for m in un if m.startswith(UNKNOWN_PART))


def claude_paths(
    store: T3Store, root: Path, ident: str, who: str
) -> tuple[list[Path], dict[str, int]]:
    """The Claude transcripts of a recorded thread's parts, and its parts that cannot be read."""
    parts = store.parts(ident)
    if not parts:
        return [], unknown(who, "not in T3 Code's store")
    paths: list[Path] = []
    un: dict[str, int] = {}
    for p in parts:
        if p.provider != CLAUDE_PROVIDER:
            add_unpriced(un, unknown(who, f"provider {p.provider}: no transcript chantier reads"))
            continue
        path = found_transcript(root, p.session)
        if path is None:
            add_unpriced(un, unknown(who, "its Claude transcript is gone"))
        elif path not in paths:
            paths.append(path)
    return paths, un


def _at(text: str) -> datetime:
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as e:
        raise StoreError(f"{NOT_AS_READ}: a task's started_at is not a time") from e
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def inside(started: str, windows: Windows) -> bool:
    """Whether a task started inside one of a steering session's windows (an empty end is open)."""
    at = _at(started)
    return any(
        (not since or _at(since) <= at) and (not until or at < _at(until))
        for since, until in windows
    )


def union(windows: Windows) -> Windows:
    """The windows of several threads on one transcript, overlapping ones merged, so a call
    inside two of them is priced once (an empty start or end is open)."""
    low = datetime.min.replace(tzinfo=UTC)
    out: list[tuple[str, str]] = []
    for since, until in sorted(set(windows), key=lambda w: _at(w[0]) if w[0] else low):
        if out and (not out[-1][1] or not since or _at(since) <= _at(out[-1][1])):
            end = out[-1][1]
            wider = not end or not until or _at(until) > _at(end)
            out[-1] = (out[-1][0], ("" if not end or not until else until) if wider else end)
            continue
        out.append((since, until))
    return tuple(out)


def merged(pairs: Iterable[tuple[Path, Windows | None]]) -> dict[Path, Windows | None]:
    """Each transcript once, with the union of its threads' windows (None: no window at all)."""
    out: dict[Path, Windows | None] = {}
    for path, windows in pairs:
        held = out.get(path)
        out[path] = union((held or ()) + windows) if windows else held
    return out


@dataclass
class Shared:
    """One Claude transcript that steering threads run on: priced once, over the union of their
    windows (two T3 threads can resume one Claude session)."""

    steering: bool = False
    windows: Windows = ()
    steer: Windows = ()  # the claimed Chief of Staff's windows, the grill's strict rule
    unpriced: dict[str, Any] = field(default_factory=dict[str, Any])

    def add(self, windows: Windows, steering: bool, claimed: bool) -> None:
        """Another steering session on this transcript, a Chief of Staff's or a Foreman's."""
        self.steering = self.steering or steering
        self.windows += windows
        if steering and claimed:
            self.steer += windows

    def scope(self, prices: dict[str, Any] | None) -> Scope:
        return Scope(
            "chief-of-staff" if self.steering else "foreman",
            allow_empty=True,
            split=self.steering,
            prices=prices,
            steering=union(self.steer) if self.steer else None,
            windows=union(self.windows),
        )


def steering_reads(
    store: T3Store, root: Path, d: BatchRecord, uuids: list[str], transcripts: str
) -> tuple[dict[Path, Shared], list[tuple[str, Windows]]]:
    """The Claude transcripts of a batch's steering threads, each once whatever threads run on
    it, and each thread's T3 id with its windows (for the tasks it started); a thread with
    nothing readable refuses with its cause."""
    chiefs = chief_sessions(d)
    claimed = [c.transcript for c in d.foreman_claims]
    shared: dict[Path, Shared] = {}
    threads: list[tuple[str, Windows]] = []
    for uuid in uuids:
        steering = uuid in chiefs
        who = CHIEF_THREAD if steering else "the Foreman's thread"
        paths, un = claude_paths(store, root, uuid, who)
        if not paths:
            raise T3Unknown(transcripts, causes(un))
        windows = steering_windows(d, uuid)
        for i, path in enumerate(paths):
            s = shared.setdefault(path, Shared())
            s.add(windows, steering, uuid in claimed)
            if not i:
                add_unpriced(s.unpriced, un)
        threads += [(t, windows) for t in [store.thread_of(uuid)] if t]
    return shared, threads


@dataclass
class TaskWalk:
    """The tasks read so far, from a Driver down to the tasks it started."""

    store: T3Store
    root: Path
    since: str
    prices: dict[str, Any] | None
    tied: list[str]  # the agents the record ties to a unit, in their order
    seen: set[str] = field(default_factory=set[str])
    rows: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    priced: set[Path] = field(default_factory=set[Path])  # transcripts priced already: not again
    # recorded agents the store is not asked for: priced in another host's steering transcript
    elsewhere: set[str] = field(default_factory=set[str])

    def task(self, t: Task, parent: str | None, untied: bool, depth: int = 0) -> None:
        if t.agent in self.seen or depth > MAX_DEPTH:
            return
        self.seen.add(t.agent)
        whose = "an agent's" if untied else "a worker's" if parent else "a Driver's"
        paths, un = claude_paths(self.store, self.root, t.thread, f"{whose} thread")
        paths = [p for p in paths if p not in self.priced]  # a transcript is priced once
        self.priced.update(paths)
        got: list[dict[str, Any]] = []
        for path in paths:
            scope = Scope("driver", allow_empty=True, prices=self.prices, whose=whose)
            got += session_costs(path, self.since, scope=scope)
        own = {"agent": t.agent, "type": T3_TASK, "parent": parent, "description": t.title}
        heads = [r for r in got if r["agent"] == "main"] or [{**empty_row(), "agent": "main"}]
        for r in heads:
            r.update(own)
        add_unpriced(heads[0]["unpriced"], un)
        main = {id(r) for r in heads}
        for r in got or heads:
            if id(r) not in main:  # the provider's own subagent: a worker of this task
                r["parent"] = r.get("parent") or t.agent
            r["untied"] = untied
        self.rows += got or heads
        for child in self.store.children(t.thread):
            if child.agent not in self.tied:  # a recorded one counts for its own CR
                self.task(child, t.agent, untied, depth + 1)

    def read(self, steering: list[tuple[str, Windows]]) -> list[dict[str, Any]]:
        """The rows of the tasks of a batch: each recorded agent's thread (`agents set`, `tied`)
        and the tasks it started, then the tasks a steering thread started in its windows that
        the record ties to no CR (`untied`, on the line `agents not tied to a CR`)."""
        for agent in self.tied:
            if agent in self.elsewhere:
                continue
            t = self.store.task(agent)
            if t is not None:
                self.task(t, None, False)
                continue
            row = {**empty_row(), "agent": agent, "type": T3_TASK, "parent": None}
            row.update(
                description="", unpriced=unknown("a Driver's thread", "not in T3 Code's store")
            )
            self.seen.add(agent)
            self.rows.append(row)
        for thread, windows in steering:
            for t in self.store.children(thread):
                if t.agent not in self.tied and inside(t.started, windows):
                    self.task(t, None, True)
        return self.rows
