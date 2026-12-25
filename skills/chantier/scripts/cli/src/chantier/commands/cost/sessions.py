"""The sessions a cost line belongs to."""

from __future__ import annotations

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
from chantier.core.records import BatchRecord, chief_sessions, read_events
from chantier.core.repo import Repo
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


def _t3_read(  # noqa: PLR0913, PLR0917 - the store, then what `cost_rows` reads
    store: T3Store,
    repo: Repo,
    d: BatchRecord,
    uuids: list[str],
    prices: dict[str, Any] | None,
    drivers: list[str],
) -> list[dict[str, Any]]:
    shared, threads = steering_reads(store, repo.session_root, d, uuids, _transcripts(d))
    rows: list[dict[str, Any]] = []
    for path, s in shared.items():  # each transcript priced once, over its threads' windows
        got = _mark(session_costs(path, scope=s.scope(prices)), s.steering, drivers)
        add_unpriced(got[0]["unpriced"], s.unpriced)
        rows += got
    walk = TaskWalk(store, repo.session_root, d.created or "", prices, drivers, priced=set(shared))
    return rows + walk.read(threads)


def _t3_rows(
    repo: Repo, d: BatchRecord, uuids: list[str], prices: dict[str, Any] | None, drivers: list[str]
) -> list[dict[str, Any]]:
    """A T3 Code batch: each steering thread read through T3 Code's store, then the Drivers'
    threads. A steering thread with nothing readable refuses with its cause."""
    try:
        with open_store() as store:
            rows = _t3_read(store, repo, d, uuids, prices, drivers)
    except StoreError as e:
        raise T3Unknown(_transcripts(d), e.cause) from e
    if not any(r["calls"] for r in rows) and causes(sum_unpriced(rows)):
        raise T3Unknown(_transcripts(d), causes(sum_unpriced(rows)))
    return rows


def cost_rows(repo: Repo, d: BatchRecord, host: str, uuids: list[str]) -> list[dict[str, Any]]:
    """Every Foreman of the batch, summed, from its opening to now: `pause` ends no window, a
    call made after it is spend. A call of a model with no price is counted in the row's
    `unpriced`, not refused."""
    prices = price_table(repo, host)
    chiefs = chief_sessions(d)
    # a Driver is an agent the log ties to a CR, the stack or a QA order; any other agent with no
    # parent is the steering session's own subagent
    events = read_events(repo.store, repo.batch_dir(d.id))
    drivers = list(dict.fromkeys(e.agent for e in events if e.kind == "agent" and e.agent))
    rows: list[dict[str, Any]] = []
    if host == "t3code":
        rows = _t3_rows(repo, d, uuids, prices, drivers)
    for uuid in uuids if host != "t3code" else []:
        steering = uuid in chiefs  # a Chief of Staff's own steering window
        if host == "copilot":
            got = copilot_session_costs(uuid)  # no timestamps: the whole session
        else:
            path = transcript_path(repo.session_root, uuid)
            got = session_costs(path, scope=_scope(d, uuid, steering, prices, len(uuids) > 1))
        rows += _mark(got, steering, drivers)
    rows = with_sent(d, rows, events, prices)
    if not any(r["calls"] for r in rows):
        text = f"no priced calls in the {_transcripts(d)}"
        raise ChantierError(text, EXIT_EXTERNAL, text)
    return rows
