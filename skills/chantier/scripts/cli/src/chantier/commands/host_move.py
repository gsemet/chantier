"""A batch follows its Foreman to another host, between Claude Code and T3 Code.

`foreman set` moves the batch to the claiming session's host; before the claim, `brief foreman` and
`host start-foreman` already read the calling session's host. What `open` froze for the host (its
timing and its team) is read again for the new one and frozen again."""

from __future__ import annotations

import os
from typing import Any

from chantier.core.errors import ChantierError
from chantier.core.records import BatchRecord, chief_sessions
from chantier.core.remote_wire import VIA_SERVER
from chantier.core.repo import Repo
from chantier.forge.autostart import records_foreman
from chantier.lifecycle.session import RenderedBatch
from chantier.plugin_files import detect_host, own_transcript, read_playbook, read_timing
from chantier.plugin_lists import read_starts

MOVABLE = frozenset({"claude", "t3code"})  # Copilot is neither a source nor a target
READ_AT_EACH_START = ("model", "escalation", "effort")


def session_host() -> str | None:
    """The host of the session that runs this command: None with no known host (a bare terminal),
    and under a Board, whose environment is not the typing session's."""
    if os.environ.get(VIA_SERVER):
        return None
    try:
        return detect_host()
    except ChantierError:
        return None


def _movable(batch_host: str, host: str) -> bool:
    return batch_host != host and {batch_host, host} <= MOVABLE


def starting_host(d: BatchRecord) -> str | None:
    """The host a Foreman started by this session runs on, when it is not the batch's: the calling
    session's. None in direct mode and for the recorded Foreman, which steers on the batch's."""
    host = session_host()
    if not host or not _movable(d.host, host) or d.steering == "direct" or records_foreman(d):
        return None
    return host


def freeze_rules(data: Any, team: Any, timing: Any) -> None:
    """A running batch keeps the agents, skills, tools and timing it opened with."""
    if team:  # the prices are read live at each pricing, not frozen with the roles
        data.playbook = {k: v for k, v in team.items() if k not in ("prices", "price_layers")}
        data.playbook["roles"] = {
            role: {k: v for k, v in rec.items() if k not in READ_AT_EACH_START}
            for role, rec in team.get("roles", {}).items()
        }
    data.timing = timing


def as_claimed(repo: Repo, d: BatchRecord) -> BatchRecord | None:
    """The batch as this session's claim would record it, for the Foreman's brief: a copy, never
    written; None when the brief keeps the batch's host."""
    other = starting_host(d)
    if not other:
        return None
    moved = d.model_copy(deep=True)
    apply_host(repo, moved, other)
    return moved


def apply_host(repo: Repo, d: BatchRecord, host: str) -> list[str]:
    """Put the record on `host`, its team and timing read again for it. With a configuration that
    cannot be read, the problems, and none recorded: the host's shipped ones apply, never the old
    host's."""
    team, problems = read_playbook(repo, host)
    timing, more = read_timing(repo, host)
    _, extra = read_starts(repo, host)
    problems = list(dict.fromkeys([*problems, *more, *extra]))
    d.host = host
    d.unset("playbook")  # with no user file there is none to record
    d.unset("timing")
    if not problems:
        freeze_rules(d, team, timing)
    return problems


def _warnings(repo: Repo, host: str, problems: list[str]) -> list[str]:
    if problems:
        rest = f" (and {len(problems) - 1} more: $CHANTIER playbook)" if problems[1:] else ""
        return [
            f"warning: the configuration cannot be read for {host}, so the batch keeps the "
            f"shipped team and timing of {host}: {problems[0]}{rest}"
        ]
    starts, _ = read_starts(repo, host)
    if any("layer" in held for held in starts.models.values()):  # one a user's file set
        return []
    return [
        f"warning: no user file sets a model for any role on {host}: the shipped lists apply "
        "($CHANTIER models shows them)"
    ]


def follow_claim(repo: Repo, b: RenderedBatch) -> tuple[list[str], str | None]:
    """Once a claim is accepted, move the batch to the claiming session's host, in the same write:
    the `host:` line and warnings to print, and the new host when it moved."""
    d = b.record
    host, old = session_host(), d.host
    if not host or host == old:
        return [], None
    if not _movable(old, host):
        why = "a batch does not move to or from copilot"
    elif own_transcript(host) in chief_sessions(d):
        why = "a batch does not change host in direct mode"
    else:
        why = None
    if why:
        return [f"host: {d.id} stays on {old}: {why}"], None
    for claim in d.foreman_claims:
        if claim.host is None:  # else read by the new host's reader, its default
            claim.host = old
    problems = apply_host(repo, d, host)
    b.log("host", None, host=host, old=old, epoch=d.foreman_epoch)
    return [f"host: {d.id} moved from {old} to {host}", *_warnings(repo, host, problems)], host
