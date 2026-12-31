"""The Foreman's repair ask, `question batch repair <folder>: <check> red on <crs>: <cause>`, and
when it has waited long enough for the Foreman to add the repair CR itself."""

from __future__ import annotations

from chantier.core import clock
from chantier.core.records import AskRecord, BatchRecord

WAIT_MINUTES = 20  # what the Site Manager has to answer the ask, read or not
PREFIX = "question batch repair "
ASK = f'`asks "{PREFIX}<folder>: <check> red on <crs>: <cause>"`'


def folder_name(path: str) -> str:
    """The CR folder's own name, of a folder or of a specification file in it."""
    parts = path.strip().replace("\\", "/").rstrip("/").split("/")
    return parts[-2] if len(parts) > 1 and parts[-1].endswith(".md") else parts[-1]


def asked_folder(text: str) -> str | None:
    """The folder a repair ask names, as written; None for any other ask."""
    if not text.startswith(PREFIX):
        return None
    folder, sep, _ = text[len(PREFIX) :].partition(": ")
    return folder.strip() if sep and folder.strip() else None


def minutes_left(ask: AskRecord) -> float:
    """What is left of the Site Manager's wait; 0 or less when it is over."""
    return WAIT_MINUTES - (clock.age_minutes(ask.sent) or 0)


def unanswered(d: BatchRecord) -> list[tuple[str, AskRecord]]:
    """Each repair folder whose latest ask has waited its time with no answer, as the ask writes
    it, and that ask. An answer is any order of the Site Manager since (an order the Foreman
    records as its own carries no `applied`), or an `order add` of that folder."""
    latest = {folder_name(f): (f, a) for a in d.asks if (f := asked_folder(a.text))}
    return [
        (folder, ask)
        for name, (folder, ask) in latest.items()
        if ask.sent is not None
        and minutes_left(ask) <= 0
        and not any(
            (o.sent or "") >= ask.sent
            and (o.applied is not None or (o.kind == "add" and folder_name(o.note) == name))
            for o in d.orders
        )
    ]
