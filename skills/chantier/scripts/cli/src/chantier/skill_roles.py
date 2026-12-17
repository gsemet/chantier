"""Read role metadata from `skills/chantier/roles.yaml` for hosts without agent wrapper files."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any


class HostRoles(list[str]):
    """The roles a `chantier.yaml` may set on a host: its agents and, in `sessions`, the roles that
    are sessions with a configurable model (`session_model` in roles.yaml). `gone` maps a role the
    plugin no longer has to the role that replaces it: a `chantier.yaml` may still name it."""

    sessions: frozenset[str] = frozenset()
    gone: Mapping[str, str] = MappingProxyType({})


def sessions_of(roles: list[str] | None) -> frozenset[str]:
    return roles.sessions if isinstance(roles, HostRoles) else frozenset()


def gone_of(roles: list[str] | None) -> Mapping[str, str]:
    return roles.gone if isinstance(roles, HostRoles) else MappingProxyType({})


def with_sessions(agents: list[str], skill: Path, root: Path | None = None) -> HostRoles:
    """A host's agents joined by the session roles; none for a host with no plugin agent."""
    found = session_descriptions(skill, root) if agents else {}
    out = HostRoles(sorted({*agents, *found}))
    out.sessions = frozenset(found)
    out.gone = gone_roles_of(skill, root) if agents else {}
    return out


def gone_roles_of(skill: Path, root: Path | None = None) -> dict[str, str]:
    """The `gone` mapping of roles.yaml: a role the plugin no longer has -> the role that replaces
    it. Empty when the file is missing or unreadable (`roles_data` says why where it is checked)."""
    data = _data(skill, root)
    raw = data.get("gone") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)}


def session_descriptions(skill: Path, root: Path | None = None) -> dict[str, str]:
    """Role name -> description of each session role with a configurable model."""
    return {
        str(r["name"]): str(r.get("description") or "").strip()
        for r in _all(skill, root)
        if r.get("session_model") is True
    }


def _data(skill: Path, root: Path | None = None) -> Any:
    from ruamel.yaml import YAML
    from ruamel.yaml.error import YAMLError

    path = skill / "roles.yaml"
    if not path.is_file() and root is not None:
        path = root / "skills" / "chantier" / "roles.yaml"
    if not path.is_file():
        return None
    try:
        return YAML(typ="safe", pure=True).load(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, YAMLError):
        return None


def _all(skill: Path, root: Path | None = None) -> list[dict[str, Any]]:
    data = _data(skill, root)
    raw = data.get("roles") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    return [r for r in raw if isinstance(r, dict) and isinstance(r.get("name"), str)]


def _entries(skill: Path, root: Path | None = None) -> list[dict[str, Any]]:
    """The roles that carry a first-line prompt template."""
    return [r for r in _all(skill, root) if r.get("first")]


def role_names(skill: Path, root: Path | None = None) -> list[str]:
    """Sorted names of plugin roles that carry a first-line prompt template."""
    return sorted(str(r["name"]) for r in _entries(skill, root))


def role_descriptions(skill: Path, root: Path | None = None) -> dict[str, str]:
    """Role name -> description for wrapper-less hosts."""
    return {
        str(r["name"]): str(r["description"]).strip()
        for r in _entries(skill, root)
        if isinstance(r.get("description"), str) and str(r["description"]).strip()
    }


def first_line(skill: Path, role: str) -> str | None:
    """The `first` prompt template of `role` in `roles.yaml`, or None."""
    for r in _entries(skill):
        if r.get("name") == role:
            return str(r["first"])
    return None


def chief_lines(skill: Path, root: str, started_by: str | None) -> list[str]:
    """Chief of Staff subagent first-line entries from `roles.yaml`."""
    suffix = " for the Chief of Staff, in the project <root>."
    out: list[str] = []
    for r in sorted(_entries(skill), key=lambda item: str(item["name"])):
        first = str(r["first"])
        desc = str(r.get("description") or "")
        if first.endswith(suffix) and (
            started_by is None or f"Started by the {started_by}" in desc
        ):
            out.append(f"{r['name']} prompt, first line: {first.replace('<root>', root)}")
    return out
