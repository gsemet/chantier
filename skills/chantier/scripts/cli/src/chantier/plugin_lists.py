"""What a start of an agent reads of the configuration now: the lists of models and of escalation
models, and the effort, from the shipped defaults and the user's files, never from a batch's
record. In a batch, the user's own agents are those the batch opened with."""

from __future__ import annotations

from typing import Any

from chantier.core.repo import Repo
from chantier.playbook import config, effort, escalation, layers, lists
from chantier.playbook.models import NAMED_AGENT_MODEL_AT_START
from chantier.plugin_files import _by_host, defaults_file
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
    return found, []
