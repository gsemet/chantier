"""The sessions a cost line belongs to.

Each steering transcript is read by the reader of its claim's host: a batch that moved from one
host to another counts what each spent."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chantier.commands.cost.pricing import (
    add_unpriced,
    price_table,
    steering_windows,
    sum_unpriced,
)
from chantier.commands.cost.sent_rows import with_sent
from chantier.commands.cost.t3rows import (
    T3Unknown,
    TaskWalk,
    causes,
    steering_reads,
)
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, ChantierError
from chantier.core.records import (
    BatchRecord,
    EventRecord,
    chief_sessions,
    read_events,
)
from chantier.core.repo import Repo
from chantier.core.stints import claim_host
from chantier.costs.copilot import copilot_session_costs
from chantier.costs.sessions import (
    Scope,
    session_costs,
    without_specification_agents,
)
from chantier.costs.t3code import StoreError, T3Store, open_store
from chantier.costs.transcripts import transcript_path


def claimed_transcripts(d: BatchRecord) -> list[str]:
    return [c.transcript for c in d.foreman_claims]


def foreman_uuid(d: BatchRecord) -> list[str]:
    uuids = d.foreman_transcripts or ([d.foreman_transcript] if d.foreman_transcript else [])
    if not uuids or not uuids[0]:
        who = "steering" if d.steering == "direct" else "Foreman"
        text = f"no {who} transcript recorded"
        raise ChantierError(text, EXIT_PRECONDITION, text)
    return uuids


OWN_CHIEF = "Chief of Staff's own subagents"


OWN_FOREMAN = "Foreman's own subagents"


def _transcripts(d: BatchRecord) -> str:
    if d.steering == "direct":
        return "steering transcripts (the Chief of Staff's)"
    return "Foreman transcripts"


def _scope(
    d: BatchRecord, uuid: str, steering: bool, prices: dict[str, Any] | None, allow_empty: bool
) -> Scope:
    windows = steering_windows(d, uuid)
    return Scope(
        "chief-of-staff" if steering else "foreman",
        allow_empty=allow_empty,
        split=steering,
        prices=prices,
        steering=windows if steering and uuid in claimed_transcripts(d) else None,
        windows=windows,
    )


def _mark(got: list[dict[str, Any]], steering: bool, drivers: list[str]) -> list[dict[str, Any]]:
    """A steering session's rows: the Chief of Staff's grill and specifications on their own
    line, and its own subagents (any agent with no parent the log ties to no unit) marked."""
    if steering:
        got[0]["type"] = "chief-of-staff"
        got = without_specification_agents(got)  # grill and specifications: their own line
    for r in got:
        if r["agent"] != "main" and "parent" in r and not r["parent"] and r["agent"] not in drivers:
            r["own"] = OWN_CHIEF if steering else OWN_FOREMAN
    return got


def _read(  # noqa: PLR0913, PLR0917 - the transcript, then what `cost_rows` reads
    repo: Repo,
    d: BatchRecord,
    uuid: str,
    prices: dict[str, Any] | None,
    drivers: list[str],
    several: bool,
) -> list[dict[str, Any]]:
    """The rows of one steering transcript of a Claude Code or Copilot stint."""
    steering = uuid in chief_sessions(d)  # a Chief of Staff's own steering window
    if claim_host(d, uuid) == "copilot":
        got = copilot_session_costs(uuid)  # no timestamps: the whole session
    else:
        path = transcript_path(repo.session_root, uuid)
        got = session_costs(path, scope=_scope(d, uuid, steering, prices, several))
    return _mark(got, steering, drivers)


def _off_t3(d: BatchRecord, events: list[EventRecord]) -> set[str]:
    """The agents recorded only outside a T3 Code stint: the other host's transcript of the
    steering session holds their calls, T3 Code's store holds no thread of theirs."""
    host = next((e.old for e in events if e.kind == "host"), None) or d.host
    on: set[str] = set()
    off: set[str] = set()
    for e in events:
        if e.kind == "host":
            host = e.host
        elif e.kind == "foreman-transcript":
            host = claim_host(d, e.transcript)
        elif e.kind == "agent" and e.agent:
            (on if host == "t3code" else off).add(e.agent)
    return off - on


