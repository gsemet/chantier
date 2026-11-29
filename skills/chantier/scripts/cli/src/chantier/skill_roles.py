"""Read role metadata from `skills/chantier/roles.yaml` for hosts without agent wrapper files."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _entries(skill: Path, root: Path | None = None) -> list[dict[str, Any]]:
    from ruamel.yaml import YAML
    from ruamel.yaml.error import YAMLError

    path = skill / "roles.yaml"
    if not path.is_file() and root is not None:
        path = root / "skills" / "chantier" / "roles.yaml"
    if not path.is_file():
        return []
    try:
        data = YAML(typ="safe", pure=True).load(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, YAMLError):
        return []
    raw = data.get("roles") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    return [
        r for r in raw if isinstance(r, dict) and r.get("first") and isinstance(r.get("name"), str)
    ]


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
