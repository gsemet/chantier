"""An archived CR's `STATUS.json` steps, read the one way the History page and `batch.times`
share. It only reads: a missing folder or file and an unreadable one are told apart."""

from __future__ import annotations

import json
from typing import Any

OK = "ok"
MISSING = "missing"
UNREADABLE = "unreadable"


def read_steps(store: Any, archive: str | None) -> tuple[list[dict[str, Any]], str]:
    """The archived CR's `steps` and how the read went: `missing` with no folder or no
    `STATUS.json`, `unreadable` for a file that is there but is not JSON with a `steps` list."""
    if not archive or not isinstance(archive, str):
        return [], MISSING
    rel = f"{archive.rstrip('/')}/STATUS.json"
    try:
        if not store.is_file(rel):
            return [], MISSING
        found = json.loads(store.read_text(rel))
        steps = found.get("steps") if isinstance(found, dict) else None
        if not isinstance(steps, list):
            raise ValueError("no steps")
    except (OSError, ValueError):
        return [], UNREADABLE
    return [s for s in steps if isinstance(s, dict)], OK
