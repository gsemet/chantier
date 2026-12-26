"""`migrate` (CR-694) deletes no byte the target does not hold: what changes during the move, a
name already taken, a copy stopped dead and the links of the planning folder's layout."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import BinaryIO

import pytest
from conftest import Chantier, Surface
from link_world import link_folder
from test_migrate import PLAN, TRACKED, planned, run, tree, write

from chantier.commands import migrate
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION
from chantier.lifecycle import plan_move
from chantier.lifecycle.plan_survey import Survey


@pytest.fixture
def source(surface: Surface) -> Path:
    return planned(surface)


def test_what_changes_or_appears_during_the_move_stays_and_is_named(
    surface: Surface,
    source: Path,
    chantier: Chantier,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = plan_move.copy
    edited = "1-inbox/101-idea/request.md"
    added = {
        "3-ready/103-ready/late.md": "written during the move\n",
        "1-inbox/106-new/request.md": "a new CR\n",
        "seat.json": "a seat taken since\n",
    }
    swapped = source / "5-archives" / "104-old"

    def busy(at: Path, target: Path, found: Survey) -> None:
        real(at, target, found)
        write(at, {edited: "edited after its copy\n"} | added)
        swapped.rename(tmp_path / "moved")  # a surveyed folder becomes a link
        link_folder(swapped, tmp_path / "moved")

    monkeypatch.setattr(migrate, "copy", busy)
    code, out, err = run(chantier, surface, "--yes")
    assert code == EXIT_EXTERNAL, err
    said = out.splitlines()
    assert "not complete" in out and "changed or new since the copy" in out
    assert f"deleted {source.as_posix()}" not in said
    named = (
        edited,
        "3-ready/103-ready/late.md",
        "1-inbox/106-new",
        "seat.json",
        "5-archives/104-old",
    )
    for name in named:
        assert f"  {(source / name).as_posix()}" in said, name
    for name, text in ({edited: "edited after its copy\n"} | added).items():
        assert (source / name).read_bytes() == text.encode(), name
    assert (tmp_path / "moved" / "retro.md").read_bytes() == b"retro\n"  # never entered
    assert not (source / "2-backlog").exists() and not (source / "kept-notes.md").exists()


def test_a_name_taken_at_the_copy_is_never_written_over(
    surface: Surface, source: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As two names that differ only by case on a drive that takes them for one."""
    real, before = shutil.copyfileobj, tree(source)
    taken = surface.project / "changes" / "kept-notes.md"

    def meanwhile(read: BinaryIO, made: BinaryIO) -> None:
        if not taken.exists():
            taken.write_bytes(b"other\n")
        real(read, made)

    monkeypatch.setattr(shutil, "copyfileobj", meanwhile)
    code, _, err = run(chantier, surface, "--yes")
    assert code == EXIT_EXTERNAL and "kept-notes.md" in err and "the source is whole" in err, err
    assert taken.read_bytes() == b"other\n"
    assert {k: v for k, v in tree(source).items() if k != ".lifecycle.lock"} == before


def test_a_copy_stopped_dead_is_said_removable(
    surface: Surface, source: Path, chantier: Chantier
) -> None:
    target = surface.project / "changes"
    spec = "3-ready/103-ready/03-change-spec.md"
    write(target, {spec: "# Rea", "1-inbox/101-idea/request.md": PLAN[TRACKED[0]]})
    (target / "2-backlog" / "P1" / "102-next").mkdir(parents=True)
    code, _, err = run(chantier, surface, "--yes")
    assert code == EXIT_PRECONDITION, err
    assert (
        "the source holds every byte of that plan" in err and f"remove {target.as_posix()}" in err
    )
    write(target, {spec: "# Other"})  # not the source's: nothing to remove
    code, _, err = run(chantier, surface, "--yes")
    assert code == EXIT_PRECONDITION and "no command moves one plan" in err, err
    shutil.rmtree(target)
    code, _, err = run(chantier, surface, "--yes")
    assert code == 0, err


@pytest.mark.parametrize(
    "place",
    [
        "source:3-ready",
        "source:4-batch",
        "source:5-archives/batches",
        "source:4-batch/batch.json",
        "target:1-inbox",
        "target:5-archives/batches",
    ],
)
def test_a_link_in_the_layout_is_named_and_nothing_is_written(
    surface: Surface, source: Path, chantier: Chantier, tmp_path: Path, place: str
) -> None:
    side, linked = place.split(":")
    write(source, {"4-batch/batch.json": '{"id": "batch-04", "status": "active"}\n'})
    if linked != "4-batch" and not linked.startswith("4-batch/"):
        (source / "4-batch" / "batch.json").unlink()
    at = (source if side == "source" else surface.project / "changes") / linked
    elsewhere = tmp_path / "elsewhere"
    if at.is_file():
        at.rename(elsewhere)
        try:
            at.symlink_to(elsewhere)
        except OSError:
            pytest.skip("this OS does not let the test make a file symlink")
    else:
        if at.exists():
            at.rename(elsewhere)
        else:
            elsewhere.mkdir()
            at.parent.mkdir(parents=True, exist_ok=True)
        link_folder(at, elsewhere)
    held = tree(elsewhere) if elsewhere.is_dir() else elsewhere.read_bytes()
    said = f"{at.as_posix()} is a link"
    for args in ([], ["--yes"]):
        code, out, err = run(chantier, surface, *args)
        assert code == EXIT_PRECONDITION and not out, (code, out, err)
        assert said in err and "nothing written" in err, err
    code, lines, err = chantier("--project", surface.project, "init")
    if side == "source":
        assert code == 0 and said in "\n".join(lines), (lines, err)
    else:
        assert code == EXIT_PRECONDITION and said in err and "nothing written" in err, err
    assert held == (tree(elsewhere) if elsewhere.is_dir() else elsewhere.read_bytes())
