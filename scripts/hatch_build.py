"""The wheel's build hook: a checkout's wheel points at its source, any other wheel is a copy.

Why: uv caches the wheel it builds from a local source and builds again only when `pyproject.toml`
changes, so a wheel that copies the code stays old while the checkout moves on, its cards read
live beside it. The wheel of a checkout of chantier therefore holds one `.pth` file, which adds
the checkout's source folder to the Python path: the cached wheel stays right, and Python reads
the checkout at each start. A checkout is a source root that holds `.git` (a folder, or a linked
worktree's file) and is not inside a cache folder (no `CACHEDIR.TAG` on it or above it): the git
checkout uv makes in its cache for a `git+` source gets the copy.

uv does not rebuild for a change to this file alone: a change that must reach built wheels also
changes `pyproject.toml`.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

SOURCE = "skills/chantier/scripts/cli/src"
PTH = "_chantier_checkout.pth"


class CheckoutHook(BuildHookInterface):
    """Fill the `standard` wheel; the dev mode's `editable` one takes `dev-mode-dirs`."""

    temporary: tempfile.TemporaryDirectory[str] | None = None

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        if version != "standard":
            return
        root = Path(self.root).resolve()
        source = root / SOURCE
        files = build_data["force_include"]
        cached = any((folder / "CACHEDIR.TAG").exists() for folder in (root, *root.parents))
        if (root / ".git").exists() and not cached:
            self.temporary = tempfile.TemporaryDirectory()
            pth = Path(self.temporary.name) / PTH
            # `!a`: plain ASCII, whatever the path, so every locale's Python reads it
            pth.write_text(f"import sys; sys.path.append({str(source)!a})\n", encoding="ascii")
            files[str(pth)] = PTH
            return
        # file by file: a forced folder would take a loose `.pyc` with it
        for file in (source / "chantier").rglob("*"):
            name = file.relative_to(source)
            if file.is_file() and "__pycache__" not in name.parts and file.suffix != ".pyc":
                files[str(file)] = name.as_posix()

    def finalize(self, version: str, build_data: dict[str, Any], artifact_path: str) -> None:
        if self.temporary:
            self.temporary.cleanup()
