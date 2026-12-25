"""The line a `config@1` event is told by (`schemas.py` holds the type)."""

from __future__ import annotations

from typing import Any

LIMITS = (
    "batch.slots",
    "specifying.parallel",
    "context.autocompact",
    "context.maximum",
    "surface.slots",
    "surface.reservation",
    "environments",
)


def config_text(e: dict[str, Any]) -> str:
    """The line a `config@1` event is told by: the limit that changed on the board, and what
    happens to the batch (a context limit: from each Driver's next take)."""
    key = e.get("key")
    old = "inherited" if e.get("old") is None else e.get("old")
    new = "inherited" if e.get("new") is None else e.get("new")
    if key not in LIMITS:
        end = str(key).rpartition(".")[2]  # `fallback`: a key of old journal lines
        when = (
            "at the next start" if end in ("model", "escalation", "effort") else "at the next batch"
        )
        when = "from the next agent start" if end == "fallback" else when
        return (
            f"config changed on the board: {key} {old} -> {new}; applies {when}; "
            "for the Chief of Staff: tell the user, act on nothing"
        )
    was, now = e.get("old"), e.get("new")
    if key == "environments":  # names, none for no machine
        was, now = was or "none", now or "none"
    head = f"config changed on the board: {key} {was} -> {now}"
    if str(key).startswith("context."):
        return f"{head}; applies from each Driver's next take; tell the user, act on nothing"
    if key == "environments" or str(key).startswith("surface."):
        return f"{head}; from the next take; tell the user, act on nothing"
    if key != "batch.slots":
        return head
    if e.get("batch"):
        return f"{head}; {e['batch']} keeps {e.get('old')} until an order slots"
    return f"{head}; from the next open (no batch)"
