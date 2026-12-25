"""The surface's slots: a cap on the Drivers running at once across a planning surface
(`surface.slots` of the surface root's `chantier.yaml`; not set, no cap).

Each environment's slots, when described, are counted beside it (`environment_slots.py`) under
the same lock.

A worker counts as a project slot does today (`rails.held`: a CR in `working` and an open QA
order), and the surface's count is the sum over every open batch of the surface, read with no lock
as `surface_batches` reads them. When a slot frees and a limit is set, it is reserved for the
least served project that has a CR ready (held slots over own slots, lowest first; a tie goes to
the oldest last `take`, else the oldest batch); while it is reserved, another project's `take` is
refused with the reason. The live reservations are in `chantier/surface-slots.json` of the git
folder (never published), under `chantier/surface-slots.lock`. Nothing here stops a running
Driver: a limit lowered below the running workers only refuses the takes.

Every sentence the commands, the board and the wake line say about it comes from here: nothing
words it twice. Lock order: the project's lifecycle lock, then this lock, then the batch's own."""

from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from chantier.core import clock, environment_slots
from chantier.core.errors import ChantierError
from chantier.core.files import LOCK_TIMEOUT_S, try_lock, unlock, write_json
from chantier.core.repo import Repo, surface_projects
from chantier.core.surface_batches import open_record, project_store

if TYPE_CHECKING:
    from chantier.core.records import BatchRecord

FILE = "surface-slots.json"
LOCK = "surface-slots.lock"
HELD_BACK = "slots held back: "
_depth: dict[str, int] = {}  # the locks this process holds, by path: taken again, not waited for


@dataclass(frozen=True)
class Load:
    """One project's open batch: its workers, its own slots, the CR it could take now (None: no
    slot free, paused, budget spent or every queued CR waits) and the time of its last `take`,
    else of its start."""

    project: str
    batch: str
    held: int
    slots: int
    ready: str | None
    since: str

    @property
    def ratio(self) -> float:
        return self.held / self.slots if self.slots else float("inf")


@dataclass(frozen=True)
class Surface:
    """The surface now: the limit, every project's load and the live reservations."""

    limit: int
    loads: list[Load]
    reserved: list[dict[str, Any]]

    @property
    def running(self) -> int:
        return sum(x.held for x in self.loads)

    def load_of(self, project: str) -> Load | None:
        return next((x for x in self.loads if x.project == project), None)


def project_of(repo: Repo) -> str:
    """The project's name in the surface: its folder's under `projects/`."""
    return (repo.project_dir or repo.root).name


def cap(repo: Repo) -> int | None:
    """`surface.slots`, None for no cap (the shipped default, and a project that plans in its own
    repository). A configuration problem in the key is a refusal naming it."""
    if not repo.external:
        return None
    from chantier import plugin_files  # noqa: PLC0415 - lazy: the plugin's files

    found = plugin_files.read_surface_limits(repo)
    if found.problems:
        raise ChantierError("; ".join(found.problems))
    return found.slots


def reservation_seconds(repo: Repo) -> int | None:
    """How long a freed slot waits for its project (`surface.reservation`), None with no value."""
    from chantier import plugin_files  # noqa: PLC0415

    return plugin_files.read_surface_limits(repo).reservation


def _where(repo: Repo) -> str:
    """The surface's file as the user types it, for the sentences."""
    from chantier.playbook import config, layers  # noqa: PLC0415

    return layers.display(repo, repo.surface_root / config.FILE)


@contextlib.contextmanager
def locked(repo: Repo, active: bool = True) -> Iterator[None]:
    """The surface lock, held for the check, the batch's write and the reservation's: none when the
    project has no surface or no limit is set and no environment is described. Taken again in the
    same process, it is not waited for."""
    if not active or (cap(repo) is None and not environment_slots.described(repo)):
        yield
        return
    path = repo.git_dir / "chantier" / LOCK
    key = path.as_posix()
    if _depth.get(key):
        _depth[key] += 1
        try:
            yield
        finally:
            _depth[key] -= 1
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+") as f:
        deadline = time.monotonic() + LOCK_TIMEOUT_S
        while not try_lock(f):
            if time.monotonic() > deadline:
                raise ChantierError(f"the surface's slots are locked for over {LOCK_TIMEOUT_S} s")
            time.sleep(0.05)
        _depth[key] = 1
        try:
            yield
        finally:
            _depth.pop(key, None)
            with contextlib.suppress(Exception):
                unlock(f)


