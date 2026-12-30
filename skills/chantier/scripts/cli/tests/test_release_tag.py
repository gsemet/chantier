"""`just tag` and the release hand-off: ff-main and the recipe."""

import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from conftest import PLUGIN_ROOT, load_script, shared_state
from stack_world import rewrite_paths


def _version_script() -> ModuleType:
    return load_script("version", PLUGIN_ROOT / "scripts" / "version.py")


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()


def _commit(repo: Path, name: str, text: str, message: str) -> None:
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", message)


def _build_ff(folder: Path) -> None:
    origin, work, other = folder / "origin.git", folder / "work", folder / "other"
    _git(folder, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(folder, "clone", "-q", str(origin), str(work))
    _git(work, "checkout", "-q", "-B", "main")
    _commit(work, "uv.lock", "v1\n", "first")
    _commit(work, "a.txt", "a\n", "second")
    _git(work, "push", "-q", "origin", "main")
    _git(folder, "clone", "-q", str(origin), str(other))


@pytest.fixture(scope="session")
def ff_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A bare origin with two commits on main, a clone of it that pushed them (`work`) and
    another clone (`other`), built once per run."""
    return shared_state(tmp_path_factory, "ff-main", _build_ff)


@pytest.fixture
def ff_world(ff_template: Path, tmp_path: Path) -> tuple[Path, Path, Path]:
    """The template copied into `tmp_path`, each clone's `origin` url pointing at the copy."""
    for name in ("origin.git", "work", "other"):
        shutil.copytree(ff_template / name, tmp_path / name)
    for name in ("work", "other"):
        config = tmp_path / name / ".git" / "config"
        rewrite_paths([config], str(ff_template / "origin.git"), str(tmp_path / "origin.git"))
    return tmp_path / "origin.git", tmp_path / "work", tmp_path / "other"


@pytest.mark.parametrize(
    ("case", "code", "words"),
    [
        ("behind", 0, ("fast-forwarded to", "uv.lock changed: sync pending")),
        ("current", 0, ("already at",)),
        ("other-branch", 1, ("is on",)),
        ("dirty", 1, ("tracked changes",)),
        ("diverged", 1, ("cannot fast-forward",)),
        ("untracked", 0, ("fast-forwarded to",)),
    ],
)
def test_ff_main(
    ff_world: tuple[Path, Path, Path],
    capsys: pytest.CaptureFixture[str],
    case: str,
    code: int,
    words: tuple[str, ...],
) -> None:
    """The shipped ff_main on prepared repositories (refusals and divergences)."""
    _, work, other = ff_world
    if case in ("behind", "untracked"):
        _commit(other, "uv.lock", "v2\n", "release")
        _git(other, "push", "-q", "origin", "main")
    elif case == "other-branch":
        _git(work, "checkout", "-q", "-b", "topic")
    elif case == "dirty":
        (work / "a.txt").write_text("changed\n", encoding="utf-8")
    elif case == "diverged":
        _commit(other, "b.txt", "b\n", "remote")
        _git(other, "push", "-q", "origin", "main")
        _commit(work, "c.txt", "c\n", "local")
    if case == "untracked":
        (work / "scratch.txt").write_text("keep\n", encoding="utf-8")
    before = _git(work, "rev-parse", "HEAD")
    assert _version_script().ff_main(work) == code
    out = capsys.readouterr()
    text = out.out + out.err
    for word in words:
        assert word in text, text
    after = _git(work, "rev-parse", "HEAD")
    if case in ("behind", "untracked"):
        assert after == _git(work, "rev-parse", "origin/main") != before
    else:
        assert after == before
    if case == "dirty":
        assert (work / "a.txt").read_text(encoding="utf-8") == "changed\n"
    if case == "untracked":
        assert (work / "scratch.txt").read_text(encoding="utf-8") == "keep\n"


def test_ff_main_command_runs_the_shipped_script(ff_world: tuple[Path, Path, Path]) -> None:
    """`version.py ff-main` itself, as the recipe runs it, from a copy in a prepared repo."""
    _, work, _ = ff_world
    (work / "scripts").mkdir()
    shutil.copy(PLUGIN_ROOT / "scripts" / "version.py", work / "scripts" / "version.py")
    done = subprocess.run(
        [sys.executable, str(work / "scripts" / "version.py"), "ff-main"],
        cwd=work,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "main checkout: already at" in done.stdout


def test_the_tag_recipe_fast_forwards_first() -> None:
    """`just tag` fast-forwards main before it checks the tag."""
    recipe = re.search(
        r"^tag:\r?\n((?:    .*\r?\n)+)", (PLUGIN_ROOT / "justfile").read_text("utf-8"), re.M
    )
    assert recipe is not None
    lines = [line.strip() for line in recipe.group(1).splitlines()]
    assert lines[0] == "uv run --script scripts/version.py ff-main"
    assert lines[1] == "uv run --script scripts/version.py check-tag"


def _justfile() -> str:
    return (PLUGIN_ROOT / "justfile").read_text("utf-8")


def _recipe(name: str) -> tuple[list[str], list[str]]:
    """A recipe of the real justfile: its dependencies and its body lines."""
    recipe = re.search(rf"^{name}(?: [^:\n]*)?:(.*?)\r?\n((?:    .*\r?\n)*)", _justfile(), re.M)
    assert recipe is not None, name
    dependencies = re.findall(r"\([^)]*\)|\S+", recipe.group(1))
    return dependencies, [line.strip() for line in recipe.group(2).splitlines()]


def test_the_release_recipe_checks_everything_before_it_writes() -> None:
    """`just release`: claims, notes, lint and tests, then the one step that writes."""
    dependencies, lines = _recipe("release")
    assert dependencies == ["(claims-file part)", "(notes-file part)", "lint", "test"]
    assert lines == ["uv run --script scripts/version.py commit-release {{part}}"]
    assert _recipe("claims-file") == (
        [],
        ["uv run --script scripts/version.py check-claims {{part}}"],
    )
    assert _recipe("notes-file") == (
        [],
        [
            "uv run --script scripts/release_notes.py --check --version "
            '"$(uv run --script scripts/version.py next {{part}})"'
        ],
    )


def _build_release(folder: Path) -> None:
    """A repository holding the version script and every file that carries the version."""
    shipped = _version_script()
    carriers = [path.relative_to(shipped.ROOT) for path, _, _ in shipped.TARGETS]
    for rel in [Path("scripts/version.py"), *carriers]:
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(PLUGIN_ROOT / rel, folder / rel)
    _git(folder, "init", "-q", "-b", "main")
    for key, value in (
        ("user.name", "t"),
        ("user.email", "t@t"),
        ("commit.gpgsign", "false"),
        ("core.autocrlf", "false"),
        ("core.hooksPath", ".git/hooks"),
    ):
        _git(folder, "config", key, value)
    (folder / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    _commit(folder, "other.txt", "other\n", "other")
    _git(folder, "add", "-A")
    _git(folder, "commit", "-q", "-m", "first")


@pytest.fixture(scope="session")
def release_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return shared_state(tmp_path_factory, "release", _build_release)


class _Release:
    """A copy of the template and its own version script."""

    def __init__(self, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.repo, self.monkeypatch = repo, monkeypatch
        self.script = load_script("version_copy", repo / "scripts" / "version.py")
        self.old = self.script.current()
        self.new = self.script.bump(self.old, "patch")
        self.claims = f"evals/results/claims-v{self.new}.md"
        self.notes = f"docs/release-notes/2026-01-01-v{self.new}/release-notes.md"

    def run(self, *argv: str) -> int:
        self.monkeypatch.setattr(sys, "argv", ["version.py", *argv])
        return int(self.script.main())

    def hold(self, version: str, targets: list[tuple[Path, str, int]]) -> None:
        """Write `version` in the version lines of these files."""
        _, edits = self.script.plan((self.old, self.new), version, targets)
        for path, text in edits:
            path.write_bytes(text.encode("utf-8"))

    def versions(self) -> dict[Path, bytes]:
        return {path: path.read_bytes() for path, _, _ in self.script.TARGETS}

    def write(self, name: str, text: str) -> None:
        (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / name).write_text(text, encoding="utf-8")

    def carriers(self) -> set[str]:
        return {path.relative_to(self.repo).as_posix() for path, _, _ in self.script.TARGETS}

    def committed(self) -> set[str]:
        assert _git(self.repo, "log", "-1", "--format=%s") == f"release: v{self.new}"
        assert _git(self.repo, "rev-list", "--count", "HEAD") != "1"
        return set(_git(self.repo, "show", "--name-only", "--format=", "HEAD").splitlines())


@pytest.fixture
def release(release_template: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Release:
    shutil.copytree(release_template, tmp_path / "release")
    return _Release((tmp_path / "release").resolve(), monkeypatch)


@pytest.mark.parametrize("part", ["patch", "minor", "major"])
def test_the_version_to_release_comes_from_head(
    release: _Release, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    """Whether the tree holds HEAD's version, the one to release or both; any other is refused."""
    targets = release.script.TARGETS
    release.new = wanted = release.script.bump(release.old, part)
    for bumped in (targets[:0], targets[::2], targets):
        release.hold(release.old, targets)
        release.hold(wanted, bumped)
        assert release.run("next", part) == 0
        assert capsys.readouterr().out == f"{wanted}\n"
    release.hold(release.old, targets)
    odd = targets[1][0]
    odd.write_bytes(odd.read_bytes().replace(release.old.encode(), b"9999.0.0"))
    before = release.versions()
    for command in ("check-claims", "next", "commit-release"):
        assert release.run(command, part) == 1
        err = capsys.readouterr().err
        for words in (
            "pyproject.toml: has 9999.0.0",
            f"not {release.old} or {wanted}",
            f"`just version {release.old}`, then `just release` again",
        ):
            assert words in err, err
    assert release.versions() == before


@pytest.mark.parametrize("state", ["untracked", "edited", "unchanged"])
def test_commit_release_makes_one_commit(release: _Release, state: str) -> None:
    """The versions, the notes and the claims table, and nothing untracked besides."""
    if state != "untracked":
        release.write(release.claims, "claims\n")
        _git(release.repo, "add", release.claims)
        _git(release.repo, "commit", "-q", "-m", "claims")
    if state != "unchanged":
        release.write(release.claims, "claims, final\n")
    release.write(release.notes, "notes\n")
    release.write("scratch.txt", "keep\n")
    head = _git(release.repo, "rev-parse", "HEAD")
    assert release.run("commit-release") == 0
    assert _git(release.repo, "rev-parse", "HEAD~1") == head
    expected = release.carriers() | {release.notes}
    if state != "unchanged":
        expected.add(release.claims)
    assert release.committed() == expected
    assert _git(release.repo, "status", "--porcelain") == "?? scratch.txt"


@pytest.mark.parametrize("failure", ["hook", "staging", "ctrl-c"])
def test_a_failed_commit_release_puts_the_version_back(
    release: _Release, capfd: pytest.CaptureFixture[str], failure: str
) -> None:
    """The version files as they were, other edits kept; the next run releases the same one."""
    release.write(release.notes, "notes\n")
    release.write("other.txt", "edited\n")
    hook = release.repo / ".git" / "hooks" / "pre-commit"
    if failure != "staging":
        release.write(release.claims, "claims\n")
    if failure == "hook":
        hook.parent.mkdir(exist_ok=True)
        hook.write_bytes(b"#!/bin/sh\necho refused by the hook >&2\nexit 1\n")
        hook.chmod(0o755)
    before = release.versions()
    with release.monkeypatch.context() as patch:
        if failure == "ctrl-c":
            run = subprocess.run

            def interrupted(args: list[str], **kwargs: Any) -> object:
                if args[:2] == ["git", "commit"]:
                    raise KeyboardInterrupt
                return run(args, **kwargs)

            patch.setattr(subprocess, "run", interrupted)
        patch.setattr(signal, "signal", lambda *_: None)
        assert release.run("commit-release") == 1
    err = capfd.readouterr().err
    assert f"version {release.old} was put back" in err, err
    # git's own error reaches the terminal; it names the missing path in every language
    assert {"hook": "refused by the hook", "staging": release.claims, "ctrl-c": "interrupted"}[
        failure
    ] in err, err
    assert release.versions() == before
    assert (release.repo / "other.txt").read_text(encoding="utf-8") == "edited\n"
    hook.unlink(missing_ok=True)
    release.write(release.claims, "claims\n")
    assert release.run("commit-release") == 0
    assert release.carriers() <= release.committed()


@pytest.mark.parametrize("half", [False, True])
def test_commit_release_resumes_an_uncommitted_bump(release: _Release, half: bool) -> None:
    """A tree a killed run left bumped, or half bumped, releases that version, not the next."""
    targets = release.script.TARGETS
    release.hold(release.new, targets[::2] if half else targets)
    release.write(release.notes, "notes\n")
    release.write(release.claims, "claims\n")
    assert release.run("commit-release") == 0
    assert release.committed() == release.carriers() | {release.notes, release.claims}
    assert release.script.current() == release.new


@pytest.mark.parametrize(
    ("argv", "code", "words"),
    [
        (["--check", "--version", "CURRENT"], 0, "release-notes.md ok"),
        (["--check", "--version", "9999.0.0"], 1, "found 0"),
        (["--check", "--version", "1.2"], 2, "--version takes X.Y.Z"),
        (["--version", "1.2.3", "--scan", "x"], 2, "--version goes with --check"),
    ],
)
def test_release_notes_of_a_given_version(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    code: int,
    words: str,
) -> None:
    """`--check --version` judges that version's shipped notes, not the tree's."""
    module = load_script("release_notes", PLUGIN_ROOT / "scripts" / "release_notes.py")
    argv = [_version_script().current() if a == "CURRENT" else a for a in argv]
    monkeypatch.setattr(sys, "argv", ["release_notes.py", *argv])
    try:
        done = module.main()
    except SystemExit as stop:
        done = stop.code
    out = capsys.readouterr()
    assert done == code and words in out.out + out.err, out


@pytest.mark.parametrize(
    ("part", "version"), [("patch", "1.2.4"), ("minor", "1.3.0"), ("major", "2.0.0")]
)
@pytest.mark.parametrize("present", [True, False])
def test_check_claims(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    part: str,
    version: str,
    present: bool,
) -> None:
    """`check-claims` looks for the bumped version's claims table and writes nothing."""
    claims = tmp_path / "evals" / "results" / f"claims-v{version}.md"
    if present:
        claims.parent.mkdir(parents=True)
        claims.write_text("claims\n", encoding="utf-8")
    before = sorted(tmp_path.rglob("*"))
    code = _version_script().check_claims("1.2.3", part, tmp_path)
    assert sorted(tmp_path.rglob("*")) == before
    err = capsys.readouterr().err
    if present:
        assert (code, err) == (0, "")
    else:
        assert code == 1
        assert f"evals/results/claims-v{version}.md is missing from this branch's tree" in err
        assert "evals/README.md" in err
