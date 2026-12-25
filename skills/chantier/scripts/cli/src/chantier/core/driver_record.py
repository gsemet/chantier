"""The record of what a Driver on another machine sent of its spend."""

from __future__ import annotations

from chantier.core.record_base import Record


class DriverFigures(Record):
    """The last figures a thread of a machine sent for a CR (`commands/cost/sent_rows.py`):
    `received` by the Board's clock, `figures` the JSON as sent, on one line."""

    machine: str = ""
    thread: str = ""
    cr: str = ""
    received: str = ""
    figures: str = ""