def _t3_read(  # noqa: PLR0913, PLR0917 - the store, then what `cost_rows` reads
    store: T3Store,
    repo: Repo,
    d: BatchRecord,
    uuids: list[str],
    prices: dict[str, Any] | None,
    events: list[EventRecord],
    drivers: list[str],
) -> list[dict[str, Any]]:
    threaded = [u for u in uuids if claim_host(d, u) == "t3code"]
    shared, threads = steering_reads(store, repo.session_root, d, threaded, _transcripts(d))
    rows: list[dict[str, Any]] = []
    priced: set[Path] = set()
    for uuid in (u for u in uuids if u not in threaded):
        if claim_host(d, uuid) == "claude":
            path = transcript_path(repo.session_root, uuid)
            if held := shared.get(path):  # a thread resumed it: priced once, over both
                claimed = uuid in claimed_transcripts(d)
                held.add(steering_windows(d, uuid), uuid in chief_sessions(d), claimed)
                continue
            priced.add(path)
        rows += _read(repo, d, uuid, prices, drivers, len(uuids) > 1)
    elsewhere = _off_t3(d, events) | {r["agent"] for r in rows}
    for path, s in shared.items():  # each transcript priced once, over its threads' windows
        got = _mark(session_costs(path, scope=s.scope(prices)), s.steering, drivers)
        add_unpriced(got[0]["unpriced"], s.unpriced)
        rows += got
    walk = TaskWalk(
        store,
        repo.session_root,
        d.created or "",
        prices,
        drivers,
        priced=priced | set(shared),
        elsewhere=elsewhere,
    )
    return rows + walk.read(threads)


def _t3_rows(  # noqa: PLR0913, PLR0917 - what `cost_rows` reads
    repo: Repo,
    d: BatchRecord,
    uuids: list[str],
    prices: dict[str, Any] | None,
    events: list[EventRecord],
    drivers: list[str],
) -> list[dict[str, Any]]:
    """A batch with a T3 Code stint: each steering thread read through T3 Code's store, then the
    Drivers' threads, beside the other hosts' transcripts. A steering thread with nothing
    readable refuses with its cause."""
    try:
        with open_store() as store:
            rows = _t3_read(store, repo, d, uuids, prices, events, drivers)
    except StoreError as e:
        raise T3Unknown(_transcripts(d), e.cause) from e
    if not any(r["calls"] for r in rows) and causes(sum_unpriced(rows)):
        raise T3Unknown(_transcripts(d), causes(sum_unpriced(rows)))
    return rows


def cost_rows(repo: Repo, d: BatchRecord, uuids: list[str]) -> list[dict[str, Any]]:
    """Every Foreman of the batch, summed, from its opening to now: `pause` ends no window, a
    call made after it is spend. A call of a model with no price is counted in the row's
    `unpriced`, not refused."""
    hosts = [claim_host(d, u) for u in uuids]
    priced_on = next((h for h in (d.host, *hosts) if h != "copilot"), d.host)
    prices = price_table(repo, priced_on)
    # a Driver is an agent the log ties to a CR, the stack or a QA order; any other agent with no
    # parent is the steering session's own subagent
    events = read_events(repo.store, repo.batch_dir(d.id))
    drivers = list(dict.fromkeys(e.agent for e in events if e.kind == "agent" and e.agent))
    if "t3code" in hosts:
        rows = _t3_rows(repo, d, uuids, prices, events, drivers)
    else:
        rows = [r for u in uuids for r in _read(repo, d, u, prices, drivers, len(uuids) > 1)]
    rows = with_sent(d, rows, events, prices)
    if not any(r["calls"] for r in rows):
        text = f"no priced calls in the {_transcripts(d)}"
        raise ChantierError(text, EXIT_EXTERNAL, text)
    return rows
