"""The `=== start` block `brief` prints after the short prompt: the agent, the models, the
escalation models and the effort of this start, read from the configuration now. It is not part of
the prompt: the parent starts the agent with it."""

from __future__ import annotations

import shlex
import sys
from typing import Any

from chantier.commands.brief_points import CRITIC
from chantier.commands.facts import worker_roles
from chantier.core.batch import read_batch
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.playbook import choice, newest
from chantier.playbook.config import default_agent
from chantier.playbook.lines import GENERIC_AGENT
from chantier.playbook.lists import Starts
from chantier.playbook.models import OPEN_MODEL_HOSTS
from chantier.plugin_files import user_files
from chantier.plugin_lists import read_starts
from chantier.plugin_sessions import session_roles
from chantier.role_wrappers import role_contract_lines
from chantier.roles_data import Role, default_effort, models_of

MARK = "=== start (not part of the prompt)"
NO_START = ("chief-of-staff", "griller")  # the user's own sessions: no parent starts them
ITS_FILE = "(its file's)"  # the user's own agent with no model of its own in the configuration


def _agent(role: str, host: str, starts: Starts, chosen: dict[str, Any] | None) -> str:
    if chosen and chosen.get("mode") == "generic":
        return GENERIC_AGENT
    return starts.agents.get(role) or default_agent(host, role)


def _lines(
    role: str,
    host: str,
    starts: Starts,
    offered: choice.Offered | None,
    chosen: list[dict[str, Any]],
) -> list[str]:
    held = starts.models.get(role)
    found = choice.choose(held["list"], offered) if held else None
    if found and not found.chosen:
        raise ChantierError(choice.none_model(role, found), EXIT_PRECONDITION)
    out = []
    if role not in session_roles(host) and not models_of(role):  # a session has no agent
        out.append(f"agent: {_agent(role, host, starts, found.chosen if found else None)}")
    out.append(f"model: {choice.choice_text(found) if found else ITS_FILE}")
    if found and found.chosen:
        chosen.append(found.chosen)
    if escalation := starts.escalation.get(role):
        other = choice.choose(escalation["list"], offered)
        chosen += [other.chosen] if other.chosen else []
        out.append(
            f"escalation: {choice.choice_text(other)}"
            if other.chosen
            else choice.none_escalation(other)
        )
    if effort := starts.effort.get(role, {}).get("value") or default_effort(role, host):
        out.append(f"effort: {effort}")
    if host in OPEN_MODEL_HOSTS and offered is None:
        out.append(choice.NOT_TOLD)
    return out


def worker_options(
    repo: Repo, driver: str, at: tuple[str, str], told: tuple[list[str] | None, str | None]
) -> str | None:
    """The `--provider` and `--offered` words of the `workers:` line in the brief of the Driver
    `driver` (`at`: the host and the batch; `told`: what its parent passed to that brief), None
    when nothing was offered. The provider is that of the Driver's own model (`inherit`: the one
    its parent passed); the offered pairs are those an entry of a role the line lists can start
    on, else all of them, so a worker's brief still knows what is not offered."""
    host, batch = at
    offered = choice.read_offered(host, *told)
    if offered is None:
        return None
    starts, _ = read_starts(repo, host, read_batch(repo, batch))  # problems: `start_block` says
    held = starts.models.get(driver)
    found = choice.choose(held["list"], offered).chosen if held else None
    provider = offered.provider
    if found and found["id"] != "inherit":
        provider = found["id"].partition("/")[0]
    entries = [
        entry["id"]
        for role in worker_roles()
        for lists in (starts.models, starts.escalation)
        for entry in lists.get(role, {}).get("list", [])
    ]
    pairs = [p for p in offered.pairs if any(choice.matches(e, p) for e in entries)]
    words = [f"--provider {shlex.quote(provider)}"] if provider else []
    words += [
        f"--offered {shlex.quote('/'.join(p))}" for p in dict.fromkeys(pairs or offered.pairs)
    ]
    return " ".join(words)


def own_contract(repo: Repo, role: Role, host: str, batch: str | None) -> list[str]:
    """The contract lines of a spec role or a critic, which works on no CR of a batch, when a model
    of its list starts it generic (a CR's worker gets them with its unit's facts)."""
    if role.unit != "folder" and role.name != CRITIC:
        return []
    starts, _ = read_starts(repo, host, read_batch(repo, batch) if batch else None)
    return role_contract_lines(host, role.name, starts)


def start_block(
    repo: Repo,
    role: str,
    at: tuple[str, str | None],
    told: tuple[list[str] | None, str | None],
    *,
    record: BatchRecord | None = None,
) -> list[str]:
    """The block for `role` (`at`: the host and the batch; `told`: `--offered` and `--provider`),
    none for a role with no model on the host. An invalid configuration refuses, with its problem
    lines, and so does a list of models none of which is offered: nothing a batch recorded stands
    in. The flags are refused on a host that offers nothing. A model newer than the last one
    recorded for a `newest-` entry is journaled and told on stderr, never in the prompt.
    `record`: the batch to read for, when it is not the one on disk."""
    host, batch = at
    offered = choice.read_offered(host, *told)
    if role in NO_START:
        return []
    held = record or (read_batch(repo, batch) if batch else None)
    starts, problems = read_starts(repo, host, held)
    if problems:
        files = ", ".join(user_files(repo)) or "no user file"
        head = f"brief: the configuration ({files}) is not valid ({len(problems)} problems)"
        raise ChantierError("\n".join([head, *problems]), EXIT_PRECONDITION)
    if role not in starts.models and role not in starts.agents:
        return []
    chosen: list[dict[str, Any]] = []
    out = [MARK, *_lines(role, host, starts, offered, chosen)]
    for line in newest.note(repo, host, role, chosen):
        print(line, file=sys.stderr)
    return out
