#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Set chantier's version in every file that carries it, in one go.

    uv run --script scripts/version.py show
    uv run --script scripts/version.py set 1.2.3
    uv run --script scripts/version.py bump [patch|minor|major]
    uv run --script scripts/version.py ff-main
    uv run --script scripts/version.py check-claims [patch|minor|major]
    uv run --script scripts/version.py next [patch|minor|major]
    uv run --script scripts/version.py commit-release [patch|minor|major]

The current version is read from the CLI (`__version__`); every other file must agree with it,
or nothing is written.

`check-claims`, `next` and `commit-release` are `just release`'s: the version to release is the one
committed at HEAD with the part applied, never read from the tree, so a run that failed or was
killed is run again and releases the same version. Each file may hold HEAD's version or that one.
"""

from __future__ import annotations

import argparse
import re
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "chantier"
CLI = SKILL / "scripts" / "cli"
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
V = r"(\d+\.\d+\.\d+)"

# (file, pattern with one group holding the version, expected number of matches)
TARGETS: list[tuple[Path, str, int]] = [
    (CLI / "src" / "chantier" / "__init__.py", rf'^__version__ = "{V}"$', 1),
    (ROOT / "pyproject.toml", rf'^version = "{V}"$', 1),
    (ROOT / "uv.lock", rf'^name = "chantier"\nversion = "{V}"$', 1),
    (SKILL / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / "skills" / "chief-of-staff" / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / "skills" / "site-manager" / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / "skills" / "configure" / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / "skills" / "griller" / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / "skills" / "researcher" / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / "skills" / "status" / "SKILL.md", rf"^chantier-version: {V}$", 1),
    (ROOT / ".github" / "plugin" / "plugin.json", rf'^  "version": "{V}",$', 1),
    (ROOT / ".claude-plugin" / "plugin.json", rf'^  "version": "{V}",$', 1),
    (ROOT / ".claude-plugin" / "marketplace.json", rf'^      "version": "{V}"$', 1),
    (ROOT / ".github" / "plugin" / "marketplace.json", rf'^ +"version": "{V}",?$', 2),
]
TARGETS += [(p, rf"^# chantier-agent: {V}$", 1) for p in sorted((ROOT / "agents").glob("*.md"))]
TARGETS += [
    (p, rf"^# chantier-agent: {V}$", 1)
    for p in sorted((ROOT / "com.github.copilot" / "agents").glob("*.agent.md"))
]


def current() -> str:
    text = TARGETS[0][0].read_text(encoding="utf-8")
    return re.search(TARGETS[0][1], text, re.M).group(1)


def bump(version: str, part: str) -> str:
    major, minor, patch = map(int, version.split("."))
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


class ReleaseError(Exception):
    """Why `just release` cannot go on."""


def plan(
    accepted: tuple[str, ...], new: str, targets: list[tuple[Path, str, int]] = TARGETS
) -> tuple[list[str], list[tuple[Path, str]]]:
    """Each target's text with its version lines at `new`, in memory, and an error for each file
    that does not hold an accepted version."""
    errors, edits = [], []
    for path, pattern, count in targets:
        rel = path.relative_to(ROOT).as_posix()
        if not path.exists():
            errors.append(f"missing {rel}")
            continue
        text = path.read_bytes().decode("utf-8")
        eol = "\r\n" if "\r\n" in text else "\n"
        text = text.replace("\r\n", "\n")
        found = list(re.finditer(pattern, text, re.M))
        if len(found) != count:
            errors.append(f"{rel}: expected {count} version line(s), found {len(found)}")
            continue
        wrong = [m.group(1) for m in found if m.group(1) not in accepted]
        if wrong:
            errors.append(f"{rel}: has {', '.join(wrong)}, not {' or '.join(accepted)}")
            continue
        for m in reversed(found):
            s, e = m.span(1)
            text = text[:s] + new + text[e:]
        edits.append((path, text.replace("\n", eol)))
    return errors, edits


def write_changed(edits: list[tuple[Path, str]]) -> None:
    for path, content in edits:
        data = content.encode("utf-8")
        if path.read_bytes() != data:
            path.write_bytes(data)


def apply(new: str, *accepted: str) -> list[str]:
    """Check every target first, then write them all; returns the errors, if any."""
    errors, edits = plan(accepted, new)
    if errors:
        return errors
    write_changed(edits)
    return []


def check_tag(version: str) -> int:
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s", "origin/main"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    ).stdout.strip()
    expected = f"release: v{version}"
    if subject != expected:
        print(f'just tag: origin/main is "{subject}", expected "{expected}"', file=sys.stderr)
        return 1
    return 0


def check_claims(version: str, part: str, root: Path = ROOT) -> int:
    """Succeed only if the claims table of the version `bump` would write is a file in `root`."""
    rel = f"evals/results/claims-v{bump(version, part)}.md"
    if (root / rel).is_file():
        return 0
    print(
        f"just release: {rel} is missing from this branch's tree: write it there, committed or "
        'untracked (evals/README.md, "Before a release: the claims"), then run just release again',
        file=sys.stderr,
    )
    return 1


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _first(text: str) -> str:
    lines = text.strip().splitlines()
    return lines[0] if lines else "no message"


def head_version() -> str:
    """The version committed at HEAD, whatever the tree holds."""
    rel = TARGETS[0][0].relative_to(ROOT).as_posix()
    shown = _git(ROOT, "show", f"HEAD:{rel}")
    if shown.returncode != 0:
        raise ReleaseError(f"git cannot read {rel} at HEAD: {_first(shown.stderr)}")
    found = re.search(TARGETS[0][1], shown.stdout, re.M)
    if not found:
        raise ReleaseError(f"{rel} at HEAD has no version line")
    return found.group(1)


def release_versions(part: str) -> tuple[str, str]:
    """HEAD's version and the one to release; refuses a tree that holds any other."""
    old = head_version()
    new = bump(old, part)
    errors, _ = plan((old, new), new)
    if errors:
        way_out = f"way out: run `just version {old}`, then `just release` again"
        raise ReleaseError("\n  ".join(["nothing written", *errors, way_out]))
    return old, new


