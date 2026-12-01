"""Links for the tests: a symlink or a junction (`mklink /J`, Windows only) to a folder."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

NO_LINK = "this OS does not let the test make a link; the escape is not checked"
LINK_KINDS = ["symlink", "junction"]


def junction(link: Path, target: Path) -> None:
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True
    )


def link_folder(link: Path, target: Path) -> None:
    """A symlink to a folder, or on Windows without the privilege a junction (a reparse point)."""
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        junction(link, target)


def link_of(kind: str, link: Path, target: Path) -> None:
    """A folder link of one kind: a symlink (skipped where the OS refuses one), or a junction
    (Windows only, through `mklink /J`)."""
    if kind == "junction" and os.name != "nt":
        pytest.skip("a junction is Windows' own")
    try:
        if kind == "symlink":
            os.symlink(target, link, target_is_directory=True)
        else:
            junction(link, target)
    except (OSError, NotImplementedError, subprocess.CalledProcessError):
        pytest.skip(NO_LINK)


def link_file(link: Path, target: Path) -> None:
    """A file symlink, skipped where the OS lets the test make none (Windows without the symlink
    privilege: a junction is a folder link only)."""
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("this OS does not let the test make a file symlink")
