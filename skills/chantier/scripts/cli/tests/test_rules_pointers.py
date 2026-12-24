"""`AGENTS.md` names the sections of `CONSTITUTION.md` it moved two rules to (CR-680)."""

from __future__ import annotations

import pytest
from conftest import SKILL


@pytest.mark.parametrize(
    "name", ["No setup, the files written and the network", "The package and how it runs"]
)
def test_a_section_agents_md_points_to_is_in_the_constitution(name: str) -> None:
    """A renamed section would leave the pointer to nothing."""
    root = SKILL.parents[1]
    assert f'"{name}"' in " ".join((root / "AGENTS.md").read_text(encoding="utf-8").split())
    lines = (root / "CONSTITUTION.md").read_text(encoding="utf-8").splitlines()
    assert f"## {name}" in lines and f"- {name}" in lines, name
