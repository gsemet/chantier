"""The lines of the roles that are sessions with a configurable model (`session_model` in
roles.yaml), as `playbook` prints them."""

from __future__ import annotations

from typing import Any

from chantier.playbook import layers
from chantier.playbook.lines import session_line
from chantier.playbook.models import resolve
from chantier.plugin_files import _by_host, defaults_file
from chantier.skill_roles import sessions_of


def session_lines(
    host: str, resolved: dict[str, Any] | None, effort: dict[str, Any] | None
) -> list[str]:
    """One line per session role of this host, for the playbook `resolved` and the `effort` map
    (read now, or as a batch recorded them); a model no user layer set is the shipped one."""
    roles_by_host = _by_host()
    defaults, _ = layers.read_defaults(defaults_file(), roles_by_host)
    out: list[str] = []
    for role in sorted(sessions_of(roles_by_host[host])):
        named = layers.default_model(defaults, host, role)
        model = resolve(host, named)[0] if named else None
        shipped = {"id": model.id, "name": model.name, "start": model.start} if model else None
        if line := session_line(role, resolved, shipped, effort):
            out.append(line)
    return out
