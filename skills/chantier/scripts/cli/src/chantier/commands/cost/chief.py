"""The Chief of Staff's sessions of a batch, priced apart from its spend and its budget."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chantier.commands.cost.breakdown import COMPACTION_USD
from chantier.commands.cost.pricing import (
    add_unpriced,
    hints,
    minus,
    price_table,
    spend,
    steering_windows,
    sum_unpriced,
    unpriced_of,
)
from chantier.commands.cost.sessions import claimed_transcripts
from chantier.commands.cost.t3rows import CHIEF_THREAD, Windows, causes, claude_paths, merged
from chantier.core.errors import ChantierError
from chantier.core.records import BatchRecord, chief_sessions
from chantier.core.repo import Repo
from chantier.costs.sessions import (
    Scope,
    is_spec_critic,
    is_specification_agent,
    session_costs,
    without_specification_agents,
)
from chantier.costs.t3code import StoreError, open_store
from chantier.costs.transcripts import transcript_path
from chantier.rails import not_priced

STEER_OUT = "Chief of Staff, steering the batch (outside the budget)"


GRILL_OUT = "Chief of Staff, grill and specifications with the user (outside the budget)"


WHOLE = "Chief of Staff, whole session"


def _chief_unknown(cause: str) -> list[str]:
    """The Chief of Staff's lines when nothing can be measured: unknown, never $0.00."""
    why = f"unknown: {cause}" if cause.startswith("not measured") else f"unknown ({cause})"
    return [
        f"{STEER_OUT}: {why}",
        f"{GRILL_OUT}: {why}",
        f"{WHOLE}: {why}"
        + ("; compactions: not measured on this host" if "this host" in cause else ""),
    ]


@dataclass
class _Part:
    """Calls, dollars and calls not priced of one part of the Chief of Staff's session."""

    calls: int = 0
    usd: float = 0.0
    unpriced: dict[str, Any] = field(default_factory=dict[str, Any])

    def add(self, r: dict[str, Any]) -> None:
        self.calls += r["calls"]
        self.usd += r["usd"]
        add_unpriced(self.unpriced, unpriced_of(r))

    def held(self) -> int:
        return int(self.calls + sum(self.unpriced.values()))


@dataclass
class _Chief:
    steer: _Part = field(default_factory=_Part)
    grill: _Part = field(default_factory=_Part)
    writers: int = 0
    critics: int = 0
    untimed: int = 0
    compactions: int = 0
    whole_usd: float = 0.0
    inside_usd: float = 0.0
    inside_un: dict[str, Any] = field(default_factory=dict[str, Any])
    context: int = 0
    inside_calls: int = 0
    whole_un: dict[str, Any] = field(default_factory=dict[str, Any])
    compactions_read: bool = True  # T3 Code: not checked there, so not measured
    missed: dict[str, Any] = field(default_factory=dict[str, Any])  # T3 Code: parts not read


def _claimed_windows(d: BatchRecord, uuid: str) -> Windows | None:
    return steering_windows(d, uuid) if uuid in claimed_transcripts(d) else None


def _chief_session(
    d: BatchRecord, windows: Windows | None, path: Path, prices: dict[str, Any] | None
) -> tuple[list[Any], list[Any], list[Any]]:
    """The session whole, since the batch opened, and the steering row inside the window;
    `windows` are the recorded session's claim windows (None when it claimed none), `path` its
    transcript."""
    whole = session_costs(path, scope=Scope("chief-of-staff", prices=prices))
    scope = Scope("chief-of-staff", True, True, prices, windows)
    since = session_costs(path, d.created or "", scope=scope)
    steered = (
        without_specification_agents(
            session_costs(path, scope=Scope("chief-of-staff", True, True, prices, windows, windows))
        )
        if windows
        else []
    )
    return whole, since, steered


def _absorb(c: _Chief, whole: list[Any], since: list[Any], steered: list[Any]) -> None:
    main = since[0]
    for r in since:
        if is_specification_agent(r):
            if is_spec_critic(r):
                c.critics += 1
            else:
                c.writers += 1
            c.grill.add(r)
        else:
            c.steer.add(r)
    c.grill.add(main["grill"])
    c.compactions += main["compactions"]
    c.untimed += main["untimed"]
    inside = sum(r["usd"] for r in steered)  # the steering row: counted in the spend
    inside_un = sum_unpriced(steered)
    inside_n = sum(r["calls"] for r in steered)
    c.steer.calls -= inside_n
    c.steer.usd -= inside
    c.steer.unpriced = minus(c.steer.unpriced, inside_un)
    c.inside_calls += inside_n + sum(inside_un.values())
    # the whole session, the steering window included; `inside` is the part in the batch's spend
    c.whole_usd += sum(r["usd"] for r in whole)
    c.inside_usd += inside
    add_unpriced(c.inside_un, inside_un)
    add_unpriced(c.whole_un, sum_unpriced(whole))
    c.context = whole[0]["last_context"]  # the current session's, the last


def _why(n: int, un: dict[str, Any]) -> str:
    return f"{n} calls" + (f"; {not_priced(un)}" if un else "")


def steer_outside(c: _Chief) -> str | _Part | None:
    """The Chief of Staff's steering outside the budget, decided from the read alone, one rule
    for the text and the receipt: `"unknown"` when the only calls of this part cannot be placed,
    the figure (`c.steer`) when calls are held there or none fell inside the claim windows, else
    `None` (the steering is all in the batch's spend)."""
    if not c.steer.held() and c.untimed:
        return "unknown"
    if c.steer.held() or not c.inside_calls:
        return c.steer
    return None


