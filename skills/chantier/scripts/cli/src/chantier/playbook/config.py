"""`chantier.yaml`: reading and validating one layer of the configuration, and turning the merged
layers (`layers.py`) into the values the commands use."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from chantier.playbook.board_check import board_key
from chantier.playbook.ci_check import ci_key
from chantier.playbook.effort import role_effort
from chantier.playbook.events_check import events_key
from chantier.playbook.fallback_check import check_fallback
from chantier.playbook.limits_check import batch_key, context_key, specifying_key
from chantier.playbook.models import (
    HOST_FILES,
    HOST_NAMES,
    NAMED_AGENT_MODEL_AT_START,
    resolve,
)
from chantier.playbook.timing_check import check_timing
from chantier.playbook.yaml_subset import Node, YamlError, is_reset, parse
from chantier.skill_roles import sessions_of
from chantier.store import CONFIG_FILES

FILES = CONFIG_FILES
FILE = FILES[0]
Bad = Callable[[int, str], None]


ROLE_KEYS = ("agent", "model", "effort", "escalation", "skills", "tools")
SESSION_KEYS = ("model", "effort")  # a session role is no agent


PRICE_NAMES = ("input", "cache_write_5m", "cache_write_1h", "cache_read", "output")


ROLES_MOVED = (
    '"roles" goes under a host: hosts: claude: roles:, hosts: copilot: roles: or '
    "hosts: t3code: roles: (every role setting is per host)"
)


def default_agent(host: str, role: str) -> str:
    return {"claude": f"chantier:{role}", "copilot": f"chantier-{role}"}.get(host, role)


def read_tree(path: Path, display: str) -> tuple[Node | None, list[str]]:
    """One file's tree, or the one problem that stops the reading (`<display>:<line>: ...`)."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        return None, [f"{display}:1: cannot read the file as UTF-8: {e}"]
    return parse_text(text, display)


def parse_text(text: str, display: str) -> tuple[Node | None, list[str]]:
    """A file's text as a tree, or the one problem that stops the reading."""
    try:
        tree = parse(text)
    except YamlError as e:
        return None, [f"{display}:{e.line}: {e.message}"]
    if tree.kind != "map":
        return None, [
            f"{display}:{tree.line}: the file is a mapping: `hosts:` then one entry per host"
        ]
    return tree, []


def check(
    tree: Node, roles_by_host: dict[str, list[str]], bad: Bad, only: str | None = None
) -> None:
    """One layer's keys, each checked alone: the shapes, the names, the values. A reset (a plain
    `default`, `~` or `null`) is accepted where its key is. With `only`, that key alone."""
    for key, (kline, node) in tree.value.items():
        if only and key != only:
            continue
        if key == "roles":
            bad(kline, ROLES_MOVED)
        elif key == "hosts":
            _hosts(node, kline, roles_by_host, bad)
        elif key in _KEYED:
            if not is_reset(node):
                _KEYED[key](node, kline, bad)
        else:
            bad(
                kline,
                f'unknown key "{key}": the top-level keys are "hosts", "prices", "board", "ci", '
                '"long_gate", "specifying", "batch", "context" and "events"',
            )


def typed(
    tree: Node,
    bad: Bad,
    only: str | None = None,
    host: str | None = None,
    roles: list[str] | None = None,
) -> dict[str, Any]:
    """The merged tree's keys as values: `prices`, `board`, `ci`, `long_gate`, and `roles` for
    `host` (the plugin's `roles` of that host). Every key was checked in its own layer."""
    out: dict[str, Any] = {}
    for key, (kline, node) in tree.value.items():
        if only and key != only:
            continue
        if key in _KEYED:
            out[key] = _KEYED[key](node, kline, bad)
        elif key == "hosts" and host:
            found = node.value.get(host)
            held = found[1].value.get("roles") if found else None
            if held:
                out["roles"] = _roles(held[1], held[0], host, roles or [], bad) or {}
    return out


def start_refusal(host: str, role: str, key: str = "model") -> str | None:
    """Why the user's own agent cannot start with a model (or an escalation) on this host, or
    None."""
    if NAMED_AGENT_MODEL_AT_START[host]:
        return None
    return (
        f'role "{role}": {HOST_NAMES[host]} cannot start a named agent with a model '
        f'(references/hosts/{HOST_FILES[host]}.json, row "model-at-start"): remove "{key}" for '
        f"{role} under hosts.{host}.roles, or name the model in your agent's own file"
    )


