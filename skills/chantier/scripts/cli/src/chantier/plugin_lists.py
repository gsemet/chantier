"""What a start of an agent reads of the configuration now: the lists of models and of escalation
models, and the effort, from the shipped defaults and the user's files, never from a batch's
record. In a batch, the user's own agents are those the batch opened with."""

from __future__ import annotations

from typing import Any

from chantier.core.repo import Repo
from chantier.playbook import config, effort, escalation, layers, lists
from chantier.playbook.models import NAMED_AGENT_MODEL_AT_START
from chantier.plugin_files import _by_host, defaults_file
from chantier.roles_data import borrowers
from chantier.skill_roles import sessions_of


def _recorded_agents(record: Any) -> dict[str, str]:
    """The user's own agents a batch opened with (a batch with no playbook has none)."""
    roles = (record.playbook or {}).get("roles") or {}
    return {role: rec["agent"] for role, rec in roles.items() if rec.get("agent")}


def _batch_refusals(judged: Any, host: str, agents: dict[str, str]) -> list[str]:
    """On a host that cannot start a named agent with a model: a list written now for a role the
    batch starts as the user's own agent."""
    if judged is None or NAMED_AGENT_MODEL_AT_START[host]:
        return []
    out: list[str] = []
    for role in agents:
        for key in ("model", "escalation"):
            if (judged.roles.get(role) or {}).get(key):
                node = judged.nodes[role].value[key][1]
                why = config.start_refusal(host, role, key)
                out.append(f"{node.src}:{node.line}: {why}")
    return out


def _resets(judged: Any, host: str) -> dict[str, dict[str, str]]:
    """The keys of this host's roles a user layer took back, `{role: {key: layer}}`."""
    out: dict[str, dict[str, str]] = {}
    for path, reset in judged.merged.resets.items() if judged else ():
        if path[:3] == ("hosts", host, "roles") and len(path) == layers.ROLE_KEY_DEPTH:
            out.setdefault(path[3], {})[path[4]] = reset.label
    return out


def _borrow(found: lists.Starts, defaults: Any, host: str) -> None:
    """A role with `models_of` reads that role's lists and effort. It is a session, not an
    agent: never started generic, and a user's own agent of the other role is not its."""
    for name, source in borrowers().items():
        for held in (found.models, found.escalation):
            if source in held:
                held[name] = _named(held[source])
        if name not in found.models and (
            own := lists.default_list(defaults, host, source, "model")
        ):
            found.models[name] = {"list": [{**lists.entry(m), "mode": "named"} for m in own]}
        for held_by_role in (found.effort, found.resets):
            if source in held_by_role:
                held_by_role[name] = held_by_role[source]


def _named(held: dict[str, Any]) -> dict[str, Any]:
    return {**held, "list": [{**e, "mode": "named"} for e in held["list"]]}


def read_starts(repo: Repo, host: str, record: Any = None) -> tuple[lists.Starts, list[str]]:
    """The `Starts` of this host read now (for the batch `record`, when given), or an empty one and
    the problems found."""
    roles_by_host = _by_host()
    defaults, problems = layers.read_defaults(defaults_file(), roles_by_host)
    user, more = layers.read_user(repo, roles_by_host)
    problems += more
    judged = None
    if not problems and user:
        judged = layers.judge(user, host, roles_by_host, defaults)
        problems = list(judged.problems)
    held: dict[str, str] = {}
    if record is not None:
        held = _recorded_agents(record)
        if not problems:
            problems = _batch_refusals(judged, host, held)
    elif judged is not None:
        held = {r: rec["agent"] for r, rec in judged.roles.items() if rec.get("agent")}
    if problems:
        return lists.Starts(agents=held), problems
    sessions = sessions_of(roles_by_host.get(host))
    found = lists.Starts(
        models=lists.model_map(defaults, judged, host, held, sessions),
        escalation=escalation.escalation_map(defaults, judged, host, held),
        effort=effort.effort_map(defaults, user, host),
        agents=held,
        resets=_resets(judged, host),
    )
    _borrow(found, defaults, host)
    return found, []
