"""What still runs when `close` asks: the causes from the record, the Foreman's heartbeat, the
leases (Copilot) and the Claude transcripts' ends."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, chief_sessions
from chantier.core.repo import Repo
from chantier.core.stints import claim_host
from chantier.rails import ENDED

if TYPE_CHECKING:
    from chantier.costs.endings import Ending

STOPPED_HINT = (
    "an agent stopped without its hand-back (an app restart, the user's stop) passes only on the "
    "user's word: `close --stopped <name>` for each"
)


def close_command(stopped: Sequence[str], *flags: str) -> str:
    """The `close` command to run, with each `--stopped <name>` given and the flags after them."""
    return " ".join(["chantier close", *(f"--stopped {name}" for name in stopped), *flags])


def held_agents(d: BatchRecord) -> dict[str, str]:
    """The agents the batch's record holds: recorded id -> the owner's label (a CR's slug
    or an order's id), for each CR's and each QA order's `agent` that `agents set` wrote and no
    `agents set <x> -` cleared. The recorded stack agent is not here: it is a record cause."""
    held = {c.agent: c.id for c in d.crs if c.agent}
    held.update({o.agent: o.id for o in d.orders if o.agent})
    return held


def running(repo: Repo, d: BatchRecord) -> tuple[list[str], list[Ending], list[Ending]]:
    """What shows a batch still runs: (the causes no flag passes, the state of each held agent's
    Claude transcript, the state of every other transcript). The causes come from the record (a CR
    not merged or cancelled, an open order, a recorded stack agent) and, on Copilot, from the
    leases of the held agents and the Foreman's heartbeat. On Claude each transcript is
    read at its end, never by the file's age: an agent that handed back has ended, one that waits
    on a tool call or has a step under way runs, one whose file is missing or cut cannot be read
    (`--stopped` takes both kinds, but one that cannot be read while its unit holds a live
    lease).
    Only the agents the batch holds can block: the current Foreman (the last claim's session main
    transcript) and each id `agents set` recorded and did not clear, a held id with no transcript
    under the steering sessions being one that cannot be read. The other transcripts (other
    subagents, a held Driver's own, the replaced Foremans' main ones) are returned apart, never a
    cause. The Foreman's session tree is all the CLI knows: a Driver run from another session of
    the user's is not in it. The Chief of Staff's own session is not counted (its subagents are)."""
    causes = [
        f"{c.id} is {c.status}, not merged, done or cancelled"
        for c in d.crs
        if c.status not in ENDED
    ]
    causes += [f"order {o.id} ({o.kind}) is open" for o in d.orders if not o.done]
    if d.stack_agent:
        causes.append(f"stack agent {d.stack_agent} is recorded")
    from chantier.costs.endings import transcript_endings  # noqa: PLC0415 - slow

    sessions = d.foreman_transcripts or ([d.foreman_transcript] if d.foreman_transcript else [])
    if d.host in ("copilot", "t3code"):
        causes += _copilot_causes(repo, d)
        return causes, [], []
    stack = {d.stack_agent} if d.stack_agent else set()
    last = [c.transcript for c in d.foreman_claims[-1:]]
    # an earlier stint's T3 Code thread has no Claude transcript to read; the last claim's stays
    # listed, so that no replaced Foreman reads as the current one
    sessions = [s for s in sessions if [s] == last or claim_host(d, s) != "t3code"]
    sessions = sorted(sessions, key=lambda s: [s] == last)
    mine, others = transcript_endings(
        repo.session_root, sessions, chief_sessions(d), held_agents(d), stack
    )
    return causes, mine, others


def _copilot_causes(repo: Repo, d: BatchRecord) -> list[str]:
    """On Copilot no transcript says an agent ended: a held agent (a CR's, a QA order's, the
    stack's) with a live lease runs; one with no lease is not measured; and the Foreman's
    heartbeat younger than the lease's life shows it is there. A direct batch has none of these."""
    if d.mode == "direct":
        return []
    from chantier.core import leases  # noqa: PLC0415 - imports the rails

    causes = []
    units = [(c.agent, c.id, c.lease) for c in d.crs if c.agent]
    units += [(o.agent, o.id, o.lease) for o in d.orders if o.agent]
    if d.stack_agent:
        units.append((d.stack_agent, "stack", d.stack_lease))
    for agent, unit, lease in units:
        if lease is None:
            causes.append(f"{agent} ({unit}): not measured (no lease)")
        elif leases.liveness(repo, unit, lease).state == leases.LIVE:
            causes.append(
                f"{agent} ({unit}) holds lease {lease.n} until {leases.hms(lease.expires)}"
            )
    if d.heartbeat and not d.heartbeat_stopped:
        minutes = leases.minutes_ago(d.heartbeat)
        if minutes * 60 < leases.ttl_seconds():
            causes.append(
                f"Foreman n°{d.foreman_epoch}: heartbeat {minutes} min ago "
                f"(under {leases.ttl_seconds() // 60} min)"
            )
    return causes


def _live_lease(repo: Repo, d: BatchRecord, e: Ending) -> str | None:
    """The lease line of a unit that holds this transcript's agent and has a live lease; None
    for none (an ended or not confirmed one does not count; the Foreman holds none)."""
    from chantier.core import leases  # noqa: PLC0415 - imports the rails
    from chantier.core.lease_line import lease_line  # noqa: PLC0415 - imports the rails

    units = [(c.id, c.lease) for c in d.crs if e.agent and c.agent == e.agent]
    units += [(o.id, o.lease) for o in d.orders if e.agent and o.agent == e.agent]
    return next(
        (
            lease_line(repo, d, unit, lease)
            for unit, lease in units
            if lease is not None and leases.liveness(repo, unit, lease).state == leases.LIVE
        ),
        None,
    )


WAIT_LEASE = "run `close` again once the lease is no longer live"


def _refuse_name(
    d: BatchRecord, name: str, endings: list[Ending], others: list[Ending]
) -> ChantierError:
    """The refusal of a `--stopped` name that stands for no held transcript."""
    if any(e.answers_to(name) for e in others):
        return ChantierError(
            f"close --stopped {name}: not an agent {d.id} holds; it does not block close, "
            f"drop the flag: `close` without `--stopped {name}`. Nothing was deleted.",
            EXIT_PRECONDITION,
        )
    runs = {e.key for e in endings if e.state == "running"}
    names = dict.fromkeys(e.name for e in endings if e.state == "running")
    unread = dict.fromkeys(e.name for e in endings if e.state == "unreadable" and e.key not in runs)
    listed = f"still running: {', '.join(names) or 'none'}"
    listed += f"; cannot be read: {', '.join(unread)}" if unread else ""
    takes = "listed here" if unread else "listed as still running"
    return ChantierError(
        f"close --stopped {name}: no transcript of {d.id} by that name; {listed}. "
        f"Nothing was deleted. `close --stopped {name}` takes only a name {takes}.",
        EXIT_PRECONDITION,
    )


def _covered(
    repo: Repo, d: BatchRecord, name: str, endings: list[Ending], others: list[Ending]
) -> list[Ending]:
    """The transcripts one `--stopped` name passes: every one of that agent that has not ended.
    An agent with any that reads as running is judged as running; one that only cannot be read is
    refused while its unit holds a live lease."""
    if d.stack_agent and d.stack_agent in {name, f"agent-{name}", name.removeprefix("agent-")}:
        raise ChantierError(
            f"close --stopped {name}: the stack agent is a record cause no flag passes; "
            "clear it: `agents set stack - --epoch <n>`. Nothing was deleted.",
            EXIT_PRECONDITION,
        )
    keys = {e.key for e in endings if e.answers_to(name)}
    if not keys:
        raise _refuse_name(d, name, endings, others)
    left = [e for e in endings if e.key in keys and e.state != "ended"]
    if not left:
        raise ChantierError(
            f"close --stopped {name}: its transcript shows it ended; drop the flag: "
            f"`close` without `--stopped {name}`. Nothing was deleted.",
            EXIT_PRECONDITION,
        )
    if any(e.state == "running" for e in left):
        first = next((e for e in endings if name in {e.name, e.name.removeprefix("agent-")}), None)
        return left if left == [first] else [replace(e, widened=True) for e in left]
    for e in left:
        if lease := _live_lease(repo, d, e):
            where = e.cause if e.missing else str(e.path)
            raise ChantierError(
                f"close --stopped {name}: its transcript cannot be read ({where}) and its unit "
                f"holds a live lease: {lease}; run `close` again once the lease is no longer live. "
                "Nothing was deleted.",
                EXIT_PRECONDITION,
            )
    return left


def _blocking(
    repo: Repo, d: BatchRecord, endings: list[Ending], declared: list[Ending]
) -> tuple[list[str], list[str], bool]:
    """(the cause line of each held transcript that still refuses, the names `--stopped` may be
    offered for: the agents that only cannot be read and hold no live lease, whether any of
    those lines is not offered: it runs, or its lease is live)."""
    causes: list[str] = []
    offered: dict[str, str] = {}
    kept = False
    runs = {e.key for e in endings if e.state == "running"}
    for e in endings:
        if e.state == "ended" or e in declared:
            continue
        lease = None if e.key in runs else _live_lease(repo, d, e)
        if lease:
            causes.append(f"{e.text()}; {lease}; {WAIT_LEASE}")
            kept = True
            continue
        if e.key in runs:
            kept = True
        else:
            offered.setdefault(e.key, e.name)
        causes.append(e.text() + _missing_way(e, e.key in runs))
    return causes, list(offered.values()), kept


def _missing_way(e: Ending, runs: bool) -> str:
    """What to do about a held id with no transcript and no live lease; any other, no text."""
    if runs or not e.missing:
        return ""
    return (
        f"; if it is not running, `--stopped {e.name}` on the user's word, or "
        f"clear it: agents set {e.unit} - --epoch <n>"
    )


def _unread_way(stopped: list[str], offered: list[str], unpriced: bool, first: list[str]) -> str:
    """How to close past transcripts that cannot be read, on the user's word; none, no text.
    `first`: what would still refuse the commands, to be done before them."""
    if not offered:
        return ""
    names = list(dict.fromkeys([*stopped, *offered]))
    flags = ["--unpriced"] if unpriced else []
    more = "" if unpriced else "; add `--unpriced` if the final cost then cannot be priced"
    before = f" First {' and '.join(first)}: these commands refuse until then." if first else ""
    return (
        f"{before} Only on the user's word that each agent that cannot be read is stopped: "
        f"`{close_command(names, *flags)}` shows what goes, then "
        f"`{close_command(names, *flags, '--yes')}`{more}."
    )


def check_idle(
    repo: Repo, d: BatchRecord, stopped: list[str] | None = None, unpriced: bool = False
) -> tuple[list[Ending], list[Ending]]:
    """Refuse (exit 2) while anything the batch holds runs, with the causes and the files, and
    return (the transcripts of the agents the user declared stopped, the other transcripts that
    run or cannot be read, listed apart and never a cause). The rule: the transcript of a held
    agent (the current Foreman, each id `agents set` recorded and did not clear) that shows it
    still runs, or that cannot be read (a held id with no transcript included), refuses, whatever
    the file's age. `stopped` (`close --stopped`, on the user's word only): the names of held
    agents that did not hand back, whose transcript reads as running or cannot be read; each drops
    out of the causes, with every file of that agent. A transcript that cannot be read while its
    unit holds a live lease is refused with the flag too. Every other cause still refuses, and a
    name that is no held agent, or an ended one, is refused. `unpriced`: the flag given, for the
    commands a refusal prints."""
    causes, endings, others = running(repo, d)
    names = stopped or []
    declared: list[Ending] = []
    for name in names:
        left = _covered(repo, d, name, endings, others)
        declared += [e for e in left if e not in declared]
    held, offered, kept = _blocking(repo, d, endings, declared)
    first = ["settle every other cause named here"] if causes or kept else []
    first += ["`pause --epoch <n>`"] if d.status != "paused" else []
    causes += held
    if causes:
        hint = (
            f" {STOPPED_HINT}."
            if any(e.state == "running" and e not in declared for e in endings)
            else ""
        )
        raise ChantierError(
            f"cannot close {d.id}, something still runs: "
            + "; ".join(causes)
            + f". Nothing was deleted. Run `close` again once none of these runs.{hint}"
            + _unread_way(names, offered, unpriced, first),
            EXIT_PRECONDITION,
        )
    return declared, [e for e in others if e.state != "ended"]
