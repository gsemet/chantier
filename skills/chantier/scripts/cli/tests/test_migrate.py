"""`migrate` (CR-694): the plan of a clone's `.agents/changes/` moved to the surface's project,
its dry run, its failures and its refusals, on temporary surfaces."""

from __future__ import annotations

import argparse
import errno
import os
import shutil
import stat
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

import pytest
from conftest import Chantier, Surface, sh
from link_world import link_folder

from chantier.clients import remote
from chantier.core import clock
from chantier.core.batch import next_cr_number
from chantier.core.errors import EXIT_EXTERNAL, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import try_lock, unlock
from chantier.core.repo import Repo
from chantier.forge import lock as forge_lock
from chantier.forge import state as forge_state
from chantier.lifecycle import plan_move
from chantier.lifecycle.filing import stage_folders
from chantier.lifecycle.plan_survey import in_project

GIT = ("git", "-c", "user.name=t", "-c", "user.email=t@example.com")
TRACKED = ["1-inbox/101-idea/request.md", "5-archives/batches/batch-03.md"]
PLAN = {
    **{name: f"{name}\n" for name in TRACKED},
    "2-backlog/P1/102-next/request.md": "next\r\n",
    "3-ready/103-ready/03-change-spec.md": "# Ready\n",
    "3-ready/103-ready/seat.json": "a CR's own file of a state name\n",
    "3-ready/103-ready/work/notes.md": "notes\n",
    "5-archives/104-old/retro.md": "retro\n",
    "5-archives/batches/batch-03.json": '{"id": "batch-03"}\n',
    "6-trash/105-dropped/request.md": "dropped\n",
    "restored.json": "{}\n",
    ".batch-number": "3\n",
    "issues.json": "{}\n",
    "kept-notes.md": "unknown to chantier\n",
}
FAILS_AT = 3  # the copy that fails
STATE = ["seat.json", "STATUS.md", "forge-journal.jsonl", ".gitignore"]


