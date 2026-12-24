"""`chantier models`: each role's model lists as configured now, with the layer that set them, and
`models set`, which writes one role's whole list on one host in the user's configuration: the
surface's project file (the board's), or with `--surface` the surface root's file, for all its
projects, or with no surface the code repository's root file, which the user commits. The checks
and the write are the board's (`playbook/edit_write.py`); the command appends no journal line and
records nothing in a batch. Roles are read as data."""

from __future__ import annotations

import argparse
import os
from typing import Any

from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.playbook import edit, edit_write
from chantier.plugin_files import HOSTS, detect_host, user_files
from chantier.roles_data import borrowers, models_of

STARTS_APPLIES = "applies at the next start"
TO_COMMIT = (
    "{file} is in the code repository: it is yours to commit; until it is committed, the main "
    "checkout may not be fast-forwarded after a merge"
)
SET_FORMS = (
    "`models set <role> <model> [<model> ...] --host <host> [--surface]`, "
    "or `models set <role> --reset --host <host> [--surface]`"
)
NO_SURFACE = (
    "models set --surface: this project plans in its own repository; it has no planning surface"
)


def models(args: argparse.Namespace) -> tuple[list[str], int]:
    """Read (`models [<role>]`) or set (`models set <role> ...`)."""
    words = list(args.words)
    if words[:1] == ["set"]:
        return _set(args, words[1:])
    if len(words) > 1:
        raise ChantierError(f"models reads one role; to set a list: {SET_FORMS}", EXIT_USAGE)
    if args.reset or args.escalation or args.surface:
        raise ChantierError(
            f"--reset, --escalation and --surface go with set: {SET_FORMS}", EXIT_USAGE
        )
    return _read(args.host, words[0] if words else None)


def _hosts(explicit: str | None) -> list[str]:
    """`--host`, else the detected host; with none detected, every host."""
    if explicit or os.environ.get("CHANTIER_HOST"):
        return [detect_host(explicit)]
    try:
        return [detect_host()]
    except ChantierError:
        return list(HOSTS)


def _listed(held: dict[str, Any]) -> str:
    ids = ", ".join(
        f"{m['alias']} = {m['id']}" if m.get("alias") else str(m["id"])
        for m in held.get("list") or []
    )
    return f"{ids} ({held['layer']})" if ids else "(its file's)"


def _role_lines(row: dict[str, Any]) -> list[str]:
    """A role's model list and, on a role that has one, its escalation list, with their layers,
    then the line of a start the configuration refuses."""
    out = [f"{row['role']}: {_listed(row['model'])}"]
    held = row["escalation"]
    if held.get("allowed") and held.get("applies") and held.get("list"):
        out.append(f"{row['role']} escalation: {_listed(held)}")
    return out + [x for x in (row.get("refusal"), held.get("refusal")) if x]


def _borrowed_lines(rows: list[dict[str, Any]], role: str | None) -> list[str]:
    """The roles with no lists of their own (`models_of`), each with the other role's."""
    held = {r["role"]: r for r in rows}
    out: list[str] = []
    for name, source in borrowers().items():
        if role not in (None, name) or source not in held:
            continue
        row = {**held[source], "role": name, "refusal": None}
        for key in ("model", "escalation"):
            row[key] = {**row[key], "layer": f"{source}'s list", "refusal": None}
        out += _role_lines(row)
    return out


def _invalid(repo: Repo, problems: list[str]) -> tuple[list[str], int]:
    return [
        f"models: the configuration ({', '.join(user_files(repo)) or 'no user file'}) "
        f"is not valid ({len(problems)} problems)",
        *problems,
    ], EXIT_PRECONDITION


def _read(host: str | None, role: str | None) -> tuple[list[str], int]:
    repo = Repo.find(readonly=True)
    view = edit.config_view(repo)
    if view["problems"]:
        return _invalid(repo, view["problems"])
    hosts = _hosts(host)
    lines: list[str] = []
    for each in hosts:
        every = view["hosts"][each]["roles"]
        rows = [r for r in every if role in (None, r["role"])]
        found = [x for r in rows for x in _role_lines(r)] + _borrowed_lines(every, role)
        if found:
            lines += [f"models ({each})", *found]
    lines += view["gone_warnings"] if lines else []
    if not lines:
        on = "any host" if len(hosts) > 1 else view["hosts"][hosts[0]]["name"]
        raise ChantierError(f"no role `{role}` on {on}", EXIT_USAGE)
    return lines, 0


def _change(args: argparse.Namespace, words: list[str]) -> dict[str, Any]:
    """The one change `set` asks for, its usage refused first."""
    if not args.host:
        raise ChantierError(
            f"models set needs --host (one of {', '.join(HOSTS)}): it writes one host's list",
            EXIT_USAGE,
        )
    if not words:
        raise ChantierError(f"models set names a role: {SET_FORMS}", EXIT_USAGE)
    role, chosen = words[0], words[1:]
    if source := models_of(role):
        raise ChantierError(
            f"models set: {role} uses {source}'s list: set that role", EXIT_PRECONDITION
        )
    if bool(chosen) == bool(args.reset):
        both = "models and --reset together" if chosen else "neither models nor --reset"
        raise ChantierError(f"models set takes {both}: {SET_FORMS}", EXIT_USAGE)
    if "default" in chosen:
        raise ChantierError(
            f'no model is named "default": to take the value back, run '
            f"`models set {role} --reset --host {args.host}`",
            EXIT_PRECONDITION,
        )
    key = "escalation" if args.escalation else "model"
    return {"host": args.host, "role": role, "key": key, "value": chosen or None}


def _over_the_root(view: dict[str, Any], held: dict[str, Any]) -> str | None:
    """With `--surface`: the file of the strongest layer above the surface root's that holds the
    key (the project's own, never another project's), from the row's `layers`."""
    files = {f["label"]: f["path"] for f in view["files"]}
    above = (edit.REPOSITORY_LABEL, edit.PROJECT_LABEL)
    return next((files[label] for label in above if held["layers"][label] is not None), None)


def _set(args: argparse.Namespace, words: list[str]) -> tuple[list[str], int]:
    change = _change(args, words)
    repo = Repo.find()
    if args.surface and not repo.external:
        raise ChantierError(NO_SURFACE, EXIT_PRECONDITION)
    target = edit.surface_target(repo) if args.surface else edit.command_target(repo)
    edited = edit_write.edit_file(repo, [change], target)
    view, key, shown = edited.view, change["key"], edited.shown
    dotted = f"hosts.{change['host']}.roles.{change['role']}.{key}"
    row = next(r for r in view["hosts"][change["host"]]["roles"] if r["role"] == change["role"])
    listed = f"{change['role']}{' escalation' if key == 'escalation' else ''}: {_listed(row[key])}"
    if not edited.written:
        held = "holds no" if edited.exists else "does not exist, so it holds no"
        said = f"nothing written: {shown} {held} {dotted}"
        return [said, listed, *view["gone_warnings"], *view["problems"]], 0
    lines = [f"wrote {shown}", listed]
    over = None
    if args.surface:
        over = _over_the_root(view, row[key])
    elif repo.external and key in row["overridden_keys"]:
        over = row["overridden_by"]
    if over:
        lines.append(f"overridden by {over}")
    if not repo.external:
        lines.append(TO_COMMIT.format(file=shown))
    refusal = row["refusal"] if key == "model" else row["escalation"].get("refusal")
    lines += [refusal] if refusal else []
    lines.append(STARTS_APPLIES)
    return [*lines, *view["gone_warnings"], *view["problems"]], 0
