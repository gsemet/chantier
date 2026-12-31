"""Each environment's slots, as the `environments` key describes them (a hard limit beside the
batch's slots and `surface.slots`).

A worker counts on the machine that holds it: a CR in `working` on its environment, an open QA
order on the main machine (the entry marked `main: yes`; with none, it has no limit of its own).
The count is the sum over every open batch of the surface, read with no lock as `surface_batches`
reads them; a `take` checks and writes under the surface's lock (`surface_slots.locked`). A limit
lowered below what runs stops nobody; it only refuses the takes. A CR may wait for an environment
(`take --later`): the record holds the wait, and it takes no slot.

Nothing here reads a tag or a sentence, chooses a machine or orders them."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from chantier.core import environments
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo, surface_projects
from chantier.core.surface_batches import open_record
from chantier.core.waits import open_counted
from chantier.playbook.environments_check import Described

if TYPE_CHECKING:
    from chantier.core.records import BatchRecord, CrEntry


class Row(NamedTuple):
    """One described environment and who holds its slots, by project."""

    entry: Described
    by_project: dict[str, int]

    @property
    def held(self) -> int:
        return sum(self.by_project.values())

    @property
    def free(self) -> int:
        return max(self.entry.slots - self.held, 0)


class Wait(NamedTuple):
    """A CR that waits for an environment, and what the steering session does about it."""

    cr: str
    environment: str
    why: str
    freed: bool  # it was full, and a slot is free there now
    check: bool  # nothing here will tell when: the machine is to be checked by the host's means
    gone: bool  # the environment is described no more: `take` refuses its name


def described(repo: Repo) -> list[Described]:
    """The environments as described, none when the key is not set. A configuration problem is a
    refusal naming it."""
    from chantier.playbook.layers_key import read_key  # noqa: PLC0415 - lazy: reads the files

    found, problems = read_key(repo, "environments")
    if problems:
        raise ChantierError("; ".join(problems))
    return list(found.get("environments", []))


def advised(repo: Repo) -> list[Described]:
    """`described`, for the reads that only advise: none when the configuration cannot be read
    (`take` and `order qa` name the problem)."""
    try:
        return described(repo)
    except ChantierError:
        return []


def where(repo: Repo) -> str:
    """The file that holds the key, as the user types it."""
    from chantier.playbook import config, layers  # noqa: PLC0415

    root = repo.surface_root if repo.external else repo.root
    return layers.display(repo, root / config.FILE)


def _index(found: list[Described], name: str | None) -> int | None:
    """The entry of a machine by its name, whatever its case; None: the main machine."""
    for i, e in enumerate(found):
        if e.main if name is None else e.name.casefold() == name.casefold():
            return i
    return None


def entry_of(found: list[Described], name: str | None) -> Described | None:
    i = _index(found, name)
    return None if i is None else found[i]


def undescribed(repo: Repo, name: str) -> ChantierError:
    return ChantierError(
        f"{name} is not described: add it under environments in {where(repo)} (name, slots)"
    )


def _records(repo: Repo, d: BatchRecord | None) -> list[tuple[str, BatchRecord]]:
    """Every open batch of the surface by project, this project's from `d` when given (the record
    the caller holds)."""
    own = environments.project_id(repo)
    if not repo.external:
        return [(own, d)] if d is not None else []
    out = []
    for name in surface_projects(repo.surface_root):
        record = d if name == own and d is not None else open_record(name, repo)[0]
        if record is not None:
            out.append((name, record))
    return out


def rows(repo: Repo, d: BatchRecord | None, found: list[Described]) -> list[Row]:
    """The described environments with their workers, in the file's order."""
    from chantier import rails  # noqa: PLC0415 - lazy pydantic

    held: list[dict[str, int]] = [{} for _ in found]
    for project, record in _records(repo, d):
        units = [c.environment for c in record.crs if c.status == "working"]
        for name in [*units, *(None for _ in rails.qa_open(record))]:
            if (i := _index(found, name)) is not None:
                held[i][project] = held[i].get(project, 0) + 1
    return [Row(e, h) for e, h in zip(found, held, strict=True)]


def _tags(e: Described) -> str:
    return f" [{', '.join(e.tags)}]" if e.tags else ""