def _load(repo: Repo, name: str, d: BatchRecord, events_of: Any, full: bool) -> Load:
    from chantier import rails  # noqa: PLC0415 - lazy pydantic
    from chantier.core.records import read_events  # noqa: PLC0415
    from chantier.status.words import next_to_start  # noqa: PLC0415

    ready = None
    since = d.created or ""
    open_slot = d.status == "running" and not d.closing and rails.slot_free(d)
    if open_slot and not full and any(c.status in {"queued", "blocked"} for c in d.crs):
        store, folder = (
            events_of  # a blocked CR's way back is in the events, as a queued one's turn
        )
        events = read_events(store, folder)
        ready = next_to_start(d, events)
        if ready:
            takes = [e.t for e in events if e.kind == "take"]
            since = takes[-1] if takes else since
    return Load(name, d.id, len(rails.held(d)), d.slots, ready, since)


def loads(repo: Repo, d: BatchRecord | None = None) -> list[Load]:
    """Every open batch of the surface, this project's from `d` when given (the record the caller
    holds), the others' from their `batch.json`, read with no lock."""
    own = project_of(repo)
    full = environment_slots.all_full(repo, d) is not None  # then no project has a CR ready
    out: list[Load] = []
    for name in surface_projects(repo.surface_root):
        if name == own and d is not None:
            out.append(_load(repo, name, d, (repo.store, repo.batch_dir(d.id)), full))
            continue
        record, _ = open_record(name, repo)
        if record is not None:
            store = project_store(name, repo)
            out.append(_load(repo, name, record, (store, store.root / "4-batch"), full))
    return out


def _path(repo: Repo) -> Any:
    return repo.git_dir / "chantier" / FILE


