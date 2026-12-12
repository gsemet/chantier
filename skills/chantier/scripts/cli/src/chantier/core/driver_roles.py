"""The Driver role of a unit of a batch, from the record: one rule, read by the `context:` line
and by the cost shares."""

from __future__ import annotations

from chantier.core.record_base import Record
from chantier.core.records import BatchRecord

CR_DRIVER = "cr-driver"
KIND_ROLES = {
    "release": "release-driver",
    "study": "study-driver",
    "pruning": "pruning-driver",
}


def unit_role(d: BatchRecord, unit: str) -> str | None:
    """The Driver role of a unit named as the log's `agent` events name it: `stack`, a CR, or a
    QA order; `None` for a unit the record does not hold."""
    if unit == "stack":
        return "stack-driver"
    for c in d.crs:
        if c.id == unit:
            return KIND_ROLES.get(c.kind, CR_DRIVER)
    if any(o.id == unit for o in d.orders):
        return "qa-driver"
    return None


def agent_unit(d: BatchRecord, agent: str | None) -> tuple[str, Record | None]:
    """The Driver role of the unit an agent runs, and the record holding its limits: a CR, the
    stack, then a QA order; with no agent, the CR Driver's role and no record."""
    if agent:
        for c in d.crs:
            if c.agent == agent:
                return KIND_ROLES.get(c.kind, CR_DRIVER), c
        if d.stack_agent == agent:
            return "stack-driver", d
        for o in d.orders:
            if o.agent == agent:
                return "qa-driver", o
    return CR_DRIVER, None
