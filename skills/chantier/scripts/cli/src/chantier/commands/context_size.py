"""A Driver's `context:` line, and the context limits a `take` records for it.

`take`, `take stack` and `agents set O-k` record `context_limits: {autocompact, maximum, layer}`
(the layer is the maximum's) on the CR entry, the batch record or the QA order, so a changed setting
applies from a Driver's next take. `context_line` prints the measured size with those limits:

    context: <n> tokens (agent <id>); autocompact <w> (<host> compacts), maximum <m>[ [<layer>]]
    [; maximum reached: <the unit's step>]

The step (`core/driver_steps.py`) is what that unit's Driver does past its maximum. `<w>` is the
window the Driver really compacts at: on Claude Code, for a role that runs the plugin's agent, that
agent file's `autoCompactWindow`; else the recorded autocompact. A unit with no recorded limits
(taken before this version) reads the current settings and says so."""

from __future__ import annotations

from typing import Any

from chantier.core import observation, places
from chantier.core.driver_roles import CR_DRIVER, KIND_ROLES, agent_unit
from chantier.core.driver_steps import AT_MAXIMUM_CR, AT_MAXIMUM_QA, AT_MAXIMUM_STACK
from chantier.core.errors import ChantierError
from chantier.core.record_base import Record
from chantier.core.records import BatchRecord, CrEntry, OrderRecord
from chantier.core.repo import Repo
from chantier.playbook.context import agent_window, role_agents
from chantier.playbook.models import HOST_NAMES
from chantier.plugin_files import read_limits

KEY = "context_limits"


def current_limits(repo: Repo) -> dict[str, Any] | None:
    """`{autocompact, maximum, layer}` read live, the layer being the maximum's; None when the
    settings cannot be read (a take is never refused for it)."""
    try:
        found, problems = read_limits(repo)
    except ChantierError:
        return None
    if problems:
        return None
    auto, most = found.get("context.autocompact") or {}, found.get("context.maximum") or {}
    return {
        "autocompact": auto.get("value"),
        "maximum": most.get("value"),
        "layer": most.get("layer"),
    }


def record_limits(repo: Repo, rec: Record) -> None:
    """Record the current limits on a CR entry, a batch record (the stack) or a QA order; with
    the settings unreadable, drop an older record, so the line reads the current settings."""
    limits = current_limits(repo)
    if limits is None:
        rec.unset(KEY)
    else:
        setattr(rec, KEY, limits)


def _window(d: BatchRecord, role: str, setting: int | None) -> int | None:
    """The window the role's Driver compacts at: the plugin's agent file's on Claude Code when the
    role runs the plugin's agent, else the setting."""
    if d.host == "claude" and role_agents(d.playbook, d.host)[role] is None:
        window = agent_window(role)
        if window is not None:
            return window
    return setting


def _shown(value: int | None) -> str:
    return "not set" if value is None else str(value)


def _past_maximum(unit: Record | None) -> str:
    """What follows `maximum reached`: the unit's step; nothing for an agent the record does not
    hold."""
    if isinstance(unit, CrEntry):
        n = unit.lease.n if unit.lease else "<n>"
        return f": {AT_MAXIMUM_CR.format(cr=unit.id, n=n)}"
    if isinstance(unit, OrderRecord):
        return f": {AT_MAXIMUM_QA.format(folder=unit.cr)}"
    return f": {AT_MAXIMUM_STACK}" if isinstance(unit, BatchRecord) else ""


def limits_text(
    repo: Repo, d: BatchRecord, agent: str | None, tokens: int | None, cr: CrEntry | None = None
) -> str:
    """The limits part of the `context:` line, after `; `; `cr`'s own when it is given."""
    role, rec = (KIND_ROLES.get(cr.kind, CR_DRIVER), cr) if cr else agent_unit(d, agent)
    held = getattr(rec, KEY, None) if rec is not None else None
    limits = held if isinstance(held, dict) else current_limits(repo)
    current = " (current settings)" if held is None else ""
    if limits is None:
        return f"limits not readable{current}"
    auto, most, layer = limits.get("autocompact"), limits.get("maximum"), limits.get("layer")
    window = _window(d, role, auto)
    host = HOST_NAMES.get(d.host, d.host or "the host")
    text = f"autocompact {_shown(window)} ({host} compacts)"
    if auto is not None and window != auto:
        text += f" (setting {auto} does not reach this agent)"
    text += f", maximum {_shown(most)}"
    if layer and layer != "defaults":
        text += f" [{layer}]"
    text += current
    if tokens is not None and isinstance(most, int) and tokens > most:
        text += f"; maximum reached{_past_maximum(rec)}"
    return text


def _measure(repo: Repo, d: BatchRecord, agent: str | None) -> tuple[str, int | None]:
    """The head of the line, and the tokens when measured."""
    from chantier.commands.cost.sessions import foreman_uuid  # noqa: PLC0415 - slow import
    from chantier.costs.sessions import agent_context  # noqa: PLC0415 - slow import

    if not agent:
        return "context: not measured (no agent recorded)", None
    if d.host in ("copilot", "t3code"):
        return f"context: not measured ({HOST_NAMES[d.host]} gives no per-agent record)", None
    try:
        sessions = foreman_uuid(d)
    except ChantierError:
        return "context: not measured (no steering transcript recorded)", None
    n = agent_context(repo.session_root, sessions, agent)
    if n is None:
        return f"context: not measured (no transcript found for agent {agent})", None
    return f"context: {n} tokens (agent {agent})", n


def context_line(repo: Repo, d: BatchRecord, agent: str | None) -> str:
    """Context size of an agent, read from its transcript (not an error when unmeasured), with
    the limits recorded at its take."""
    head, n = _measure(repo, d, agent)
    return f"{head}; {limits_text(repo, d, agent, n)}"


def driver_context_line(
    repo: Repo, d: BatchRecord, agent: str | None, cr: CrEntry | None = None
) -> str:
    """The line of a Driver's `round`, `note` and `phase`: the size its machine sent, for a
    Driver elsewhere that sent one; on a host that gives no per-agent record nothing is
    measured, so no limit could apply and the line is `context: not measured` alone (`playbook
    --context` reads the limits); elsewhere `context_line`."""
    sent = observation.sent_context()
    if cr is not None and sent is not None and places.served_to(cr):
        who = f" (agent {agent})" if agent else ""
        return f"context: {sent} tokens{who}; {limits_text(repo, d, agent, sent, cr)}"
    if d.host in ("copilot", "t3code"):
        return "context: not measured"
    return context_line(repo, d, agent)
