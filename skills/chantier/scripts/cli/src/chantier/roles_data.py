"""The plugin's roles as data, read from `skills/chantier/roles.yaml`: the CLI knows roles only as
data, and this module names none of them. `brief` and `help --for` read it, and
`scripts/roles_check.py` (`just roles`) holds the hand-written agent files of both hosts to it."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from chantier import plugin_files
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.playbook.models import WORKER_EFFORT

KINDS = ("steering", "driver", "worker", "review-step", "critic")
WRITES = ("none", "worktree", "cr-folder")
UNITS = ("cr", "order", "stack", "folder", "none")
HOSTS = ("claude", "copilot")
STARTERS = ("user", "board")
FIELDS = (
    "name",
    "kind",
    "started_by",
    "writes",
    "reply",
    "card",
    "first",
    "description",
    "unit",
    "rows",
    "commands",
    "hosts",
)
OPTIONAL = (
    "session_model",
    "models_of",
    "orchestration",
    "brief_options",
    "session_first",
    "surface",
)
BRIEF_OPTIONS = ("kind", "crs", "commit", "record-cr")  # the facts `brief` may take for a role
OUT_OF_STEP = "the plugin files are out of step"


@dataclass(frozen=True)
class HostSpec:
    """A role's agent file on one host (its repository path, `None` without one) and the tools
    its frontmatter lists, in the file's order."""

    wrapper: str | None
    tools: tuple[str, ...]


@dataclass(frozen=True)
class Role:
    """One role of `roles.yaml`. `first` is the wrapper's first-line template (`None` without a
    wrapper); `rows` the capability ids of the host rows `brief` prints whole for a worker and
    names for the other roles (`None`: every row); `commands` the chantier commands the role
    runs, spelled as `chantier --help` prints them, which `help --for` lists; `session_model` a
    session, not an agent, whose model and effort a `chantier.yaml` sets; `models_of` the role
    whose model and escalation lists (and effort) this one reads, having none of its own;
    `orchestration` a Driver whose
    own spend counts in the batch's orchestration share; `brief_options` the facts `brief` takes
    for this role alone (each one of `BRIEF_OPTIONS`), all of them required; `session_first` the
    first line of a session's prompt, which `brief` fills with a batch (a role with a
    `session_model` and no `first`); `surface` a session that follows a whole planning surface,
    not a project, which `brief` briefs from its root."""

    name: str
    kind: str
    started_by: tuple[str, ...]
    writes: str
    reply: str
    card: str
    first: str | None
    description: str
    unit: str
    rows: tuple[str, ...] | None
    commands: tuple[str, ...]
    hosts: dict[str, HostSpec]
    session_model: bool = False
    models_of: str | None = None
    orchestration: bool = False
    brief_options: tuple[str, ...] = ()
    session_first: str | None = None
    surface: bool = False


def roles_file() -> Path:
    return plugin_files.skill_dir() / "roles.yaml"


def _bad(where: str, problem: str) -> ChantierError:
    return ChantierError(f"roles.yaml: {where}: {problem}; {OUT_OF_STEP}", EXIT_PRECONDITION)


