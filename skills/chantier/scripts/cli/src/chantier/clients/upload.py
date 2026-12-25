"""The CR's files a Driver's machine sends with `verdict`, `ship`, `handback ready` and
`note --draft`, from its files folder, within what the Board takes in one request: the `work/`
files and `delivery.md` first, whole or not at all, then the `evidence/` files that fit."""

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path
from typing import Any

from chantier.board.api.times import MAX_FRAME
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError

SENT = {
    "verdict": ("work/verify.md",),
    "ship": ("work/pr-body.md",),
    "handback": ("work/pr-body.md", "delivery.md"),
}
EVIDENCE = ("verdict", "handback")
MARGIN = 1024  # bytes left for what the request's JSON adds around the files


def _regular(folder: Path, path: Path) -> Path:
    """`path`, refused when it is a link or leads out of the files folder."""
    out = path.absolute().is_relative_to(folder.absolute()) and not path.resolve().is_relative_to(
        folder.resolve()
    )
    if path.is_symlink() or out:
        raise ChantierError(
            f"remote: {path.as_posix()} is a link: a link is not carried; nothing sent",
            EXIT_PRECONDITION,
        )
    return path


def _draft(given: str, folder: Path | None) -> tuple[str, Path]:
    """The `note --draft` file and its place in the CR's folder: its own in the files folder,
    else under `work/`."""
    path = Path(given).expanduser().absolute()
    if not path.is_file():
        raise ChantierError(f"note --draft <path of an existing file>, not {given!r}", EXIT_USAGE)
    _regular(folder or path.parent, path)
    if folder is not None and path.is_relative_to(folder.absolute()):
        return path.relative_to(folder.absolute()).as_posix(), path
    return f"work/{path.name}", path


def _wanted(args: argparse.Namespace, folder: Path | None) -> list[tuple[str, Path, bool]]:
    """What the command carries: each file's place, its path here and whether it must go."""
    if args.cmd == "note":
        return [(*_draft(args.draft, folder), True)] if getattr(args, "draft", None) else []
    if folder is None or (args.cmd == "handback" and args.result != "ready"):
        return []
    found = [(rel, folder / rel, True) for rel in SENT.get(args.cmd, ())]
    if args.cmd in EVIDENCE:
        under = sorted((folder / "evidence").rglob("*"))
        found += [(p.relative_to(folder).as_posix(), p, False) for p in under]
    return [(rel, _regular(folder, p), must) for rel, p, must in found if p.is_file()]


def attach(args: argparse.Namespace, folder: Path | None, body: dict[str, Any]) -> None:
    """Add the command's files to its request's `caller`; say the `evidence/` files left out."""
    wanted = _wanted(args, folder)
    if not wanted:
        return
    room = MAX_FRAME - len(json.dumps(body).encode("utf-8")) - MARGIN
    files: dict[str, str] = {}
    left = []
    for rel, path, must in wanted:
        # its size in the request: base64 and its name, quoted
        size = 4 * ((path.stat().st_size + 2) // 3) + len(json.dumps(rel)) + 6
        if size > room:
            if must:
                raise ChantierError(
                    f"remote: {rel} is too large to send: the Board takes at most "
                    f"{MAX_FRAME // (1024 * 1024)} MB a request; nothing sent",
                    EXIT_PRECONDITION,
                )
            left.append(rel)
            continue
        room -= size
        files[rel] = base64.b64encode(path.read_bytes()).decode("ascii")
    if left:
        print(
            f"warning: left out, more than the Board takes in one request "
            f"({MAX_FRAME // (1024 * 1024)} MB): {', '.join(left)}",
            file=sys.stderr,
        )
    body["caller"]["files"] = files
