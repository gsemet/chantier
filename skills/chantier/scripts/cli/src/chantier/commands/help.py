"""`help`: the plugin's help topics, read-only. A topic names the readings of `references/` a
rare case needs; the command prints one whole, or lists them. It reads the plugin's own cards,
and the roles `--for` takes from `roles.yaml`, with each role's commands, printed before its
topics. A dev-only reading (`{"dev": ...}`) is printed in chantier's own dev mode only, one line
in its place otherwise. It reads no batch and no network, and needs no project: only for a topic
with a dev-only reading does it find the session's project, read-only (git reads included), to
know the mode."""

from __future__ import annotations

import argparse
import difflib
import json
import re
from pathlib import Path
from typing import Any, NamedTuple

from chantier import plugin_files, roles_data
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo

HOSTS = ("claude", "copilot", "t3code")


class Topic(NamedTuple):
    name: str
    readings: list[Any]  # a str, a map of one str per host of HOSTS, or {"dev": str}
    roles: list[str]
    trigger: str


def _bad(name: str, problem: str) -> ChantierError:
    return ChantierError(f"topics.json: topic {name}: {problem}", EXIT_PRECONDITION)


def _lf(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def section(path: Path, heading: str) -> str:
    """The LF text from the line `## <heading>` to the next heading of level 1 or 2."""
    lines = _lf(path).splitlines(keepends=True)
    title = f"## {heading}"
    start = next((i for i, line in enumerate(lines) if line.rstrip("\n") == title), None)
    if start is None:
        raise ChantierError(f"{path.name}: no level-2 heading `{title}`", EXIT_PRECONDITION)
    end = next(
        (i for i in range(start + 1, len(lines)) if re.match(r"#{1,2} ", lines[i])), len(lines)
    )
    return "".join(lines[start:end])


def _forms(name: str, reading: Any) -> list[str]:
    if isinstance(reading, dict):
        if set(reading) not in (set(HOSTS), {"dev"}) or not all(
            isinstance(v, str) and v for v in reading.values()
        ):
            raise _bad(
                name,
                f"a map reading is a host map with exactly {HOSTS}, or a dev-only reading "
                f"with exactly 'dev', not {reading!r}",
            )
        return list(reading.values())
    if not isinstance(reading, str) or not reading:
        raise _bad(name, f"a reading is a file, file#heading or a map, not {reading!r}")
    return [reading]


def _check_reading(base: Path, name: str, form: str) -> None:
    if form.startswith("@"):
        raise _bad(name, f"reading {form}: the @action form is not allowed")
    file, _, heading = form.partition("#")
    path = base / file
    if not path.is_file():
        raise _bad(name, f"reading {form}: no file {file}")
    if heading:
        try:
            body = section(path, heading)
        except ChantierError as e:
            raise _bad(name, f"reading {form}: {e}") from None
        if not body.partition("\n")[2].strip():
            raise _bad(name, f"reading {form}: an empty section")


def load_topics(path: Path | None = None) -> dict[str, Topic]:
    """The topics of `references/topics.json` (or of `path`), checked; a problem raises
    `ChantierError` naming the topic."""
    path = path or plugin_files.skill_dir() / "references" / "topics.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ChantierError(f"topics.json: not readable: {e}", EXIT_PRECONDITION) from None
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ChantierError("topics.json: version 1 expected", EXIT_PRECONDITION)
    raw = data.get("topics")
    if not isinstance(raw, dict) or not raw:
        raise ChantierError("topics.json: no topics", EXIT_PRECONDITION)
    return {name: _topic(path.parent, name, t) for name, t in raw.items()}


def _topic(base: Path, name: str, t: Any) -> Topic:
    if not isinstance(t, dict):
        raise _bad(name, "not an object")
    readings, roles, trigger = t.get("readings"), t.get("roles"), t.get("trigger")
    if not isinstance(readings, list) or not readings:
        raise _bad(name, "readings: a non-empty list expected")
    if not isinstance(roles, list) or not roles or not all(isinstance(r, str) for r in roles):
        raise _bad(name, "roles: a non-empty list of names expected")
    if not isinstance(trigger, str) or not trigger.strip():
        raise _bad(name, "trigger: a non-empty text expected")
    for reading in readings:
        for form in _forms(name, reading):
            _check_reading(base, name, form)
    return Topic(name, readings, roles, trigger)


def _dev_only(reading: Any) -> bool:
    return isinstance(reading, dict) and "dev" in reading


def _dev_mode() -> bool:
    """Whether the call is in chantier's own dev mode. The session's project is found read-only;
    none, an ambiguous choice or one that cannot be read is the plugin mode: `help` never fails
    for lack of a project."""
    try:
        repo = Repo.find(readonly=True)
    except (ChantierError, OSError, ValueError):
        return False
    return plugin_files.is_dev_mode(repo)


def _print_topic(topic: Topic, explicit: str | None, base: Path, dev: bool = False) -> list[str]:
    out = [f"topic {topic.name}: {topic.trigger} ({', '.join(topic.roles)})"]
    host: str | None = None
    for reading in topic.readings:
        if _dev_only(reading):
            form = reading["dev"]
        elif isinstance(reading, dict):
            host = host or plugin_files.detect_host(explicit)  # only a host map needs the host
            form = reading[host]
        else:
            form = reading
        file, _, heading = form.partition("#")
        if _dev_only(reading) and not dev:
            out.append(f"--- references/{file}: only for chantier's own dev mode, not printed ---")
            continue
        out.append(f"--- references/{form} ---")
        text = section(base / file, heading) if heading else _lf(base / file)
        out += text.rstrip("\n").split("\n")
    return out


def _unknown(names: list[str], topics: dict[str, Topic]) -> ChantierError:
    """The refusal of a call that names a topic that does not exist: every unknown name, each
    with its near match."""
    parts = []
    for name in names:
        close = difflib.get_close_matches(name, list(topics))
        guess = " (did you mean " + " or ".join(close) + "?)" if close else ""
        parts.append(f"{name}{guess}")
    word = "topic" if len(names) == 1 else "topics"
    return ChantierError(
        f"no {word} {', '.join(parts)}; nothing printed; help lists them all", EXIT_PRECONDITION
    )


def show(args: argparse.Namespace) -> list[str]:
    names, role = list(dict.fromkeys(args.topic or [])), args.role
    if names == ["topics"]:
        names = []  # help topics lists them, as help does
    if names and role:
        raise ChantierError("help takes topics or --for, not both", EXIT_USAGE)
    topics = load_topics()
    if names:
        unknown = [n for n in names if n not in topics]
        if unknown:
            raise _unknown(unknown, topics)
        base = plugin_files.skill_dir() / "references"
        chosen = [topics[n] for n in names]
        # the project is looked for only when a requested topic has a dev-only reading
        dev = any(_dev_only(r) for t in chosen for r in t.readings) and _dev_mode()
        return [line for t in chosen for line in _print_topic(t, args.host, base, dev)]
    if role:
        known = roles_data.names()
        if role not in known:
            raise ChantierError(f"no role {role}; roles: {', '.join(known)}", EXIT_USAGE)
        found = roles_data.role(role)
        commands = [f"commands: {', '.join(found.commands)}"] if found else []
        mine = [t for t in topics.values() if role in t.roles]
        if not mine:
            return [*commands, f"no topic for {role}; help lists them all"]
        return [*commands, *(f"{t.name}: {t.trigger}" for t in mine)]
    return [
        f"topics: {len(topics)}; help <topic> [<topic>...] prints them, help --for <role> lists "
        "a role's",
        *(f"{t.name}: {t.trigger} ({', '.join(t.roles)})" for t in topics.values()),
    ]