def write(base: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        (base / name).write_bytes(text.encode())


def tree(folder: Path, git: bool = True) -> dict[str, bytes | None]:
    """Every entry of `folder` and each file's bytes; a lock's are not read."""
    out: dict[str, bytes | None] = {}
    for path in folder.rglob("*"):
        rel = path.relative_to(folder)
        if git or ".git" not in rel.parts:
            data = path.is_file() and not path.name.endswith(".lock")
            out[rel.as_posix()] = path.read_bytes() if data else None
    return out


def planned(surface: Surface) -> Path:
    """The clone plans in its own folder; two of its files are committed."""
    at = surface.clone / ".agents" / "changes"
    write(at, PLAN | dict.fromkeys(STATE, "state\n"))
    sh("git", "add", "-f", *(f".agents/changes/{n}" for n in TRACKED), cwd=surface.clone)
    sh(*GIT, "commit", "-qm", "plan", cwd=surface.clone)
    return at


@pytest.fixture
def source(surface: Surface) -> Path:
    return planned(surface)


def next_numbers(at: Repo) -> tuple[int, int]:
    """The numbers the next CR and the next batch get."""
    return next_cr_number(at, tuple(stage_folders(at))), at.next_batch_number()


def validate_errors(chantier: Chantier, changes: Path, *args: str | Path) -> set[str]:
    """What `validate` says is wrong, with the planning folder's own path left out."""
    code, out, err = chantier(*args, "validate")
    said = [*out, *err.splitlines()] if code else []
    return {line.replace(str(changes), "").replace(changes.as_posix(), "") for line in said}


def run(chantier: Chantier, surface: Surface, *args: str) -> tuple[int, str, str]:
    code, out, err = chantier("--project", surface.project, "migrate", *args)
    return code, "\n".join(out), err


def still(chantier: Chantier, surface: Surface) -> list[str]:
    """`init`'s line saying CRs or records are still in the clone."""
    code, out, err = chantier("--project", surface.project, "init")
    assert code == 0, err
    return [line for line in out if " still in " in line]


def test_init_prints_what_creates_a_repository_only_with_no_remote_and_no_clone(
    surface: Surface, chantier: Chantier
) -> None:
    (surface.project / "checkout.yml").write_text("repo: ../../../new\n", encoding="utf-8")
    new = (surface.root.parent / "new").as_posix()

    def left() -> list[str]:
        code, out, err = chantier("--project", surface.project, "init")
        assert code == 0, err
        return [line.removeprefix("left: ") for line in out if line.startswith("left: ")]

    said = left()
    at = said.index("to create it, on the user's yes: gh repo create demo --private --add-readme")
    assert said[at + 1].startswith("(on GitLab instead: glab repo create demo --private")
    assert said[at + 2] == f'then clone it: git clone <the URL it printed> "{new}"'
    assert said[at + 3].endswith("init --remote <the URL it printed>")
    assert not Path(new).exists()  # printed, never run
    sh("git", "init", "--quiet", new)  # a repository with no origin: nothing to create
    there = left()
    assert "no remote: create one, then run init again with --remote <url>" in there
    assert not [line for line in there if line.startswith(("to create it", "then "))]
    broken = surface.root.parent / "broken"
    write(broken, {".git": "gitdir: nowhere\n"})
    (surface.project / "checkout.yml").write_text("repo: ../../../broken\n", encoding="utf-8")
    assert not [line for line in left() if " still in " in line]  # and init passes


@pytest.fixture
def rich(source: Path, tmp_path: Path) -> Path:
    """The source with a link out of it, a read-only file and an empty folder."""
    write(tmp_path / "outside", {"kept.txt": "kept\n"})
    link_folder(source / "3-ready" / "103-ready" / "out", tmp_path / "outside")
    (source / "5-archives" / "104-old" / "retro.md").chmod(stat.S_IREAD)
    (source / "3-ready" / "103-ready" / "empty").mkdir()
    return source


def test_the_dry_run_says_what_would_happen_and_changes_no_byte(
    surface: Surface, rich: Path, chantier: Chantier
) -> None:
    assert still(chantier, surface)[0].startswith(
        f"left: 5 CRs still in {rich.as_posix()}/: run migrate: "
    )
    before = tree(surface.root)
    code, out, err = run(chantier, surface)
    assert code == 0, err
    assert tree(surface.root) == before
    stages = "1-inbox 1, 2-backlog/P1 1, 3-ready 1, 5-archives 1, 6-trash 1"
    for text in (
        "dry run: nothing changed",
        f"would move 5 CRs: {stages}",
        "would move: 1 batch record, restored.json, .batch-number, issues.json",
        "unknown to chantier: kept-notes.md",
        "link 3-ready/103-ready/out: not followed and not moved",
        "left: publication: ",
        "kept only on this machine",
        "left: removal: git tracks 2 files of .agents/changes/",
        "left: declaration: propose ",
    ):
        assert text in out, text


def no_rename_from(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A rename out of `folder` fails, as between two drives."""
    for name in ("rename", "replace"):
        real = getattr(os, name)

        def move(a: str, b: str, real: Callable[..., None] = real, **kw: object) -> None:
            if Path(a).is_relative_to(folder):
                raise OSError(errno.EXDEV, "cross-device link")
            real(a, b, **kw)

        monkeypatch.setattr(os, name, move)


def test_yes_moves_every_byte_by_copy_and_deletes_the_source(
    surface: Surface,
    rich: Path,
    chantier: Chantier,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    numbers = next_numbers(in_project(surface.clone))
    assert numbers == (106, 4)
    head, index = (sh("git", *a, cwd=surface.clone) for a in (["rev-parse", "HEAD"], ["ls-files"]))
    monkeypatch.chdir(surface.clone)
    errors = validate_errors(chantier, rich)
    monkeypatch.chdir(surface.root)
    no_rename_from(rich, monkeypatch)
    code, out, err = run(chantier, surface, "--yes")
    assert code == 0, err
    assert "moved 5 CRs" in out and "not complete" not in out
    target = surface.project / "changes"
    for name, text in PLAN.items():
        assert (target / name).read_bytes() == text.encode(), name
    assert (target / "3-ready" / "103-ready" / "empty").is_dir()
    assert not (target / "3-ready" / "103-ready" / "out").exists()
    assert not (target / "seat.json").exists() and not (target / "STATUS.md").exists()
    assert (target / ".gitignore").read_text(encoding="utf-8") != "state\n"
    assert not rich.exists() and (tmp_path / "outside" / "kept.txt").is_file()
    assert sh("git", "rev-parse", "HEAD", cwd=surface.clone) == head
    assert sh("git", "ls-files", cwd=surface.clone) == index
    assert not still(chantier, surface)
    assert next_numbers(Repo.find(project=str(surface.project), readonly=True)) == numbers
    assert validate_errors(chantier, target, "--project", surface.project) <= errors


def test_batch_records_alone_move(surface: Surface, chantier: Chantier) -> None:
    at = surface.clone / ".agents" / "changes"
    (at / "1-inbox").mkdir(parents=True)
    assert not still(chantier, surface)
    write(at, {"5-archives/batches/batch-03.json": '{"id": "batch-03"}\n', ".batch-number": "3\n"})
    assert still(chantier, surface)[0].startswith("left: batch records still in ")
    code, out, err = run(chantier, surface, "--yes")
    assert code == 0, err
    assert "git tracks no file of .agents/changes/" in out and "there is nothing to commit" in out


def test_a_failed_copy_leaves_the_source_whole_and_a_second_run_passes(
    surface: Surface, source: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    before, copies = tree(source), []

    real = shutil.copyfileobj

    def full(read: BinaryIO, made: BinaryIO) -> None:
        copies.append(read)
        if len(copies) == FAILS_AT:
            made.write(b"half")
            raise OSError(errno.ENOSPC, "no space left")
        real(read, made)

    with monkeypatch.context() as patched:
        patched.setattr(shutil, "copyfileobj", full)
        code, _, err = run(chantier, surface, "--yes")
    assert code == EXIT_EXTERNAL and "the source is whole" in err, err
    assert {k: v for k, v in tree(source).items() if k != ".lifecycle.lock"} == before
    target = surface.project / "changes"
    assert set(tree(target)) <= {".gitignore", ".lifecycle.lock"}
    assert run(chantier, surface, "--yes")[0] == 0


def test_a_failed_deletion_is_named_and_the_plan_is_whole_in_the_target(
    surface: Surface, source: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = source / "1-inbox" / "101-idea" / "request.md"
    real = plan_move._unlink

    def held_open(path: Path) -> None:
        if path == held:
            raise PermissionError("held by another process")
        real(path)

    monkeypatch.setattr(plan_move, "_unlink", held_open)
    code, out, err = run(chantier, surface, "--yes")
    assert code == EXIT_EXTERNAL, err
    assert f"  {held.as_posix()}" in out.splitlines() and "not complete" in out
    assert f"deleted {source.as_posix()}" not in out and held.is_file()
    assert not still(chantier, surface)  # the project holds the plan now
    for name, text in PLAN.items():
        assert (surface.project / "changes" / name).read_bytes() == text.encode(), name


def batch(status: str) -> Callable[[Surface, Path], None]:
    text = f'{{"id": "batch-04", "status": "{status}"}}\n'
    return lambda s, at: write(at, {"4-batch/batch.json": text})


def add(where: str, *names: str) -> Callable[[Surface, Path], None]:
    def setup(s: Surface, at: Path) -> None:
        base = at if where == "source" else s.project / "changes"
        write(base, dict.fromkeys(names, "x\n"))

    return setup


def record(name: str, **entry: object) -> Callable[[Surface, Path], None]:
    def setup(s: Surface, at: Path) -> None:
        git_dir = (s.clone if name == forge_state.BOARD else s.root) / ".git"
        said = {"pid": os.getpid(), "started": clock.now(), **entry}
        forge_state.modify(git_dir, lambda data: data.__setitem__(name, said))

    return setup


def no_clone(s: Surface, at: Path) -> None:
    (s.project / "checkout.yml").write_text("repo: nowhere\n", encoding="utf-8")


def worktree_clone(s: Surface, at: Path) -> None:
    sh("git", "worktree", "add", "-q", "-b", "side", str(s.root.parent / "side"), cwd=s.clone)
    (s.project / "checkout.yml").write_text("repo: ../../../side\n", encoding="utf-8")


def emptied(s: Surface, at: Path) -> None:
    shutil.rmtree(at)


def linked_changes(s: Surface, at: Path) -> None:
    at.rename(s.root.parent / "elsewhere")
    link_folder(at, s.root.parent / "elsewhere")


BOARD = record(forge_state.BOARD, host="127.0.0.1", port=1)
STOPPED = record(forge_state.PLANSYNC, state="stopped", text="boom")


@pytest.mark.parametrize(
    ("setup", "said"),
    [
        (batch("active"), "batch-04 is running"),
        (batch("paused"), "batch-04 is paused"),
        (add("source", "4-batch/2-actives/007-left/request.md"), "4-batch/2-actives/007-left"),
        (add("target", "1-inbox/009-there/request.md"), "already holds a plan"),
        (add("target", "5-archives/009-there/retro.md"), "already holds a plan"),
        (add("target", "6-trash/009-there/request.md"), "already holds a plan"),
        (add("target", "5-archives/batches/batch-01.json"), "already holds a plan"),
        (add("target", "kept-notes.md"), "changes/kept-notes.md already exists"),
        (no_clone, "clone the project there"),
        (worktree_clone, "set repo: in checkout.yml to the main checkout"),
        (emptied, "no CR and no batch record"),
        (linked_changes, "is a link"),
        (STOPPED, "the planning sync is stopped"),
        (BOARD, "stop it (Ctrl-C"),
        (add("source", "3-ready/103-ready/work/specifying"), "work/specifying: 103-ready"),
    ],
    ids=[
        "running-batch",
        "paused-batch",
        "cr-left-in-4-batch",
        "target-inbox",
        "target-archives",
        "target-trash",
        "target-batch-record",
        "a-file-in-the-way",
        "no-clone",
        "clone-worktree",
        "nothing-to-move",
        "changes-is-a-link",
        "planning-sync-stopped",
        "a-board-runs",
        "being-specified",
    ],
)
def test_each_refusal_writes_nothing_and_says_the_way_out(
    surface: Surface,
    source: Path,
    chantier: Chantier,
    setup: Callable[[Surface, Path], None],
    said: str,
) -> None:
    setup(surface, source)
    before = tree(surface.root, git=False)
    for args in ([], ["--yes"]):
        code, out, err = run(chantier, surface, *args)
        assert code == EXIT_PRECONDITION and not out, (code, out, err)
        assert said in err and "nothing written" in err, err
    assert tree(surface.root, git=False) == before


def test_a_watcher_a_bad_project_and_a_profile_are_refused(
    surface: Surface, source: Path, chantier: Chantier, tmp_path: Path
) -> None:
    sh(*GIT, "commit", "-qm", "all", "--allow-empty", cwd=surface.root)
    sh("git", "worktree", "add", "-q", "-b", "side", str(tmp_path / "side"), cwd=surface.root)
    for args, code, said in (
        ([], EXIT_USAGE, "no --project"),
        (["--project", surface.root / "projects" / "none"], EXIT_USAGE, "no project folder"),
        (["--project", tmp_path / "side" / "projects" / "demo"], EXIT_PRECONDITION, "linked"),
    ):
        got, _, err = chantier(*args, "migrate", "--yes")
        assert got == code and said in err and "nothing written" in err, (said, err)
    held = forge_lock.watcher_folder(surface.clone / ".git", ".repo") / "s1.lock"
    held.parent.mkdir(parents=True)
    with open(held, "a+") as lock:
        assert try_lock(lock)
        code, _, err = run(chantier, surface, "--yes")
        unlock(lock)
    assert code == EXIT_PRECONDITION and "a watcher of " in err and "session s1" in err, err

    assert source.is_dir() and not (surface.project / "changes").exists()

    with pytest.raises(ChantierError, match="not through a profile"):
        remote._not_forwarded(argparse.Namespace(cmd="migrate"), None)  # type: ignore[arg-type]