def _strings(where: str, field: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
        raise _bad(where, f"{field}: a list of names expected")
    return tuple(value)


def _commands(where: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not value or not all(isinstance(v, str) and v for v in value):
        raise _bad(where, "commands: a non-empty list of commands expected")
    return tuple(value)


def _text(where: str, field: str, value: Any, allowed: tuple[str, ...] | None = None) -> str:
    if not isinstance(value, str) or not value:
        raise _bad(where, f"{field}: a text expected")
    if allowed is not None and value not in allowed:
        raise _bad(where, f"{field}: {value!r} is not one of {', '.join(allowed)}")
    return value


def _host(where: str, name: str, value: Any) -> HostSpec:
    if not isinstance(value, dict) or set(value) != {"wrapper", "tools"}:
        raise _bad(where, f"hosts.{name}: wrapper and tools expected")
    wrapper = value["wrapper"]
    if wrapper is not None:
        wrapper = _text(where, f"hosts.{name}.wrapper", wrapper)
    return HostSpec(wrapper, _strings(where, f"hosts.{name}.tools", value["tools"]))


def _flag(where: str, raw: dict[str, Any], field: str) -> bool:
    """An optional field that is true or false; false when absent."""
    value = raw.get(field, False)
    if not isinstance(value, bool):
        raise _bad(where, f"{field}: true or false expected")
    return value


def _orchestration(where: str, raw: dict[str, Any]) -> bool:
    flag = _flag(where, raw, "orchestration")
    if flag and raw.get("kind") != "driver":
        raise _bad(where, "orchestration: only a role of kind driver")
    return flag


def _brief_options(where: str, raw: dict[str, Any]) -> tuple[str, ...]:
    """The optional `brief_options`: names among `BRIEF_OPTIONS`, none twice; empty when absent."""
    if "brief_options" not in raw:
        return ()
    found = _strings(where, "brief_options", raw["brief_options"])
    for name in found:
        if name not in BRIEF_OPTIONS or found.count(name) > 1:
            raise _bad(where, f"brief_options: {name!r} is not one of {', '.join(BRIEF_OPTIONS)}")
    return found


def _session_first(where: str, raw: dict[str, Any]) -> str | None:
    """The optional `session_first`: a text, only for a session with no wrapper's `first`."""
    if "session_first" not in raw:
        return None
    if raw.get("session_model") is not True or raw["first"] is not None:
        raise _bad(where, "session_first: only with session_model and a null first")
    return _text(where, "session_first", raw["session_first"])


def _surface(where: str, raw: dict[str, Any]) -> bool:
    flag = _flag(where, raw, "surface")
    if flag and (raw.get("kind") != "steering" or raw["first"] is not None):
        raise _bad(where, "surface: only a steering role with a null first")
    return flag


def _role(index: int, raw: Any) -> Role:
    where = f"role {index + 1}"
    if not isinstance(raw, dict):
        raise _bad(where, "a mapping expected")
    if isinstance(raw.get("name"), str):
        where = f"role {raw['name']}"
    for field in FIELDS:
        if field not in raw:
            raise _bad(where, f"no field {field}")
    extra = sorted(set(raw) - set(FIELDS) - set(OPTIONAL))
    if extra:
        raise _bad(where, f"unknown field {extra[0]}")
    hosts = raw["hosts"]
    if not isinstance(hosts, dict) or set(hosts) != set(HOSTS):
        raise _bad(where, f"hosts: exactly {', '.join(HOSTS)} expected")
    first = raw["first"]
    rows = raw["rows"]
    session = _flag(where, raw, "session_model")
    models_of = raw.get("models_of")
    if models_of is not None:
        models_of = _text(where, "models_of", models_of)
        if session:
            raise _bad(where, "models_of and session_model do not go together")
    return Role(
        name=_text(where, "name", raw["name"]),
        kind=_text(where, "kind", raw["kind"], KINDS),
        started_by=_strings(where, "started_by", raw["started_by"]),
        writes=_text(where, "writes", raw["writes"], WRITES),
        reply=_text(where, "reply", raw["reply"]),
        card=_text(where, "card", raw["card"]),
        first=None if first is None else _text(where, "first", first),
        description=_text(where, "description", raw["description"]),
        unit=_text(where, "unit", raw["unit"], UNITS),
        rows=None if rows is None else _strings(where, "rows", rows),
        commands=_commands(where, raw["commands"]),
        hosts={h: _host(where, h, hosts[h]) for h in HOSTS},
        session_model=session,
        models_of=models_of,
        orchestration=_orchestration(where, raw),
        brief_options=_brief_options(where, raw),
        session_first=_session_first(where, raw),
        surface=_surface(where, raw),
    )


def _check(found: tuple[Role, ...]) -> None:
    names = [r.name for r in found]
    for r in found:
        if names.count(r.name) > 1:
            raise _bad(f"role {r.name}", "name: given more than once")
        for token in r.started_by:
            if token not in (*names, *KINDS, *STARTERS):
                raise _bad(
                    f"role {r.name}",
                    f"started_by: {token!r} is not a role, a kind, user or board",
                )
        given = [r.first is not None, *(h.wrapper is not None for h in r.hosts.values())]
        if any(given) and not all(given):
            raise _bad(f"role {r.name}", "first and both wrappers: all set or all null")
        if r.models_of is not None:
            _check_models_of(r, found)


def _check_models_of(role: Role, found: tuple[Role, ...]) -> None:
    source = next((r for r in found if r.name == role.models_of), None)
    if source is None or source.models_of is not None:
        raise _bad(
            f"role {role.name}",
            f"models_of: {role.models_of!r} is not a role with lists of its own",
        )


def _gone(data: dict[str, Any], names: list[str]) -> dict[str, str]:
    """The roles the plugin no longer has, each with the role that replaces it: `gone` of the
    file (a mapping of names), the old name never one of the current roles."""
    raw = data.get("gone", {})
    if not isinstance(raw, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and k and v for k, v in raw.items()
    ):
        raise _bad("gone", "a mapping from a role's old name to its new one expected")
    for old, new in raw.items():
        if old in names:
            raise _bad("gone", f"{old!r} is a current role")
        if new not in names:
            raise _bad("gone", f"{old!r}: {new!r} is not a role")
    return dict(raw)


@cache
def _load_file(path: Path) -> tuple[tuple[Role, ...], dict[str, str]]:
    from ruamel.yaml import YAML
    from ruamel.yaml.error import YAMLError

    try:
        data = YAML(typ="safe", pure=True).load(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, YAMLError) as e:
        raise ChantierError(
            f"roles.yaml: cannot read {path.as_posix()}: {e}; {OUT_OF_STEP}", EXIT_PRECONDITION
        ) from None
    if not isinstance(data, dict) or data.get("version") != 1:
        raise _bad("version", "1 expected")
    raw = data.get("roles")
    if not isinstance(raw, list) or not raw:
        raise _bad("roles", "a non-empty list expected")
    found = tuple(_role(i, r) for i, r in enumerate(raw))
    _check(found)
    return found, _gone(data, [r.name for r in found])


def _load(path: Path) -> tuple[Role, ...]:
    return _load_file(path)[0]


def load_roles(path: Path | None = None) -> tuple[Role, ...]:
    """The roles of `roles.yaml` (the plugin's, or `path`'s), in the file's order, checked; a
    problem raises `ChantierError` naming the role and the field. Cached per path."""
    return _load((path or roles_file()).resolve())


def gone_roles(path: Path | None = None) -> dict[str, str]:
    """Each role the plugin no longer has, with the role that replaces it (`gone` of the file)."""
    return _load_file((path or roles_file()).resolve())[1]


def models_of(name: str) -> str | None:
    """The role whose model lists `name` reads, when it has none of its own."""
    found = role(name)
    return found.models_of if found else None


def borrowers() -> dict[str, str]:
    """Each role that reads another's model lists, with that role."""
    return {r.name: r.models_of for r in load_roles() if r.models_of}


def role(name: str) -> Role | None:
    return next((r for r in load_roles() if r.name == name), None)


def names() -> tuple[str, ...]:
    return tuple(r.name for r in load_roles())


def default_effort(role: str, host: str) -> str | None:
    """The effort a role with none set starts with: the host's default for a role a Driver starts
    (without one it would take the Driver's), else None, the host's own."""
    started = next((r.started_by for r in load_roles() if r.name == role), ())
    return WORKER_EFFORT.get(host) if "driver" in started else None
