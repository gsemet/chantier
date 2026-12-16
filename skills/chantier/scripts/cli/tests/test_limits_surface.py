"""The `surface` key of a `chantier.yaml`: refused outside the surface root's own file, and set in
the shipped defaults for `reservation` only."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import host
from conftest import Chantier, Surface
from test_limits import DEFAULTS, _as_chief, _cli, _lay

from chantier.core.errors import EXIT_PRECONDITION
from chantier.playbook import config, defaults_check


def test_the_surface_key_is_refused_outside_the_surface_root_file(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _as_chief(monkeypatch)
    for layer in ("surface project", "repository"):
        _lay(surface, layer, "surface:\n  slots: 3\n")
        code, out, err = _cli(chantier, "playbook")
        text = "\n".join([*out, err])
        assert code == EXIT_PRECONDITION, text
        assert (
            "surface: set in the planning surface's root chantier.yaml (chantier.yaml), "
            "not in a project's"
        ) in text
        _lay(surface, layer, "batch:\n  slots: 6\n")


def test_a_project_planning_in_its_repository_has_no_surface_to_hold_the_key(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    (repo / "chantier.yaml").write_text("surface:\n  slots: 3\n", encoding="utf-8")
    code, out, err = chantier("playbook")
    assert code == EXIT_PRECONDITION
    assert (
        "surface: this project plans in its own repository; a planning surface's root "
        "chantier.yaml holds the surface's limit"
    ) in "\n".join([*out, err])


def test_the_shipped_defaults_set_the_surface_reservation_and_never_the_slots(
    tmp_path: Path,
) -> None:
    tree, problems = config.parse_text(DEFAULTS.read_text("utf-8"), str(DEFAULTS))
    assert tree is not None, problems
    found = tree.value["surface"][1].value
    assert "reservation" in found and "slots" not in found
    assert defaults_check.lacking(tree) == []
    without = "".join(
        x
        for x in DEFAULTS.read_text("utf-8").splitlines(keepends=True)
        if not x.startswith(("surface:", "  reservation:"))
    )
    bare, _ = config.parse_text(without, "defaults")
    assert bare is not None
    assert any('lack "surface.reservation"' in m for m in defaults_check.lacking(bare))