def _chief_lines(c: _Chief) -> list[str]:
    lines = []
    steer = c.steer
    out = steer_outside(c)
    if out == "unknown":
        lines.append(f"{STEER_OUT}: unknown ({c.untimed} calls without a time, not placed)")
    elif out is not None:
        lines.append(
            f"{STEER_OUT}: {spend(steer.usd, steer.calls, steer.unpriced)} since the batch "
            f"opened ({_why(steer.calls, steer.unpriced)})"
        )
    grill = c.grill
    part = (
        f" ({spend(c.inside_usd, c.inside_calls, c.inside_un)} of it in the batch's spend)"
        if c.inside_calls
        else ""
    )
    lines += [
        f"{GRILL_OUT}: {spend(grill.usd, grill.calls, grill.unpriced)} since the batch opened "
        f"({_why(grill.calls, grill.unpriced)}, {c.writers} spec-writers, "
        f"{c.critics} spec critics)",
        f"{WHOLE}: {spend(c.whole_usd, 1, c.whole_un)}{part}, context {c.context:,} tokens; "
        + (
            f"not counted: {c.compactions} compactions since the batch opened, which leave no "
            f"record (about ${COMPACTION_USD:.2f} each)"
            if c.compactions_read
            else "compactions: not measured on this host"
        )
        + (f"; {not_priced(c.whole_un)}" if c.whole_un else ""),
    ]
    if c.untimed and steer.held():
        lines.append(f"Chief of Staff: {c.untimed} calls without a time, not placed")
    return lines


CHIEF_UNREAD = "the Chief of Staff's session cannot be priced"


def chief_read(repo: Repo, d: BatchRecord, public: bool = False) -> _Chief | str:
    """The Chief of Staff's sessions of the batch, summed, read once; the cause (a string) when
    nothing can be measured. With `public` (`close` alone: with `--unpriced`, or when what
    `--stopped` declares keeps no path), a cause that a published record may keep: what failed
    and whose transcript it was, with no path, id or helper output; there a price table that
    cannot be read is a cause too, elsewhere it stops the command."""
    chiefs = chief_sessions(d)
    if d.host == "copilot":
        return "not measured on this host"
    if not chiefs:
        return "no Chief of Staff transcript recorded"

    def cause(e: ChantierError) -> str:
        return (e.public or CHIEF_UNREAD) if public else str(e)

    try:
        prices = price_table(repo, d.host)
    except ChantierError as e:
        if not public:
            raise
        return cause(e)
    if d.host == "t3code":
        return _t3_chief(repo, d, chiefs, prices, cause)
    c = _Chief()
    for uuid in chiefs:  # every Chief of Staff session of the batch, summed
        try:
            path = transcript_path(repo.session_root, uuid)
            parts = _chief_session(d, _claimed_windows(d, uuid), path, prices)
        except ChantierError as e:
            return cause(e)
        _absorb(c, *parts)
    return c


def _t3_chief(
    repo: Repo,
    d: BatchRecord,
    chiefs: list[str],
    prices: dict[str, Any] | None,
    cause: Callable[[ChantierError], str],
) -> _Chief | str:
    """The Chief of Staff's threads on T3 Code, through T3 Code's store: a part not read makes
    the whole session a floor; the cause when nothing of it can be read."""
    try:
        with open_store() as store:
            found = [(u, *claude_paths(store, repo.session_root, u, CHIEF_THREAD)) for u in chiefs]
    except StoreError as e:
        return e.cause
    c = _Chief(compactions_read=False)
    un: dict[str, Any] = {}
    for _, _, missed in found:
        add_unpriced(un, missed)
    shared = merged((p, _claimed_windows(d, u)) for u, paths, _ in found for p in paths)
    try:
        for path, windows in shared.items():  # each transcript priced once
            _absorb(c, *_chief_session(d, windows, path, prices))
    except ChantierError as e:
        return cause(e)
    if not any(paths for _, paths, _ in found):
        return causes(un)
    add_unpriced(c.whole_un, un)
    add_unpriced(c.missed, un)
    return c


def chief_line(repo: Repo, d: BatchRecord, read: _Chief | str | None = None) -> list[str]:
    """The Chief of Staff's session, priced apart from the spend and the budget, in the lines
    that add up: what it spent since the batch opened, steering and grilling apart, and the whole
    session, steering window included, with the part of it in the batch's spend named in a
    parenthesis. What a direct batch's steering row holds is that row's, never counted twice in
    the steering line. `read` is `chief_read`'s, when the caller already has it."""
    c = chief_read(repo, d) if read is None else read
    if isinstance(c, str):
        return _chief_unknown(c)
    unpriced = add_unpriced(add_unpriced(dict(c.steer.unpriced), c.grill.unpriced), c.whole_un)
    return _chief_lines(c) + hints(sorted(unpriced))


def _outside_part(p: _Part) -> dict[str, Any]:
    return {"usd": round(p.usd, 4), "calls": p.calls, "unpriced": dict(p.unpriced)}


def chief_outside(read: _Chief | str) -> dict[str, Any]:
    """The parts of the Chief of Staff's session outside the budget, as data: `outside` (the
    grill, and the Chief of Staff's steering outside its claim windows, the text's line from
    the same `steer_outside`; `None` when nothing can be measured) and, then, `outside_unknown`
    with the cause. Never a $0.00 for what is not measured."""
    if isinstance(read, str):
        return {"outside": None, "outside_unknown": read}
    out = steer_outside(read)
    steering: dict[str, Any] | None
    if out is None:
        steering = None
    elif isinstance(out, str):
        steering = {"usd": None, "calls": 0, "unpriced": {}, "unknown": "calls without a time"}
    else:
        steering = _outside_part(out)
    return {"outside": {"grill": _outside_part(read.grill), "steering": steering}}