def _read(repo: Repo) -> list[dict[str, Any]]:
    """The reservations the file holds, lapsed or not; none when it is absent or unreadable."""
    try:
        data = json.loads(_path(repo).read_text(encoding="utf-8"))
        items = data["reservations"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [r for r in items if isinstance(r, dict) and isinstance(r.get("until"), str)]


def _lapsed(r: dict[str, Any]) -> bool:
    try:
        return clock.seconds_until(r["until"]) <= 0
    except (ValueError, KeyError):
        return True


def _live(items: list[dict[str, Any]], found: list[Load]) -> list[dict[str, Any]]:
    """The reservations still held: not lapsed, and for a project that still has a CR ready."""
    ready = {x.project for x in found if x.ready}
    return [r for r in items if r.get("project") in ready and not _lapsed(r)]


def view(repo: Repo, d: BatchRecord | None = None) -> Surface | None:
    """The surface now, None when no limit is set. Reads only: a lapsed reservation is left in
    the file for the next write to drop."""
    limit = cap(repo)
    if limit is None:
        return None
    found = loads(repo, d)
    return Surface(limit, found, _live(_read(repo), found))


def ranked(found: list[Load]) -> list[Load]:
    """The projects with a CR ready, least served first: held slots over own slots, lowest first;
    on a tie the oldest last `take` (else the oldest batch), then the name."""
    return sorted((x for x in found if x.ready), key=lambda x: (x.ratio, x.since, x.project))


def _by_project(s: Surface) -> str:
    return ", ".join(f"{x.project} {x.held}" for x in s.loads if x.held)


def _raise_it(repo: Repo) -> str:
    return f"the user raises surface.slots ({_where(repo)} or the board's Configuration page)"


def full_text(repo: Repo, s: Surface) -> str:
    """The sentence when the surface runs its limit, or more."""
    if s.running > s.limit:
        return (
            f"{HELD_BACK}the surface runs {s.running} workers, above its limit of {s.limit} "
            f"({_by_project(s)}); nothing is stopped: the load falls at each hand-back; wait, "
            f"or {_raise_it(repo)}"
        )
    return (
        f"{HELD_BACK}the surface runs {s.running} of its {s.limit} workers ({_by_project(s)}); "
        f"wait for a hand-back, or {_raise_it(repo)}"
    )


def reserved_text(repo: Repo, s: Surface, r: dict[str, Any]) -> str:
    """The sentence when the free slot is reserved for another project."""
    who = s.load_of(r["project"])
    served = f"{who.held} of {who.slots} slots held" if who else "?"
    return (
        f"{HELD_BACK}the free surface slot is reserved for {r['project']} until "
        f"{clock.local_hhmm(r['until'])} (less served: {served}, {r['cr']} ready); wait for it "
        f"to take its CR or for the reservation to lapse, or {_raise_it(repo)}"
    )


def held_back(repo: Repo, d: BatchRecord, s: Surface | None = None) -> str | None:
    """Why the surface refuses this project a slot now, the sentence, else None: no limit, or a
    slot free for it. The rule `take` applies: the surface full or above its limit; else a free
    slot that is not left once the slots reserved for other projects are put aside."""
    s = s or view(repo, d)
    if s is None:
        return None
    if s.running >= s.limit:
        return full_text(repo, s)
    others = [r for r in s.reserved if r.get("project") != project_of(repo)]
    if s.limit - s.running - len(others) <= 0:
        return reserved_text(repo, s, others[0])
    return None


def refusal(repo: Repo, d: BatchRecord, what: str) -> str | None:
    """The refusal of a `take` or an `order qa`: `no surface slot for <what>: ...`, else None."""
    why = held_back(repo, d)
    return f"no surface slot for {what}: {why[len(HELD_BACK) :]}" if why else None


def check(repo: Repo, d: BatchRecord, what: str) -> None:
    """Refuse a `take` (what: the CR id) or an `order qa` the surface cannot give a slot."""
    if (why := refusal(repo, d, what)) is not None:
        raise ChantierError(why)


def consume(repo: Repo) -> None:
    """The project's take used up its reservation: it is dropped, with the lapsed ones. Under the
    surface lock."""
    if cap(repo) is None:
        return
    items = _read(repo)
    mine = project_of(repo)
    kept: list[dict[str, Any]] = []
    used = False
    for r in items:
        if _lapsed(r):
            continue
        if r.get("project") == mine and not used:
            used = True
            continue
        kept.append(r)
    if kept != items:
        write_json(_path(repo), {"schema": 1, "reservations": kept})


def reserve(repo: Repo, freed_by: str, count: int = 1) -> list[dict[str, Any]]:
    """Reserve the slots a saved change freed (`count`), under the surface lock: each for the first
    project the ranking gives that has no reservation yet, unless the free slots outside the
    reservations already cover it. Returns the reservations made; each has `own`, True when the
    project is the one whose change freed the slot (no line is told)."""
    limit, seconds = cap(repo), reservation_seconds(repo)
    if limit is None or not seconds:
        return []
    found = loads(repo)
    items = _live(_read(repo), found)
    made: list[dict[str, Any]] = []
    free = limit - sum(x.held for x in found)
    for _ in range(count):
        unreserved = free - len(items)
        taken = {r["project"] for r in items}
        wanting = [x for x in ranked(found) if x.project not in taken]
        covered = unreserved - 1  # the free slots before this one serve the first of the ranking
        if unreserved <= 0 or covered >= len(wanting):
            break
        pick = wanting[covered]
        entry = {
            "project": pick.project,
            "batch": pick.batch,
            "cr": pick.ready,
            "made": clock.now(),
            "until": clock.after(seconds),
            "from": freed_by,
        }
        items.append(entry)
        made.append({**entry, "own": pick.project == project_of(repo)})
    if made:
        write_json(_path(repo), {"schema": 1, "reservations": items})
    return made
