"""The parts of a role's start brief beside its facts: its card and the floor, its host rows, the
refusal `brief` and its helpers share, and the checks of a Driver's unit."""

from __future__ import annotations

from pathlib import Path

from chantier.core import leases
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, read_events
from chantier.core.repo import Repo
from chantier.host_rows import HostRow, load_rows, row_lines
from chantier.plugin_files import skill_dir
from chantier.roles_data import Role


def refuse(text: str) -> ChantierError:
    return ChantierError(f"brief: {text}", EXIT_PRECONDITION)


def read_text(path: Path) -> str:
    """A file's text, its line ends LF (the working tree may hold CRLF)."""
    try:
        return path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except OSError as e:
        raise refuse(f"cannot read {path.as_posix()}: {e.strerror or e}") from e


def card_files(role: Role, cards: str | None) -> tuple[Path, Path]:
    """The card and the floor: the plugin's, or `--cards <folder>`'s."""
    if cards is None:
        refs = skill_dir() / "references"
        return (refs / role.card).resolve(), refs / "floor.md"
    folder = Path(cards).resolve()
    return folder / Path(role.card).name, folder / "floor.md"


def host_rows(role: Role, host: str) -> list[str]:
    """The role's host rows: a worker's whole, a steering role's and a Driver's by name."""
    rows = load_rows(host)
    if role.rows is None:
        chosen = rows
    else:
        known = {r.capability for r in rows}
        for cap in role.rows:
            if cap not in known:
                raise refuse(f"{role.name}'s row `{cap}` is not on the {host} host")
        chosen = [r for r in rows if r.capability in role.rows]
    if not chosen:
        return ["none"]
    if role.kind in ("steering", "driver"):
        caps = ", ".join(r.capability for r in chosen)
        return [f"`$CHANTIER host <capability>` prints one: {caps}"]
    return _row_text(chosen)


def _row_text(rows: list[HostRow]) -> list[str]:
    out: list[str] = []
    for i, r in enumerate(rows):
        if i:
            out.append("")
        out += row_lines(r)
    return out


def check_lease(d: BatchRecord, unit: str, lease: int) -> None:
    held = leases.lease_of(d, unit)
    if held is None or held.n != lease or held.ended:
        raise refuse(f"lease {lease} is not {unit}'s live lease")


def take_note(repo: Repo, batch: str, cr: str | None, lease: int) -> str:
    """The note of the `take` that started the unit's lease (`cr` None: the stack's)."""
    for e in reversed(read_events(repo.store, repo.batch_dir(batch))):
        if e.kind == "take" and e.cr == cr and e.lease == lease:
            return str(e.note or "")
    return ""
