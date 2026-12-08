"""The lines of the roles that are sessions with a configurable model (`session_model` in
roles.yaml)."""

from __future__ import annotations

from chantier.plugin_files import _by_host
from chantier.skill_roles import sessions_of


def session_roles(host: str) -> list[str]:
    """The session roles of this host, in order."""
    return sorted(sessions_of(_by_host()[host]))