def put_back(old: str, new: str) -> tuple[str, list[str]]:
    """Put HEAD's version back in the version lines, file by file, touching nothing else; returns
    that version and what could not be put back."""
    try:
        head = head_version()
    except (ReleaseError, OSError):
        head = old
    left = []
    for target in TARGETS:
        try:
            errors, edits = plan((old, new), head, [target])
            left += errors
            write_changed(edits)
        except OSError as error:
            left.append(str(error))
    return head, left


def commit_release(old: str, new: str) -> int:
    """Write `new` in every file, stage the notes and the claims table and commit; after a failure
    or Ctrl-C, HEAD's version is back in the version lines."""
    claims = f"evals/results/claims-v{new}.md"
    try:
        errors = apply(new, old, new)
        if errors:
            raise ReleaseError("; ".join(errors))
        for args in (
            ("add", "docs/release-notes", claims),
            ("commit", "-am", f"release: v{new}"),
        ):
            # not captured: git's own error reaches the terminal
            subprocess.run(["git", *args], cwd=ROOT, check=True)
    except (ReleaseError, OSError, subprocess.CalledProcessError, KeyboardInterrupt) as error:
        signal.signal(signal.SIGINT, signal.SIG_IGN)  # a second Ctrl-C must not cut the undo
        if isinstance(error, subprocess.CalledProcessError):
            why = f"git {error.cmd[1]} failed"
        else:
            why = "interrupted" if isinstance(error, KeyboardInterrupt) else str(error)
        head, left = put_back(old, new)
        if left:
            print(f"just release: {why}; version {head} could not be put back:", file=sys.stderr)
            for line in left:
                print(f"  {line}", file=sys.stderr)
        else:
            print(f"just release: {why}; version {head} was put back", file=sys.stderr)
        return 1
    return 0


