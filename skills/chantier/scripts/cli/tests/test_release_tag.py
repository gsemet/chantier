"""`just tag` and the release hand-off: ff-main and the recipe."""

import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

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


CLAIMS = '"evals/results/claims-v$(uv run --script scripts/version.py show).md"'
SHOW = "$(uv run --script scripts/version.py show)"


def _justfile() -> str:
    return (PLUGIN_ROOT / "justfile").read_text("utf-8")


def _release_recipe() -> tuple[str, list[str]]:
    """The real justfile's `release` recipe: its header line and its body lines."""
    recipe = re.search(r"^(release [^:\n]*:.*?)\r?\n((?:    .*\r?\n)+)", _justfile(), re.M)
    assert recipe is not None
    return recipe.group(1), [line.strip() for line in recipe.group(2).splitlines()]


def test_the_release_recipe_checks_the_claims_first_and_stages_them() -> None:
    """`just release` refuses a missing claims table before the bump, then stages it by name."""
    header, lines = _release_recipe()
    assert header.split(":", 1)[1].split() == [
        "(claims-file",
        "part)",
        "(bump-version",
        "part)",
        "check",
    ]
    add = next(i for i, line in enumerate(lines) if line.startswith("git add"))
    commit = next(i for i, line in enumerate(lines) if line.startswith("git commit"))
    assert add < commit
    assert lines[add].split()[2] == "docs/release-notes"
    assert CLAIMS in lines[add]
    assert not any(re.match(r"git add .*(\s-A\b|\s--all\b|\s\.$)", line) for line in lines)
    claims = re.search(r"^claims-file part=\"patch\":\r?\n    (.*)\r?\n", _justfile(), re.M)
    assert claims is not None
    assert claims.group(1) == "uv run --script scripts/version.py check-claims {{part}}"


@pytest.mark.parametrize("state", ["untracked", "edited", "unchanged"])
def test_the_release_lines_commit_the_claims_table(tmp_path: Path, state: str) -> None:
    """The recipe's own `git add` and `git commit` lines, run as argument lists in a throwaway
    repository: one commit `release: v9.9.9` with the notes, the bump and the claims table."""
    claims = "evals/results/claims-v9.9.9.md"
    _git(tmp_path, "init", "-q", "-b", "main")
    _commit(tmp_path, "version.txt", "9.9.8\n", "first")
    (tmp_path / "evals" / "results").mkdir(parents=True)
    if state != "untracked":
        _commit(tmp_path, claims, "claims\n", "claims")
    if state != "unchanged":
        (tmp_path / claims).write_text("claims, final\n", encoding="utf-8")
    (tmp_path / "version.txt").write_text("9.9.9\n", encoding="utf-8")
    notes = tmp_path / "docs" / "release-notes" / "v9.9.9"
    notes.mkdir(parents=True)
    (notes / "release-notes.md").write_text("notes\n", encoding="utf-8")
    (tmp_path / "scratch.txt").write_text("keep\n", encoding="utf-8")
    _, lines = _release_recipe()
    for line in lines:
        if line.startswith(("git add", "git commit")):
            _git(tmp_path, *shlex.split(line.replace(SHOW, "9.9.9"))[1:])
    assert _git(tmp_path, "log", "-1", "--format=%s") == "release: v9.9.9"
    changed = set(_git(tmp_path, "show", "--name-only", "--format=", "HEAD").splitlines())
    expected = {"version.txt", "docs/release-notes/v9.9.9/release-notes.md"}
    if state != "unchanged":
        expected.add(claims)
    assert changed == expected
    assert _git(tmp_path, "status", "--porcelain") == "?? scratch.txt"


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
