"""`chantier login` and `chantier logout`: the profiles file's only writers. A login probes the
server's `board.get` with the link's key, then stores the address, the key and the projects. With
`--environment` it first tells the server this machine's clone, so a CR's Driver can work here."""

from __future__ import annotations

import argparse
import platform
from dataclasses import replace
from pathlib import Path
from typing import Any, NamedTuple

from chantier import __version__
from chantier.clients import profiles as store
from chantier.clients import remote
from chantier.clients.profiles import Profile, Profiles
from chantier.commands.live import from_link
from chantier.core import clock, environments
from chantier.core.errors import EXIT_EXTERNAL, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.plugin_files import cli_command

PROBE_S = 10.0
DEFAULT_NAME = "default"
KINDS = {"write": "private", "read": "read-only"}
REGISTER = "environments.register"


class Reached(NamedTuple):
    """The server a login reached: its address, the link's key, what the key may do and the
    server's version."""

    base: str
    key: str
    access: str
    version: str


def _kind(profile: Profile) -> str:
    return KINDS[profile.access]


def _listing(profiles: Profiles) -> list[str]:
    if not profiles.items:
        return ["no profile: commands run here"]
    return [
        f"{n} → {p.url} ({_kind(p)}, for {', '.join(p.projects)})"
        + (" (default)" if n == profiles.default else "")
        for n, p in sorted(profiles.items.items())
    ]


def _probe(base: str, key: str) -> tuple[dict[str, Any], str | None]:
    """The server's `board.get` and the access its answer says the key has."""
    try:
        reply = remote.post(base, key, "board.get", {}, PROBE_S)
    except remote.Unreachable as e:
        raise ChantierError(
            f"login: no Chantier Board answers at {base}: {e}", EXIT_EXTERNAL
        ) from e
    if reply.status == remote.UNAUTHORIZED:
        raise ChantierError(
            "login: the server refused the key: give the link it printed (chantier web prints it)",
            EXIT_EXTERNAL,
        )
    if reply.status != remote.OK or reply.data is None:
        raise ChantierError(
            f"login: the server at {base} answered {reply.status}: {reply.error}", EXIT_EXTERNAL
        )
    return reply.data, reply.access


def _projects(asked: list[str], data: dict[str, Any]) -> list[str]:
    served = [str(p["id"]) for p in data.get("projects") or []]
    names = [Path(a.replace("\\", "/").rstrip("/")).name for a in asked]
    for name in names:
        if name not in served:
            raise ChantierError(
                f"login: --project {name}: the server serves {', '.join(served) or 'none'}",
                EXIT_USAGE,
            )
    home = data.get("home") or (served[0] if len(served) == 1 else None)
    if not names and not home:
        raise ChantierError(
            f"login: the server serves {', '.join(served) or 'no project'}: name one with "
            "--project <id>",
            EXIT_USAGE,
        )
    return list(dict.fromkeys(names or [str(home)]))


def _clone() -> Repo:
    """This machine's clone of the project, read with no write; refused when there is none."""
    none = "login --environment: no clone of the project here: run it in this machine's clone"
    try:
        repo = Repo.find(readonly=True)
    except ChantierError as e:
        raise ChantierError(f"{none} ({e})", EXIT_USAGE) from e
    if repo.external and not repo.clone.is_dir():
        raise ChantierError(f"{none} ({repo.missing_clone()})", EXIT_USAGE)
    return repo


def _asked(args: argparse.Namespace) -> Repo | None:
    """The clone to register, None with no `--environment`; its refusals that need no server."""
    name = args.environment
    if name is None:
        return None
    if not args.link:
        raise ChantierError("login --environment <name> needs the private link", EXIT_USAGE)
    if why := environments.name_reason(name):
        raise ChantierError(f"login --environment {name!r}: {why}", EXIT_USAGE)
    if len(args.projects) > 1:
        raise ChantierError("login --environment: one --project, the clone's", EXIT_USAGE)
    return _clone()


def _root(repo: Repo) -> str:
    return (repo.clone if repo.external else repo.root).as_posix()


def _register(at: Reached, project: str, repo: Repo, name: str) -> None:
    """Tell the server this machine's clone; nothing is stored here when it does not take it."""
    body = {
        "project": project,
        "name": name,
        "clone": _root(repo),
        "worktrees": repo.worktrees.as_posix(),
        "launch": cli_command(None if repo.external else repo),
        "system": platform.system(),
        "version": __version__,
    }
    try:
        reply = remote.post(at.base, at.key, REGISTER, body, PROBE_S)
    except remote.Unreachable as e:
        raise ChantierError(
            f"login: no Chantier Board answers at {at.base}: {e}", EXIT_EXTERNAL
        ) from e
    if reply.status == remote.NOT_FOUND:
        raise ChantierError(
            f"login: the server at {at.base} runs an older chantier ({at.version}) that takes no "
            "--environment: update it, then log in again",
            EXIT_EXTERNAL,
        )
    if reply.status != remote.OK:
        raise ChantierError(f"login: the server refused: {reply.error}", EXIT_EXTERNAL)