def check(
    repo: Repo,
    d: BatchRecord,
    found: list[Described],
    name: str | None,
    what: str,
) -> None:
    """Refuse (exit 2) a worker on a machine with no free slot, naming the others and choosing
    none. A machine with no entry (the main one, none marked) has no limit."""
    entry = entry_of(found, name)
    if entry is None:
        return
    all_rows = rows(repo, d, found)
    mine = next(r for r in all_rows if r.entry == entry)
    if mine.free:
        return
    by = ", ".join(f"{p} {n}" for p, n in mine.by_project.items())
    others = ", ".join(
        f"{r.entry.name} {r.free} of {r.entry.slots} free{_tags(r.entry)}"
        for r in all_rows
        if r is not mine
    )
    raise ChantierError(
        f"no slot on {entry.name} for {what}: {mine.held} of {entry.slots}"
        + (f" ({by})" if by else "")
        + (f"; other environments: {others}" if others else "")
    )


def all_full(repo: Repo, d: BatchRecord | None) -> str | None:
    """The environments with their free slots when none has one, so that no `take` can pass; None
    when one has, when nothing is described, or when the main machine is not (it has no limit)."""
    found = advised(repo)
    if not any(e.main for e in found):
        return None
    all_rows = rows(repo, d, found)
    if any(r.free for r in all_rows):
        return None
    return ", ".join(f"{r.entry.name} 0 of {r.entry.slots} free" for r in all_rows)


def flag(name: str) -> str:
    """`--environment <name>` as a command line takes it."""
    return f'--environment "{name}"' if " " in name else f"--environment {name}"


def _kept_back(d: BatchRecord, c: CrEntry, met: frozenset[str]) -> bool:
    """Something else than its wait for an environment keeps the CR back: a hold, a handover, an
    unmet `after`, a park or block with a wait still open."""
    from chantier import rails  # noqa: PLC0415 - lazy pydantic

    if rails.is_held(c) or c.handover is not None:
        return True
    if c.status == "queued":
        return bool(rails.waits_all(d.crs, c, d.mode, met))
    return bool(open_counted(c))


def waiting(d: BatchRecord, met: frozenset[str]) -> list[CrEntry]:
    """The CRs that wait for an environment and nothing else holds, in batch order."""
    open_ = {"queued", "blocked"}
    return [
        c
        for c in sorted(d.crs, key=lambda x: x.order)
        if c.environment_wait and c.status in open_ and not _kept_back(d, c, met)
    ]


def environment_waits(repo: Repo, d: BatchRecord) -> list[Wait]:
    """Each waiting CR, with whether a slot freed for it or its machine is to be checked."""
    from chantier.rails_proven import proven_now  # noqa: PLC0415 - lazy pydantic

    asked = waiting(d, proven_now(repo, d))
    if not asked:
        return []
    found = advised(repo)
    all_rows = rows(repo, d, found)
    out = []
    for c in asked:
        rec = c.environment_wait or {}
        name = str(rec.get("environment", ""))
        entry = entry_of(found, name)
        row = next((r for r in all_rows if r.entry == entry), None)
        full = bool(rec.get("full"))
        freed = full and row is not None and row.free > 0
        why, gone = str(rec.get("why", "")), bool(found) and entry is None
        out.append(Wait(c.id, name, why, freed, not full or row is None, gone))
    return out


def freed(repo: Repo, d: BatchRecord) -> set[str]:
    """The waiting CRs that can be named again: a slot freed on their environment."""
    return {w.cr for w in environment_waits(repo, d) if w.freed}


def lines(repo: Repo, d: BatchRecord | None, found: list[Described]) -> list[str]:
    """One line per environment: its name, tags, slots held and free, whether it logged in for
    this project, and the user's sentence. It recommends none."""
    logged = {e.name.casefold() for e in environments.logged_in(repo)}
    out = []
    for r in rows(repo, d, found):
        e = r.entry
        if e.main:
            login = "the main machine"
        else:
            login = "logged in" if e.name.casefold() in logged else "not logged in"
        about = f"; {e.about}" if e.about else ""
        out.append(f"{e.name}{_tags(e)}: {r.held} of {e.slots} held, {r.free} free; {login}{about}")
    return out
