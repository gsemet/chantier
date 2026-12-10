"""The parts of a role's start brief that are not its facts: its card and the floor, and its host
rows; and the refusal `brief` and its helpers share."""

from __future__ import annotations

from pathlib import Path

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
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
