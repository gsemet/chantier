"""`just check-changed`'s selection (`scripts/changed_tests.py`)."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, load_script

CHANGED = load_script("changed_tests", PLUGIN_ROOT / "scripts" / "changed_tests.py")
TESTS: str = CHANGED.TESTS
SRC: str = CHANGED.SRC

# `gone` is imported and is no longer on disk: a deleted module
TREE = {
    f"{SRC}/__init__.py": "",
    f"{SRC}/a.py": "",
    f"{SRC}/b.py": "",
    f"{SRC}/pkg/__init__.py": "",
    f"{SRC}/pkg/c.py": "",
    f"{TESTS}/conftest.py": "from chantier import b\n",
    f"{TESTS}/helper.py": "from chantier.pkg import c\n",
    f"{TESTS}/test_a.py": "import chantier.a\n",
    f"{TESTS}/test_gone.py": "from chantier import b, gone\n",
    f"{TESTS}/test_helped.py": "from helper import c\n",
    f"{TESTS}/test_docs.py": "from conftest import b\n",
}


def tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


def stems(paths: list[str]) -> set[str]:
    return {Path(p).stem.removeprefix("test_") for p in paths}


@pytest.mark.parametrize(
    "changed, expected",
    [
        (f"{SRC}/a.py", {"a", "docs"}),
        (f"{SRC}/b.py", {"gone", "docs"}),  # conftest's import of `b` is not followed
        (f"{SRC}/pkg/c.py", {"helped", "docs"}),
        (f"{SRC}/gone.py", {"gone", "docs"}),
        (f"{TESTS}/test_a.py", {"a", "docs"}),
        (f"{TESTS}/test_removed.py", {"docs"}),
        (f"{SRC}/clients/web/app.js", {"docs"}),
    ],
)
def test_a_change_selects_its_tests(tmp_path: Path, changed: str, expected: set[str]) -> None:
    picked, total, cause = CHANGED.select(tree(tmp_path, TREE), {changed})
    assert (stems(picked), total, cause) == (expected, 4, "")


@pytest.mark.parametrize(
    "changed",
    [
        "pyproject.toml",
        "uv.lock",
        f"{TESTS}/conftest.py",
        f"{TESTS}/helper.py",
        f"{TESTS}/test_data.json",
    ],
)
def test_the_whole_suite(tmp_path: Path, changed: str) -> None:
    picked, total, cause = CHANGED.select(tree(tmp_path, TREE), {changed})
    assert (len(picked), total, cause) == (4, 4, changed)


@pytest.mark.parametrize(
    "paths, expected",
    [
        ({"README.md"}, (0, "0 of 1 test files selected: nothing to run")),
        (None, (1, "no-such-base")),  # an unknown base: git's own text, from the real repository
    ],
)
def test_no_pytest_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    paths: set[str] | None,
    expected: tuple[int, str],
) -> None:
    root = PLUGIN_ROOT
    if paths is not None:
        root = tree(tmp_path, {f"{SRC}/a.py": "", f"{TESTS}/test_a.py": "import chantier.a\n"})
        monkeypatch.setattr(CHANGED, "changed_paths", lambda *_: paths)
    monkeypatch.setattr(CHANGED, "PYTEST", ("-c", "raise SystemExit(99)"))  # a run would be 99
    code, said = expected
    assert CHANGED.main(["no-such-base"], root=root) == code
    out = capsys.readouterr()
    assert said in out.out + out.err


def test_the_real_tree() -> None:
    picked, total, cause = CHANGED.select(PLUGIN_ROOT, {f"{SRC}/near_misses.py"})
    assert f"{TESTS}/test_near_misses.py" in picked
    assert f"{TESTS}/test_leases.py" not in picked
    assert not cause and len(picked) < total
