"""Run the tests that a change selects (`just check` still runs them all).

    python scripts/changed_tests.py [base] [--list]     (base: origin/main)

What changed is the whole diff since the merge base of <base> and HEAD: committed, staged,
unstaged and untracked files, a renamed file under both names.

Selected among the test_*.py files of skills/chantier/scripts/cli/tests/:

- every changed one that still exists;
- every one that imports a changed Python module of skills/chantier/scripts/cli/src/chantier/
  (a deleted or renamed module included), itself or through a helper module of the tests folder
  (conftest.py's imports are not followed);
- every one that imports no chantier module (they read the cards, docs and manifests);
- test_brief_bytes.py and test_help_topics.py, which hold the byte figures, when a path of
  BYTE_SOURCES changed (a card or topic file, or what else writes a brief's text): added, edited,
  deleted or renamed.

The whole suite is selected when pyproject.toml or uv.lock changed, or any file of the tests
folder that is not a test_*.py file. Apart from BYTE_SOURCES, only Python imports are read: a
change to another file (the web client, another JSON or YAML file, a document) selects no test
beyond the changed test files and those that import no chantier module.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = "skills/chantier/scripts/cli/tests"
SRC = "skills/chantier/scripts/cli/src/chantier"
PYTEST = ("-m", "pytest", "-q", "-n", "auto", "--dist", "worksteal")  # `just test`'s options
# what a card, a brief or a help topic says, as fnmatch patterns (`*` crosses folders)
BYTE_SOURCES = (
    "skills/chantier/references/*",
    "skills/chantier/roles.yaml",
    f"{SRC}/commands/brief*.py",
    f"{SRC}/commands/driver.py",
    f"{SRC}/commands/facts.py",
    f"{SRC}/commands/orders.py",
    f"{SRC}/playbook/lines.py",
)
BYTE_TESTS = (f"{TESTS}/test_brief_bytes.py", f"{TESTS}/test_help_topics.py")


class GitError(Exception):
    """A git command that failed, with git's own text."""


def git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode:
        said = done.stderr.strip()
        raise GitError(said or f"git {' '.join(args)}: exit {done.returncode}")
    return done.stdout


def changed_paths(root: Path, base: str) -> set[str]:
    """The files changed since the merge base of `base` and HEAD, relative to the root."""
    since = git(root, "merge-base", base, "HEAD").strip()
    diff = ("diff", "--name-only", "--no-renames", "-z")
    listed = (
        git(root, *diff, since, "HEAD")
        + git(root, *diff, "--cached")
        + git(root, *diff)
        + git(root, "ls-files", "--others", "--exclude-standard", "-z")
    )
    return {path for path in listed.split("\0") if path}


def module_name(relative: str) -> str:
    """The module of a `.py` path relative to the package's folder."""
    parts = relative.removesuffix(".py").split("/")
    return ".".join(["chantier", *(p for p in parts if p != "__init__")])


def imported(path: Path) -> set[str]:
    """Every dotted name a file imports, relative imports aside."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def reached(stem: str, files: dict[str, set[str]]) -> set[str]:
    """The names `stem` imports, itself or through the helpers it imports."""
    seen, todo, names = {stem, "conftest"}, [stem], set[str]()
    while todo:
        found = files[todo.pop()]
        names |= found
        helpers = {n.split(".")[0] for n in found} & (files.keys() - seen)
        seen |= helpers
        todo += helpers
    return names


def whole_suite_cause(paths: set[str]) -> str:
    """The first changed path that selects every test file, or ""."""
    for path in sorted(paths):
        if path in ("pyproject.toml", "uv.lock"):
            return path
        if path.startswith(f"{TESTS}/") and not re.fullmatch(rf"{TESTS}/test_[^/]*\.py", path):
            return path
    return ""


def select(root: Path, paths: set[str]) -> tuple[list[str], int, str]:
    """(the selected test files, how many there are, the cause of a whole suite or "")."""
    files = {p.stem: imported(p) for p in sorted((root / TESTS).glob("*.py"))}
    tests = {f"{TESTS}/{stem}.py": stem for stem in files if stem.startswith("test_")}
    if cause := whole_suite_cause(paths):
        return list(tests), len(tests), cause
    changed = {
        module_name(p.removeprefix(f"{SRC}/"))
        for p in paths
        if p.startswith(f"{SRC}/") and p.endswith(".py")
    }
    src = root / SRC
    # a deleted module is no longer on disk: the diff still names it
    known = changed | {module_name(p.relative_to(src).as_posix()) for p in src.rglob("*.py")}
    known.discard("chantier")
    sized = any(fnmatch.fnmatchcase(p, pattern) for p in paths for pattern in BYTE_SOURCES)
    picked = []
    for path, stem in tests.items():
        used = reached(stem, files) & known
        if path in paths or not used or used & changed or (sized and path in BYTE_TESTS):
            picked.append(path)
    return picked, len(tests), ""


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("base", nargs="?", default="origin/main")
    parser.add_argument("--list", action="store_true", help="print the selected files, run nothing")
    args = parser.parse_args(argv)
    try:
        paths = changed_paths(root, args.base)
    except GitError as error:
        print(error, file=sys.stderr)
        return 1
    picked, total, cause = select(root, paths)
    line = f"base {args.base}: {len(picked)} of {total} test files selected"
    if cause:
        line += f" (whole suite: {cause} changed)"
    if not picked:
        line += ": nothing to run"
    print(line, flush=True)
    if args.list:
        for path in picked:
            print(path)
        return 0
    if not picked:
        return 0  # pytest with no file would run them all
    # -P: the root stays off sys.path, as with `just test`'s `pytest`
    return subprocess.run(
        [sys.executable, "-P", *PYTEST, *picked], cwd=root, check=False
    ).returncode


if __name__ == "__main__":
    sys.exit(main())