def ff_main(root: Path = ROOT) -> int:
    branch = _git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if branch.returncode != 0:
        print(
            "just tag: detached HEAD, not main: run just tag from the main checkout, on main",
            file=sys.stderr,
        )
        return 1
    if branch.stdout.strip() != "main":
        print(
            f"just tag: the checkout is on {branch.stdout.strip()}, not main: "
            "run just tag from the main checkout, on main",
            file=sys.stderr,
        )
        return 1
    status = _git(root, "status", "--porcelain", "--untracked-files=no")
    if status.stdout.strip():
        paths = [line[3:] for line in status.stdout.splitlines()[:3]]
        print(
            f"just tag: the main checkout has tracked changes ({', '.join(paths)}): "
            "commit or set them aside yourself, then run just tag again",
            file=sys.stderr,
        )
        return 1
    fetch = _git(root, "fetch", "origin", "main")
    if fetch.returncode != 0:
        print(f"just tag: fetch failed: {_first(fetch.stderr)}", file=sys.stderr)
        return 1
    before = _git(root, "rev-parse", "HEAD").stdout.strip()
    merge = _git(root, "merge", "--ff-only", "--no-overwrite-ignore", "origin/main")
    if merge.returncode != 0:
        reason = _first(merge.stderr or merge.stdout)
        print(
            f"just tag: main cannot fast-forward to origin/main ({reason}): nothing was "
            "changed; settle main by hand, then run just tag again",
            file=sys.stderr,
        )
        return 1
    after = _git(root, "rev-parse", "HEAD").stdout.strip()
    short = after[:7]
    line = (
        f"main checkout: already at {short}"
        if before == after
        else f"main checkout: fast-forwarded to {short}"
    )
    if _git(root, "diff", "--quiet", before, "HEAD", "--", "uv.lock").returncode == 1:
        line += "; uv.lock changed: sync pending"
    print(line)
    return 0


def release_command(cmd: str, part: str) -> int:
    """`check-claims`, `next` or `commit-release`."""
    try:
        old, new = release_versions(part)
    except ReleaseError as error:
        print(f"just release: {error}", file=sys.stderr)
        return 1
    if cmd == "check-claims":
        return check_claims(old, part)
    if cmd == "commit-release":
        return commit_release(old, new)
    print(new)
    return 0


def write(old: str, new: str) -> int:
    if not SEMVER.match(new):
        print(f"error: `{new}` is not MAJOR.MINOR.PATCH", file=sys.stderr)
        return 1
    if new == old:
        print(f"already {old}")
        return 0
    errors = apply(new, old)
    if errors:
        print("error: nothing written", file=sys.stderr)
        for line in errors:
            print(f"  {line}", file=sys.stderr)
        return 1
    print(f"{old} -> {new} in {len(TARGETS)} files")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show", help="print the current version")
    sub.add_parser("check-tag", help="succeed only if origin/main's head is `release: v<version>`")
    sub.add_parser(
        "ff-main",
        help="fast-forward the main checkout to origin/main; refuse when not on main, "
        "with tracked changes, or when it is not a fast-forward",
    )
    s = sub.add_parser("set", help="set an exact version")
    s.add_argument("version")
    b = sub.add_parser("bump", help="bump one part of the version")
    b.add_argument("part", nargs="?", default="patch", choices=["patch", "minor", "major"])
    for name, text in (
        (
            "check-claims",
            "succeed only if evals/results/claims-v<the version to release>.md exists; "
            "write nothing",
        ),
        ("next", "print the version to release; write nothing"),
        ("commit-release", "bump to the version to release, stage and commit it"),
    ):
        r = sub.add_parser(name, help=text)
        r.add_argument("part", nargs="?", default="patch", choices=["patch", "minor", "major"])
    args = parser.parse_args()

    if args.cmd == "ff-main":
        return ff_main()
    if args.cmd in ("check-claims", "next", "commit-release"):
        return release_command(args.cmd, args.part)
    old = current()
    if args.cmd == "show":
        print(old)
        return 0
    if args.cmd == "check-tag":
        return check_tag(old)
    new = args.version if args.cmd == "set" else bump(old, args.part)
    return write(old, new)


if __name__ == "__main__":
    sys.exit(main())
