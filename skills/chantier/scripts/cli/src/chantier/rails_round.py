"""What a Driver's round checks: the worktree's fingerprint, and a round on which nothing
happened."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

from chantier.core.errors import EXIT_BUDGET, EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.rounds import round_limit
from chantier.rails import check_amount, check_budget


def worktree_print(wt: Path | None) -> dict[str, Any]:
    """The worktree's head and a fingerprint of its uncommitted and untracked content, by read-only
    git commands and file reads. Empty when the worktree is not there."""
    if wt is None or not wt.is_dir():
        return {}
    head = git("rev-parse", "HEAD", cwd=wt, check=False)
    import hashlib  # noqa: PLC0415 - slow import

    h = hashlib.sha1()
    h.update(git("status", "--porcelain", "--untracked-files=normal", cwd=wt, check=False).encode())
    h.update(git("diff", "HEAD", cwd=wt, check=False).encode())
    for name in sorted(
        git("ls-files", "--others", "--exclude-standard", "-z", cwd=wt, check=False).split("\0")
    ):
        if not name:
            continue
        h.update(name.encode())
        with contextlib.suppress(OSError):
            h.update((wt / name).read_bytes())
    return {"wt_head": head, "wt_state": h.hexdigest()[:16]}


def check_stray_round(events: list[EventRecord], c: CrEntry, now_print: dict[str, Any]) -> None:
    """A round on which nothing happened is refused (exit 2): the CR has a round, no event but a
    round was logged since the last one, and the worktree is the same as when it was counted."""
    last = next((i for i in range(len(events) - 1, -1, -1) if events[i].kind == "round"), None)
    if not c.round or last is None:
        return
    if any(e.kind != "round" for e in events[last + 1 :]):
        return
    before = {k: getattr(events[last], k) for k in ("wt_head", "wt_state")}
    if before["wt_head"] and now_print and before != {k: now_print.get(k) for k in before}:
        return
    raise ChantierError(
        f"{c.id}: round {c.round} was counted and nothing happened since (no note, the "
        f"worktree unchanged): start that round's coder; to read the facts, `handoff {c.id}`; "
        "if a new round is really needed, note why first",
        EXIT_PRECONDITION,
    )


def check_round(d: BatchRecord, c: CrEntry) -> int:
    """A round is counted before its Coder starts; past the budget, or past the limit, only the
    user grants more. The budget is checked first: when both are spent, more rounds alone would
    not let the Driver go on."""
    check_budget(d)
    check_amount(d, c)
    limit = round_limit(d, c)
    if c.round >= limit:
        raise ChantierError(
            f"{c.id}: round limit {limit} reached; hand back `blocked rounds:`, only the "
            "user grants more (`order rounds`)",
            EXIT_BUDGET,
        )
    return limit
