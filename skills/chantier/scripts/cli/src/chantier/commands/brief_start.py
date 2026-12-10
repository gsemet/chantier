"""The `=== start` block `brief` prints after the short prompt: the agent, the models, the
escalation models and the effort of this start, read from the configuration now. It is not part of
the prompt: the parent starts the agent with it."""

from __future__ import annotations

from typing import Any

from chantier.commands.brief_points import CRITIC
from chantier.core.batch import read_batch
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo
from chantier.playbook import choice
from chantier.playbook.config import default_agent
from chantier.playbook.lines import GENERIC_AGENT
from chantier.playbook.lists import Starts
from chantier.playbook.models import OPEN_MODEL_HOSTS, WORKER_EFFORT
from chantier.plugin_files import user_files
from chantier.plugin_lists import read_starts
from chantier.plugin_sessions import session_roles
from chantier.role_wrappers import role_contract_lines
from chantier.roles_data import Role, load_roles, models_of

MARK = "=== start (not part of the prompt)"
NO_START = ("chief-of-staff", "griller")  # the user's own sessions: no parent starts them
ITS_FILE = "(its file's)"  # the user's own agent with no model of its own in the configuration


def _effort(role: str, host: str, starts: Starts) -> str | None:
    """The role's effort, else, for a role a Driver starts, the host's default: without one it
    would take the Driver's."""
    if value := starts.effort.get(role, {}).get("value"):
        return value
    started = next((r.started_by for r in load_roles() if r.name == role), ())
    return WORKER_EFFORT.get(host) if "driver" in started else None


def _agent(role: str, host: str, starts: Starts, chosen: dict[str, Any] | None) -> str:
    if chosen and chosen.get("mode") == "generic":
        return GENERIC_AGENT
    return starts.agents.get(role) or default_agent(host, role)


def _lines(role: str, host: str, starts: Starts, offered: choice.Offered | None) -> list[str]:
    held = starts.models.get(role)
    found = choice.choose(held["list"], offered) if held else None
    if found and not found.chosen:
        raise ChantierError(choice.none_model(role, found), EXIT_PRECONDITION)
    out = []
    if role not in session_roles(host) and not models_of(role):  # a session has no agent
        out.append(f"agent: {_agent(role, host, starts, found.chosen if found else None)}")
    out.append(f"model: {choice.choice_text(found) if found else ITS_FILE}")
    if escalation := starts.escalation.get(role):
        other = choice.choose(escalation["list"], offered)
        out.append(
            f"escalation: {choice.choice_text(other)}"
            if other.chosen
            else choice.none_escalation(other)
        )
    if effort := _effort(role, host, starts):
        out.append(f"effort: {effort}")
    if host in OPEN_MODEL_HOSTS and offered is None:
        out.append(choice.NOT_TOLD)
    return out


def own_contract(repo: Repo, role: Role, host: str, batch: str | None) -> list[str]:
    """The contract lines of a spec role or a critic, which works on no CR of a batch, when a model
    of its list starts it generic (a CR's worker gets them with its unit's facts)."""
    if role.unit != "folder" and role.name != CRITIC:
        return []
    starts, _ = read_starts(repo, host, read_batch(repo, batch) if batch else None)
    return role_contract_lines(host, role.name, starts)


def start_block(
    repo: Repo, role: str, at: tuple[str, str | None], told: tuple[list[str] | None, str | None]
) -> list[str]:
    """The block for `role` (`at`: the host and the batch; `told`: `--offered` and `--provider`),
    none for a role with no model on the host. An invalid configuration refuses, with its problem
    lines, and so does a list of models none of which is offered: nothing a batch recorded stands
    in. The flags are refused on a host that offers nothing."""
    host, batch = at
    offered = choice.read_offered(host, *told)
    if role in NO_START:
        return []
    starts, problems = read_starts(repo, host, read_batch(repo, batch) if batch else None)
    if problems:
        files = ", ".join(user_files(repo)) or "no user file"
        head = f"brief: the configuration ({files}) is not valid ({len(problems)} problems)"
        raise ChantierError("\n".join([head, *problems]), EXIT_PRECONDITION)
    if role not in starts.models and role not in starts.agents:
        return []
    return [MARK, *_lines(role, host, starts, offered)]
