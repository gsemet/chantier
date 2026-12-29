"""Fixtures: a fresh git repository where the skill runs from this checkout's plugin."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any, NamedTuple

import pytest
from forge_world import World
from lease_args import learn, with_lease

from chantier.cli import main
from chantier.commands import surface_init, surface_remote
from chantier.core import clock, newer_data, observation
from chantier.core import git as git_module
from chantier.core import repo as repo_module
from chantier.core.origin import host_of
from chantier.forge import state as forge_state

pytest_plugins = [
    "plansync_rig",
    "stack_world",
]  # the planning sync tests' `rig`; the batch templates


SKILL = Path(__file__).resolve().parents[3]
PLUGIN_ROOT = SKILL.parents[1]
Chantier = Callable[..., tuple[int, list[str], str]]
SEEDED_COMMON_DIRS: dict[str, str] = {}  # folder -> its git common dir, for the `repo` copies


@pytest.fixture(autouse=True)
def _no_newer_data() -> Iterator[None]:
    """The finding of a newer chantier lasts as long as the process: each test starts with none."""
    newer_data.reset()
    yield
    newer_data.reset()


@pytest.fixture(autouse=True)
def _no_caller() -> None:
    """The machine a command came from lasts until the next one: each test starts with none."""
    observation.receive(None)


@pytest.fixture(autouse=True)
def _init_off_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """`init` in a surface reads the remote's default branch and the forge tool's login: no test
    reaches the network (a local path is still read)."""
    real = surface_remote.remote_head
    monkeypatch.setattr(
        surface_init, "remote_head", lambda url: (None, None) if host_of(url) else real(url)
    )
    monkeypatch.setattr(surface_init, "forge_status", lambda tool, host: None)


def _key(folder: Path | str | None) -> str:
    return os.path.normcase(os.path.realpath(folder or os.getcwd()))


def load_script(name: str, path: Path) -> ModuleType:
    """Import a script of the repository by its path."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, path
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sh(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(
        args, cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout.strip()


def shared_state(factory: pytest.TempPathFactory, name: str, build: Callable[[Path], None]) -> Path:
    """A prepared state built once for the whole run, not once per xdist worker: the worker that
    gets there first runs `build(folder)`, the others wait for it. Without xdist, a folder of its
    own. Tests copy the folder, never use it (as every template here)."""
    if os.environ.get("PYTEST_XDIST_WORKER") is None:
        built = factory.mktemp(name)
        build(built)
        return built
    shared = factory.getbasetemp().parent / f"shared-{name}"
    built, done, failed = shared / "built", shared / "done", shared / "failed"
    try:
        shared.mkdir()
    except FileExistsError:
        deadline = time.monotonic() + 300
        while not done.exists():
            assert not failed.exists(), f"the worker that builds {name} failed"
            assert time.monotonic() < deadline, f"{name} was never built"
            time.sleep(0.05)
        return built
    try:
        built.mkdir()
        build(built)
    except BaseException:
        failed.write_text("failed", encoding="utf-8")
        raise
    done.write_text("done", encoding="utf-8")
    return built


@pytest.fixture(autouse=True)
def _restore_project(monkeypatch: pytest.MonkeyPatch) -> None:
    """`chantier.cli.main` sets the global `repo.PROJECT` and never restores it: start clean."""
    monkeypatch.setattr(repo_module, "PROJECT", repo_module.PROJECT)


@pytest.fixture(autouse=True)
def _config_home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The user's profiles file (`chantier login`) is never the real one: a folder of its own."""
    folder = tmp_path_factory.mktemp("config-home")
    monkeypatch.setenv("CHANTIER_CONFIG_HOME", str(folder))
    return folder


@pytest.fixture(scope="session")
def repo_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The git repository every test starts from, built once: `repo` copies it (git is slow)."""
    work = tmp_path_factory.mktemp("template") / "proj"
    sh("git", "init", "--quiet", "-b", "main", str(work))
    (work / "README.md").write_text("demo\n")
    (work / "AGENTS.md").write_text("# Project instructions\n\nRun `just check`.\n")
    sh("git", "add", ".", cwd=work)
    sh(
        "git",
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        "commit",
        "--quiet",
        "-m",
        "init",
        cwd=work,
    )
    # `open` checks that the remote exists; nothing reaches it
    sh("git", "remote", "add", "origin", "git@gitlab.example.com:acme/demo.git", cwd=work)
    return work


@pytest.fixture
def repo(repo_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    work = tmp_path / "proj"
    shutil.copytree(repo_template, work)
    monkeypatch.chdir(work)
    # a plain copy keeps its own `.git`: `chantier` answers that without a git process, while
    # nothing moves it (a test that makes a worktree or moves the folder asks the real git)
    monkeypatch.setitem(SEEDED_COMMON_DIRS, _key(work), str(work / ".git"))
    monkeypatch.setenv("CHANTIER_SKILL_DIR", str(SKILL))
    monkeypatch.setenv("CHANTIER_PLUGIN_ROOT", str(PLUGIN_ROOT))
    # the user's own agents live in the home folder: keep the real one out of the tests
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    for var in (
        "CHANTIER_ROOT",
        "CHANTIER_BATCH",
        "CHANTIER_HOST",
        "T3CODE_THREAD_ID",
        "CLAUDE_CODE_ENTRYPOINT",
        "CLAUDE_CODE_SESSION_ID",
        "COPILOT_CLI",
        "COPILOT_AGENT_SESSION_ID",
        "AI_AGENT",
    ):
        monkeypatch.delenv(var, raising=False)
    return work


class Surface(NamedTuple):
    root: Path  # the planning surface, a git repository: the session's folder
    project: Path  # `projects/demo`, with its `checkout.yml`
    clone: Path  # the project's code repository, `projects/demo/.repo`


@pytest.fixture(scope="session")
def surface_template(repo_template: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The external planning surface every `surface` test starts from, built once per session
    (and per worker): a git repository with one project `demo`, whose clone is a copy of the
    template repository inside the project's folder."""
    root = tmp_path_factory.mktemp("surface-template") / "surface"
    project = root / "projects" / "demo"
    project.mkdir(parents=True)
    (project / "checkout.yml").write_text("repo: .repo\nworktrees: ../../../wt\n")
    shutil.copytree(repo_template, project / ".repo")
    sh("git", "init", "--quiet", "-b", "main", str(root))
    sh("git", "add", "projects/demo/checkout.yml", cwd=root)
    sh(
        "git",
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        "commit",
        "-qm",
        "init",
        cwd=root,
    )
    return root


def live_writer(git_dir: Path) -> None:
    """Record this test process as the planning sync, so a published write is not refused."""
    record = {"pid": os.getpid(), "started": clock.now(), "state": "synced"}
    forge_state.modify(git_dir, lambda data: data.__setitem__(forge_state.PLANSYNC, record))


@pytest.fixture
def surface(
    repo: Path, surface_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Surface:
    """A small external planning surface with one project `demo`, whose clone is a copy of `repo`
    inside the project's folder; the session runs in the surface."""
    root = tmp_path / "surface"
    shutil.copytree(surface_template, root)
    monkeypatch.chdir(root)
    live_writer(root.resolve() / ".git")
    return Surface(
        root.resolve(),
        (root / "projects" / "demo").resolve(),
        (root / "projects" / "demo" / ".repo").resolve(),
    )


@pytest.fixture
def chantier(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Chantier:
    """Run `chantier ...` in-process; returns (exit code, stdout lines, stderr).

    Every command asks git for the repository's common folder, a process of 0.1 s on Windows:
    a test's repository does not move, so the answer is kept per folder."""
    real_git = git_module.git
    asked: dict[str, str] = {}

    def git_cached(*args: str, cwd: Path | None = None, **kw: Any) -> str:
        if args[:3] != ("rev-parse", "--path-format=absolute", "--git-common-dir"):
            return str(real_git(*args, cwd=cwd, **kw))
        key = _key(cwd)
        if key in SEEDED_COMMON_DIRS and (Path(SEEDED_COMMON_DIRS[key]) / "HEAD").is_file():
            return SEEDED_COMMON_DIRS[key]
        if key not in asked:
            asked[key] = str(real_git(*args, cwd=cwd, **kw))
        return asked[key]

    monkeypatch.setattr("chantier.core.repo.git", git_cached)

    held: dict[str, str] = {}  # unit -> the lease number `take` (or `agents set`) last printed

    def run(*args: object) -> tuple[int, list[str], str]:
        argv = [str(a) for a in args]
        code = main(with_lease(argv, held))
        out = capsys.readouterr()
        learn(argv, out.out.splitlines(), held)
        return code, out.out.splitlines(), out.err

    def bare(*args: object) -> tuple[int, list[str], str]:
        argv = [str(a) for a in args]
        code = main(argv)
        out = capsys.readouterr()
        learn(argv, out.out.splitlines(), held)
        return code, out.out.splitlines(), out.err

    run.bare = bare  # type: ignore[attr-defined]
    run.leases = held  # type: ignore[attr-defined]
    return run


@pytest.fixture
def world(surface: Surface, monkeypatch: pytest.MonkeyPatch) -> World:
    """`forge_world.World`: a surface of four projects and a fake forge."""
    return World(surface, monkeypatch)