def _hosts(node: Node, kline: int, roles_by_host: dict[str, list[str]], bad: Bad) -> None:
    """The `hosts` key: `<host>:` then `roles:`. Every host's roles are checked in every view."""
    if is_reset(node):
        return
    if node.kind != "map" or not node.value:
        bad(kline, '"hosts" holds one entry per host: `<host>:` then `roles:`')
        return
    for host, (hline, hnode) in node.value.items():
        if host not in HOST_NAMES:
            bad(hline, f'unknown host "{host}": one of {", ".join(HOST_NAMES)}')
        elif is_reset(hnode):
            continue
        elif hnode.kind != "map" or not hnode.value:
            bad(hline, f'host "{host}" holds its keys: `roles:`, `timing:` and `fallback:`')
        else:
            _host(host, hnode, roles_by_host.get(host, []), bad)


HOST_KEYS = ("roles", "timing", "fallback")


def _host(host: str, node: Node, roles: list[str], bad: Bad) -> None:
    for key, (line, value) in node.value.items():
        if key not in HOST_KEYS:
            bad(line, f'host "{host}": unknown key "{key}": one of {", ".join(HOST_KEYS)}')
        elif is_reset(value):
            continue
        elif key == "roles":
            _roles(value, line, host, roles, bad)
        elif key == "fallback":
            check_fallback(host, value, line, bad)
        else:
            check_timing(host, value, line, bad)


def _roles(
    node: Node, kline: int, host: str, roles: list[str], bad: Bad
) -> dict[str, dict[str, Any]] | None:
    """The `roles` key of a host resolved, or None when it is wrong as a whole."""
    if node.kind != "map" or not node.value:
        bad(kline, '"roles" holds one entry per role: `<role>:` then its keys')
        return None
    if not roles:
        bad(kline, f"no plugin agent found for {HOST_NAMES[host]}: the roles cannot be checked")
        return None
    resolved: dict[str, dict[str, Any]] = {}
    sessions = sessions_of(roles)
    for role, (rline, rnode) in node.value.items():
        keys = SESSION_KEYS if role in sessions else ROLE_KEYS
        if role not in roles:
            bad(rline, f'role "{role}" is not one of the plugin\'s roles: {", ".join(roles)}')
        elif is_reset(rnode):
            continue
        elif rnode.kind != "map" or not rnode.value:
            bad(rline, f'role "{role}" is empty: set one of {", ".join(keys)}')
        else:
            resolved[role] = _role((host, keys), role, rnode, bad)
    return resolved


def _number(node: Node) -> float | None:
    """A non-negative finite number from a scalar, else None."""
    if node.kind != "scalar":
        return None
    try:
        value = float(node.value)
    except ValueError:
        return None
    return value if math.isfinite(value) and value >= 0 else None


def _five(node: Node, line: int, where: str, bad: Bad, tier: bool) -> dict[str, Any] | None:
    """The five prices of an entry (or of its `long_context`, which also has `above`), or None
    when a value is wrong or one is missing: none is derived from another."""
    need = PRICE_NAMES + (("above",) if tier else ())
    keys = need if tier else (*need, "long_context")
    rec: dict[str, Any] = {}
    ok = True
    for key, (kline, value) in node.value.items():
        if key not in keys:
            bad(kline, f'{where}: unknown key "{key}": one of {", ".join(keys)}')
            ok = False
        elif key == "long_context":
            found = _long_context(value, kline, where, bad)
            if found:
                rec[key] = found
            else:
                ok = False
        elif (number := _number(value)) is None:
            bad(kline, f'{where}: "{key}" is a number, not negative')
            ok = False
        else:
            rec[key] = number
    absent = [k for k in need if k not in node.value]
    if absent:
        bad(
            line,
            f"{where}: missing {', '.join(absent)} (all five prices are required, "
            "none is derived from another)",
        )
    return rec if ok and not absent else None


def _long_context(value: Node, kline: int, where: str, bad: Bad) -> dict[str, Any] | None:
    if value.kind != "map" or not value.value:
        bad(kline, f"{where}: long_context holds `above` and the five prices")
        return None
    return _five(value, kline, f"{where}: long_context", bad, True)


def _prices(node: Node, kline: int, bad: Bad) -> dict[str, dict[str, Any]]:
    """`prices:` one entry per exact model id, in $/MTok."""
    if node.kind != "map" or not node.value:
        bad(kline, '"prices" holds one entry per model id: `<id>:` then its five prices')
        return {}
    out: dict[str, dict[str, Any]] = {}
    for model, (mline, mnode) in node.value.items():
        if is_reset(mnode):
            continue
        if mnode.kind != "map" or not mnode.value:
            bad(mline, f'prices: "{model}" is empty: set {", ".join(PRICE_NAMES)}')
            continue
        found = _five(mnode, mline, f'prices: "{model}"', bad, False)
        if found:
            out[model] = found
    return out


LONG_GATE_KEYS = "`parallel:` and `commands:`"


