"""Where a CR's Driver runs: the main machine (the Board's) or a machine that logged in under a
name (`CrEntry.environment`), and, per name that has held the CR, its `Place`. A path of another
machine is kept and printed as that machine gave it, and the Board never opens it."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from chantier.core import observation
from chantier.core.clock import now, seconds_until
from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.observation import Observation
from chantier.core.record_base import Record

if TYPE_CHECKING:
    from chantier.core.records import BatchRecord, CrEntry

MAIN = "the main machine"


class Place(Record):
    """A CR on one machine that held it: its worktree, its files folder, and the last thing that
    machine said of the worktree, with its time `at`. `left` is the head the main machine's own
    worktree had when the CR moved there: that worktree is a leftover until its head changes."""

    worktree: str = ""
    files: str = ""
    seen: dict[str, Any] | None = None
    left: str = ""
    # what the machine's long gate last said, `{"state": "running" or "queued", "at": <time>}`
    gate: dict[str, str] | None = None


def same(a: str | None, b: str | None) -> bool:
    """Whether two names are one machine; None is the main one."""
    return (a or "").casefold() == (b or "").casefold()


def served_to(c: CrEntry) -> bool:
    """Whether this command comes from the machine that holds `c`, another than the main one."""
    return bool(c.environment) and same(observation.environment(), c.environment)


def refuse_other(c: CrEntry) -> None:
    """Refuse (exit 3) a command of a logged-in machine on a CR it does not hold."""
    if not served_to(c):
        raise ChantierError(
            f"{c.id} is with a Driver on {c.environment or MAIN}; this machine is "
            f"{observation.environment()}: stop",
            EXIT_CONFLICT,
        )


def told_by_holder(c: CrEntry) -> Observation:
    """What this command's caller, the holder, says of the CR's worktree; refused when there is
    none there."""
    if (told := observation.told(c.id)) is not None:
        return told
    place = c.places.get(c.environment or "")
    raise ChantierError(
        f"{c.id}: no worktree at {place.worktree if place else '?'} on {c.environment}: create "
        f"it first (`git worktree add -b {c.branch} <worktree> <base>`)",
        EXIT_PRECONDITION,
    )


def tail(c: CrEntry) -> str:
    """What a row of a CR held elsewhere adds."""
    return f" on {c.environment}" if c.environment else ""


def shown(c: CrEntry) -> str:
    """The CR's worktree where a path of another machine must not show: `on <name>`."""
    return f"on {c.environment}" if c.environment else c.worktree


def worktree_of(c: CrEntry) -> str:
    """The worktree on the machine that holds the CR, as that machine names it."""
    if not c.environment:
        return c.worktree
    place = c.places.get(c.environment)
    return place.worktree if place else ""


def away(c: CrEntry) -> bool:
    """Whether the CR's worktree is read from what its machine said. Not for a CR of this machine,
    and not for the main machine's own commands on a CR held elsewhere once the Driver's lease has
    ended and a worktree of its own is there (the stack driver's restack)."""
    if not c.environment:
        return False
    if observation.environment() is not None or (c.lease is not None and not c.lease.ended):
        return True
    if not c.worktree or not Path(c.worktree).is_dir():
        return True
    place = c.places.get(c.environment)
    return (
        place is not None
        and bool(place.left)
        and place.left
        == git("rev-parse", "--verify", "--quiet", "HEAD", cwd=c.worktree, check=False)
    )


def seen(c: CrEntry) -> Observation | None:
    """What is known of the worktree of a CR held elsewhere: what this command's caller says,
    else the last thing kept."""
    if not c.environment:
        return None
    if same(observation.environment(), c.environment) and (told := observation.told(c.id)):
        return told
    place = c.places.get(c.environment)
    return Observation.model_validate(place.seen) if place and place.seen else None


def unknown(c: CrEntry) -> bool:
    """Whether the CR's worktree is read from its machine and nothing says what it holds: the
    machine has told nothing, and the command does not come from it."""
    return away(c) and seen(c) is None and not same(observation.environment(), c.environment)


def not_seen(c: CrEntry) -> str:
    return f"not seen yet on {c.environment}"


def _unit_cr(d: BatchRecord, unit: str) -> CrEntry | None:
    """The CR a lease of `unit` is used for: the unit, else the command's CR."""
    by_id = {x.id: x for x in d.crs}
    return by_id.get(unit) or by_id.get(observation.command_cr() or "")


def refuse_machine(d: BatchRecord, unit: str, number: int | None) -> None:
    """Refuse (exit 3) a `--lease` command from a machine that does not hold its CR. The main
    machine may work on a CR held elsewhere once the Driver's lease has ended (the stack driver's
    restack)."""
    c = None if number is None else _unit_cr(d, unit)
    here = observation.environment()
    if c is None or same(here, c.environment):
        return
    if here is None and (c.lease is None or c.lease.ended):
        return
    raise ChantierError(
        f"{c.id} is with a Driver on {c.environment or MAIN}; this machine is {here or MAIN}: stop",
        EXIT_CONFLICT,
    )


def _keep(d: BatchRecord, unit: str) -> None:
    """Keep what the machine that holds `unit` says of its worktree."""
    c = next((x for x in d.crs if x.id == unit), None)
    if c is None or not c.environment or not same(observation.environment(), c.environment):
        return
    if (told := observation.told(c.id)) is None:
        return
    place = c.places.get(c.environment) or Place()
    kept = {**told.model_dump(mode="json"), "at": now()}
    c.places = {**c.places, c.environment: place.model_copy(update={"seen": kept})}


def mark_gate(c: CrEntry, state: str) -> None:
    """Keep what the holder's long gate says of itself; empty: it has none."""
    if not c.environment:
        return
    place = c.places.get(c.environment) or Place()
    if not state and place.gate is None:
        return
    until = c.lease.expires if c.lease else now()
    mark = {"state": state, "until": until} if state else None
    c.places = {**c.places, c.environment: place.model_copy(update={"gate": mark})}


def gate_there(c: CrEntry) -> str | None:
    """`gate running on <name>` or `gate queued on <name>`: what the gate's command on the CR's
    machine last said, until the lease that saying renewed runs out, unless it ended since."""
    place = c.places.get(c.environment or "")
    if place is None or place.gate is None or c.lease is None:
        return None
    if c.lease.ended or c.lease.suspended or seconds_until(place.gate["until"]) <= 0:
        return None
    return f"gate {place.gate['state']} on {c.environment}"


def claimed(d: BatchRecord, unit: str, number: int | None) -> None:
    """At a lease claim: refuse a number from the wrong machine, and keep what the holder says of
    its worktree."""
    refuse_machine(d, unit, number)
    _keep(d, unit)
