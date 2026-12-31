"""`brief` for a role that `roles.yaml` marks `surface: true`: it follows a whole planning
surface, not a project. It ignores `--project`, reads no batch and no record, and writes only the
brief file, in the surface's git folder."""

from __future__ import annotations

import argparse

from chantier.board.projects import project_name
from chantier.commands.brief_closing import closing
from chantier.commands.brief_parts import card_files, host_rows, read_text
from chantier.commands.brief_parts import refuse as _refuse
from chantier.commands.declared_surface import surface_folder_line
from chantier.commands.holder import put_brief
from chantier.commands.session_title import surface_title
from chantier.core import surface as surfaces
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.core.seat import read_seat
from chantier.forge.autostart import holds_seat
from chantier.plugin_files import cli_command, detect_host
from chantier.roles_data import Role


def _stop_elsewhere(role: Role) -> ChantierError:
    """Why no surface is here: a checkout that declares one, else a project with none."""
    try:
        repo = Repo.find(readonly=True)
    except ChantierError:
        return _refuse(surfaces.NO_SURFACE)
    said = surface_folder_line(repo, role.name)
    return _refuse(said or surfaces.NO_SURFACE)


def _refuse_seat_holder(role: Role, projects: dict[str, Repo]) -> None:
    """A session that holds a project's seat stays that project's Site Manager."""
    for name, repo in projects.items():
        try:
            seat = read_seat(repo)
        except (ChantierError, OSError, ValueError):
            continue
        if seat and holds_seat(seat.transcript or seat.session):
            raise _refuse(
                f"this session holds {name}'s seat, so it stays its Site Manager; start "
                f"/chantier:{role.name} in a session of its own at the surface's root "
                f"({repo.surface_root.as_posix()})"
            )


def surface_brief(role: Role, args: argparse.Namespace) -> list[str]:
    if (root := surfaces.found_root()) is None:
        raise _stop_elsewhere(role)
    projects = surfaces.projects(root)
    _refuse_seat_holder(role, projects)
    repo = surfaces.as_a_whole(surfaces.home(root))
    host = detect_host()
    card, floor = card_files(role, args.cards)
    facts = [
        f"CLI ($CHANTIER): {cli_command(repo, surface=True)} <command>",
        f"planning surface: {root.as_posix()}",
        "projects: " + ", ".join(f"{n} ({(root / 'projects' / n).as_posix()})" for n in projects),
        f"host: {host}",
    ]
    parts = [
        read_text(card).rstrip("\n"),
        "=== floor\n" + read_text(floor).rstrip("\n"),
        "=== facts\n" + "\n".join(facts),
        f"=== host rows: {host}\n" + "\n".join(host_rows(role, host)),
        closing(role.name),
    ]
    briefs = repo.git_dir / "chantier" / "briefs" / project_name(repo) / "none"
    path = briefs / f"none-{role.name}.md"
    shown = put_brief(path, "\n\n".join(parts) + "\n", False)
    return [f"session title: {surface_title()}", f"Read {shown} whole, first."]