def _registered(at: Reached, project: str, repo: Repo, name: str) -> list[str]:
    """Register this machine, and the lines that say so."""
    if at.access != "write":
        raise ChantierError(
            "login --environment: the read-only link: a machine a Driver works on needs the "
            "private link",
            EXIT_USAGE,
        )
    _register(at, project, repo, name)
    told = f"registered as {name}: take <cr> --environment {name}"
    warning = environments.version_warning(__version__, at.version)
    return [told, *([warning] if warning else [])]


def login(args: argparse.Namespace) -> list[str]:
    clone = _asked(args)
    profiles = store.load()
    if not args.link:
        return _listing(profiles)
    name = args.profile or DEFAULT_NAME
    if name == store.LOCAL:
        raise ChantierError("login: `local` is not a profile name: it means no profile", EXIT_USAGE)
    base, key = from_link(args.link)
    data, access = _probe(base, key)
    version = str(data.get("version") or "unknown")
    if access not in KINDS:
        raise ChantierError(
            f"login: the server at {base} runs an older chantier ({version}): stop it and "
            "start it again (chantier board) from this version",
            EXIT_EXTERNAL,
        )
    ids = _projects(list(args.projects), data)
    registered: list[str] = []
    if clone is not None:
        registered = _registered(
            Reached(base, key, access, version), ids[0], clone, args.environment
        )
        ids = ids[:1]
    new = Profile(
        url=base,
        key=key,
        access=access,
        projects=ids,
        origin=data.get("origin") or None,
        served=str(data.get("served") or ""),
        version=version,
        saved=clock.now(),
        environment=args.environment or "",
        clone=_root(clone) if clone else "",
        worktrees=clone.worktrees.as_posix() if clone else "",
    )
    dropped = _replaced(profiles, name, new)
    profiles.items[name] = new
    if not args.no_default:
        profiles.default = name
    store.save(profiles)
    return [*_logged_in(profiles, name, registered), *dropped]


def _logged_in(profiles: Profiles, name: str, registered: list[str]) -> list[str]:
    """What the stored profile does from now on."""
    p = profiles.items[name]
    base, version, ids, access = p.url, p.version, p.projects, p.access
    default = profiles.default == name
    head = (
        f"logged in: profile {name} → {base} (chantier {version} over "
        f"{p.served}) for {', '.join(ids)}, {KINDS[access]}, "
        f"{'the default' if default else 'not the default'}"
    )
    if access == "read":
        return [
            head,
            "read-only: live and web use it; every other command needs the private link",
        ]
    if not default:
        return [head, *registered, f"--profile {name} runs a command there"]
    return [
        head,
        *registered,
        f"every chantier command for {', '.join(ids)} now runs on that server; other projects "
        "run here; --profile local runs one here, chantier logout ends it",
    ]


def _unregister(profile: Profile) -> list[str]:
    """Ask the server to drop this machine's entry; a server that does not answer holds no one."""
    if not profile.environment:
        return []
    for project in profile.projects:
        body = {"project": project, "name": profile.environment, "remove": True}
        try:
            reply = remote.post(profile.url, profile.key, REGISTER, body, PROBE_S)
        except remote.Unreachable:
            reply = None
        if reply is None or reply.status != remote.OK:
            return [f"the server did not take it: it still lists {profile.environment}"]
    return []


def _replaced(profiles: Profiles, name: str, new: Profile) -> list[str]:
    """Drop from its server what the profile being replaced had registered and `new` does not:
    the entry of another name, of no name, or of a project it no longer serves. An entry another
    profile holds too stays."""
    old = profiles.items.get(name)
    if old is None or not old.environment:
        return []
    mine = (old.url, old.environment.casefold())
    kept = {
        project
        for p in [new, *(p for n, p in profiles.items.items() if n != name)]
        if (p.url, p.environment.casefold()) == mine
        for project in p.projects
    }
    gone = [x for x in old.projects if x not in kept]
    if not gone:
        return []
    said = _unregister(replace(old, projects=gone))
    return said or [f"no longer registered as {old.environment} for {', '.join(gone)}"]


def logout(args: argparse.Namespace) -> list[str]:
    profiles = store.load()
    name = args.profile or profiles.default
    if name is None or name not in profiles.items:
        return [f"logout: no profile {name}" if name else "logout: no profile"]
    kept = _unregister(profiles.items[name])
    del profiles.items[name]
    if profiles.default == name:
        profiles.default = None
    store.save(profiles)
    stays = (
        f"the default stays {profiles.default}" if profiles.default else "commands run here again"
    )
    return [f"logged out: profile {name}; {stays}", *kept]
