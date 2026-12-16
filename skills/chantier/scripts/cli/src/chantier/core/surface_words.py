"""What the commands say about the surface's slots beside a refusal: the `status` lines, the
reason a free slot of the project stays empty, and the words of a `take` (`surface_slots.py` holds
the rule and the sentences of the refusals)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from chantier.core import surface_slots
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo

if TYPE_CHECKING:
    from chantier.core.records import BatchRecord, EventRecord


def _events(repo: Repo, d: BatchRecord, given: list[EventRecord] | None) -> list[EventRecord]:
    """The batch's events: the caller's, else read from the batch's folder (a record or an
    unreadable folder gives none)."""
    from chantier.core.records import read_events  # noqa: PLC0415

    return given if given is not None else read_events(repo.store, repo.batch_dir(d.id))


def take_words(repo: Repo, d: BatchRecord, new_slot: bool) -> str:
    """`, surface W of L` for the line of a `take`, the record `d` being the one just changed;
    empty when no limit is set. A take of a new slot uses up the project's own reservation."""
    s = surface_slots.view(repo, d)
    if new_slot:
        surface_slots.consume(repo)
    return f", surface {s.running} of {s.limit}" if s else ""


def slots_view(
    repo: Repo, d: BatchRecord, events: list[EventRecord] | None = None
) -> dict[str, Any]:
    """The `slots` figure of the board and the dashboard: the project's `taken` and `total`, and
    with a limit set the surface's (`running`, `limit`, `others` by project, `above`, and the
    live reservation's project and end) and the `reason` the free slot of the project is not
    filled; `surface` and `reason` are None with no limit."""
    from chantier import rails  # noqa: PLC0415

    out: dict[str, Any] = {
        "taken": len(rails.held(d)),
        "total": d.slots,
        "surface": None,
        "reason": None,
    }
    try:
        s = surface_slots.view(repo, d)
    except ChantierError:
        return out
    if s is None:
        return out
    own = surface_slots.project_of(repo)
    booked = s.reserved[0] if s.reserved else None
    out["surface"] = {
        "running": s.running,
        "limit": s.limit,
        "others": {x.project: x.held for x in s.loads if x.project != own and x.held},
        "above": s.running > s.limit,
        "reserved_for": booked["project"] if booked else None,
        "until": booked["until"] if booked else None,
    }
    out["reason"] = idle_text(repo, d, s, events)
    return out


def status_lines(repo: Repo, d: BatchRecord, events: list[EventRecord] | None = None) -> list[str]:
    """The `slots:` line of `status` when a limit is set, with the sentence that says why a free
    slot of the project is not filled; nothing with no limit."""
    from chantier import rails  # noqa: PLC0415

    try:
        s = surface_slots.view(repo, d)
    except ChantierError:
        return []  # a bad `surface` key is named by `take` and `order qa`, not here
    if s is None:
        return []
    line = f"slots: {len(rails.held(d))} of {d.slots} held; surface {s.running} of {s.limit}"
    why = idle_text(repo, d, s, events)
    return [line, *([why] if why else [])]


def idle_text(
    repo: Repo,
    d: BatchRecord,
    s: surface_slots.Surface | None = None,
    events: list[EventRecord] | None = None,
) -> str | None:
    """The first sentence that says why the project's free slot is not filled, else None (no free
    slot, or one the next `take` fills). A CR the budget does not stop is takeable by
    `words.takeable`: the same list as `next`."""
    from chantier import rails  # noqa: PLC0415
    from chantier.status.words import next_to_start, waits  # noqa: PLC0415

    if not rails.slot_free(d) or d.status not in ("running", "paused"):
        return None
    if rails.over_budget(d):
        try:
            rails.check_budget(d)
        except ChantierError as e:
            return str(e)
    if d.status == "paused":
        return "slots idle: the batch is paused"
    if next_to_start(d, _events(repo, d, events)) is None:
        queued = [c for c in d.crs if c.status == "queued"]
        if not queued:
            return "slots idle: no queued CR"
        said = "; ".join(f"{c.id} {_why_not(d, c, waits(d, c))}" for c in queued)
        return f"slots idle: every queued CR waits: {said}"
    return _held_back(repo, d, s)


def _why_not(d: BatchRecord, c: Any, waiting: list[str]) -> str:
    """What a queued CR with nothing to start it waits for: its `after`, its hold, else its turn."""
    from chantier import rails  # noqa: PLC0415

    if waiting:
        return f"waits for {', '.join(waiting)}"
    if rails.is_held(c):
        return f"is held (order {c.held}): only the user's `order unhold` releases it"
    return "waits for its turn"


def _held_back(repo: Repo, d: BatchRecord, s: surface_slots.Surface | None = None) -> str | None:
    """`surface_slots.held_back`, None when the surface's key is unreadable (a configuration
    problem that only `take` and `order qa` name)."""
    try:
        return surface_slots.held_back(repo, d, s)
    except ChantierError:
        return None


def take_held_back(
    repo: Repo, d: BatchRecord, events: list[EventRecord] | None = None
) -> str | None:
    """The sentence when the project has a free slot and a CR ready that the surface holds back
    (`next` gives it in place of the `take` line), else None."""
    from chantier import rails  # noqa: PLC0415
    from chantier.status.words import next_to_start  # noqa: PLC0415

    if d.status != "running" or not rails.slot_free(d):
        return None
    if next_to_start(d, _events(repo, d, events)) is None:
        return None
    return _held_back(repo, d)