def _gate_commands(node: Node, kline: int, bad: Bad) -> None:
    """`long_gate.commands`: a map from a name (letters, digits, `-`, `_`) to one command."""
    if node.kind != "map" or not node.value:
        bad(kline, 'long_gate: "commands" is a map from a name to its command: `<name>: <command>`')
        return
    for name, (line, value) in node.value.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            bad(line, f'long_gate: command name "{name}" is one word: letters, digits, - and _')
        elif is_reset(value):
            continue
        elif value.kind != "scalar" or not value.value.strip():
            bad(line, f'long_gate: command "{name}" is one non-empty command')


def gate_commands(node: Node | None) -> dict[str, str]:
    """The names and commands of a checked `long_gate` node (`{}` when it names none)."""
    held = node.value.get("commands") if node is not None and node.kind == "map" else None
    if held is None or held[1].kind != "map":
        return {}
    return {
        n: v.value.strip()
        for n, (_, v) in held[1].value.items()
        if v.kind == "scalar" and not is_reset(v) and v.value.strip()
    }


def _long_gate(node: Node, kline: int, bad: Bad) -> int:
    """The `long_gate` key: `parallel`, how many long gates may run at once (1 when absent), and
    `commands`, the long gates' names (checked here, read by `gate_commands`)."""
    if node.kind != "map" or not node.value:
        bad(kline, f'"long_gate" holds its keys: {LONG_GATE_KEYS}')
        return 1
    parallel = 1
    for key, (line, value) in node.value.items():
        if key == "commands":
            if not is_reset(value):
                _gate_commands(value, line, bad)
        elif key != "parallel":
            bad(line, f'long_gate: unknown key "{key}": one of parallel, commands')
        elif is_reset(value):
            continue
        elif (
            value.kind != "scalar"
            or not re.fullmatch(r"[0-9]+", value.value)
            or not int(value.value)
        ):
            found = value.value if value.kind == "scalar" else ""
            bad(line, f'long_gate: "parallel" is a whole number, 1 or more, found "{found}"')
        else:
            parallel = int(value.value)
    return parallel


_KEYED: dict[str, Callable[[Node, int, Bad], Any]] = {
    "prices": _prices,
    "board": board_key,
    "ci": ci_key,
    "long_gate": _long_gate,
    "specifying": specifying_key,
    "batch": batch_key,
    "context": context_key,
    "events": events_key,
}

RESET_TEXT = (
    '"default" resets the value: write it plain, default; no agent or model is named "default"'
)


def _quoted_default(value: Node) -> bool:
    return value.kind == "scalar" and not value.plain and value.value == "default"


def _role_agent(role: str, kline: int, value: Node, bad: Bad) -> str | None:
    if _quoted_default(value):
        bad(kline, RESET_TEXT)
    elif value.kind != "scalar" or not value.value.strip():
        bad(kline, f'role "{role}": "agent" is one string')
    elif re.search(r"\s", value.value):
        bad(kline, f'role "{role}": agent "{value.value}" holds whitespace')
    else:
        return str(value.value)
    return None


def _role_model(
    host: str, role: str, key: str, at: tuple[int, Node], bad: Bad
) -> dict[str, Any] | None:
    """A role's `model` or `escalation` (`at`: its line and node): one model of the host's table."""
    kline, value = at
    if _quoted_default(value):
        bad(kline, RESET_TEXT)
        return None
    if value.kind != "scalar" or not value.value.strip():
        bad(kline, f'role "{role}": "{key}" is one string')
        return None
    found, why = resolve(host, value.value)
    if why:
        bad(kline, f'role "{role}": {why}')
    elif found is not None:
        return {"id": found.id, "name": found.name, "start": found.start}
    return None


def _role_list(role: str, key: str, kline: int, value: Node, bad: Bad) -> list[str] | None:
    if value.kind != "list" or not value.value:
        bad(kline, f'role "{role}": "{key}" is a list of names: `[a, b]` or `- a` lines')
    elif any(not n.value.strip() or re.search(r"\s", n.value) for n in value.value):
        bad(kline, f'role "{role}": a name in "{key}" is empty or holds whitespace')
    else:
        return [n.value for n in value.value]
    return None


def _role(on: tuple[str, tuple[str, ...]], role: str, node: Node, bad: Bad) -> dict[str, Any]:
    """One role's keys on a host (`on`: the host and the keys the role takes)."""
    host, keys = on
    rec: dict[str, Any] = {}
    got: Any
    for key, (kline, value) in node.value.items():
        if key not in keys:
            why = f'unknown key "{key}"'
            if key in ROLE_KEYS:
                why = f'"{key}" is not set on a session, which is not an agent'
            bad(kline, f'role "{role}": {why}: one of {", ".join(keys)}')
            continue
        if is_reset(value):
            continue
        if key == "agent":
            got = _role_agent(role, kline, value, bad)
        elif key in ("model", "escalation"):
            got = _role_model(host, role, key, (kline, value), bad)
        elif key == "effort":
            got = role_effort(role, kline, value, bad)
        else:
            got = _role_list(role, key, kline, value, bad)
        if got is not None:
            rec[key] = got
    return rec
