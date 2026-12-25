"""The Drivers' context limits, `context.autocompact` and `context.maximum`: the one home of their
stated limit, of the window the plugin's Driver agent files carry, of the warnings on a setting that
looks wrong (never a refusal) and of the lines that show them.

The API (`limits` is the dict `plugin_files.read_limits` or `limits.limits_from` gives, each entry
`{value, layer, src, layers}`; `resolved` is a playbook as `plugin_files.read_playbook` gives it or
a batch record's `playbook`, None for the plugin's agents):

- `LIMIT_SENTENCE`: the fixed text shown next to the autocompact field.
- `DRIVER_ROLES`: the six Driver roles the limits apply to.
- `agent_window(role) -> int | None`: the `autoCompactWindow` of the plugin's Claude Code agent
  file of `role`; None when the file has none, or with no plugin root.
- `role_agents(resolved, host) -> dict[str, str | None]`: each Driver role mapped to the agent its
  configuration names instead of the plugin's own (the user's own agent, or the generic agent);
  None for a role that runs the plugin's agent.
- `context_warnings(limits, host, resolved=None) -> list[str]`: W1 (autocompact at or above the
  maximum), and on Claude Code W2 (a Driver role running the plugin's agent, whose window differs
  from the autocompact) and W3 (the autocompact outside the host's range), one line each, every one
  starting `context warning: `. W2 is silent for a role that runs another agent and with no plugin
  root; a warning that needs an unset value is silent.
- `summary_lines(limits, host) -> list[str]`: the `context:` summary line of `playbook`, then, on
  Claude Code, `LIMIT_SENTENCE`.
- `list_lines(limits, host, resolved=None) -> list[str]`: the whole `playbook --context` list,
  its warnings last."""

from __future__ import annotations

import re
from typing import Any

from chantier.playbook.config import default_agent
from chantier.playbook.lines import GENERIC_AGENT, context_summary_line
from chantier.plugin_files import FRONTMATTER
from chantier.role_wrappers import agent_file

LIMIT_SENTENCE = (
    "On Claude Code this value acts only through your own Driver agent's file; "
    "the plugin's Drivers carry the shipped value."
)
DRIVER_ROLES = (
    "cr-driver",
    "stack-driver",
    "release-driver",
    "qa-driver",
    "pruning-driver",
)
CLAUDE_RANGE = (100_000, 1_000_000)  # the host's documented autoCompactWindow range
MEASURED_BY = (
    "measured by: round, note, phase --note, brief --note, phase release, lease O-k renew, stack"
)
APPLIES = "applies from each Driver's next take"
COMPACTION = (
    "compaction: Claude Code: the Driver agent files (autoCompactWindow); "
    "Copilot: not set by chantier; T3 Code: not set by chantier"
)
WINDOW = re.compile(r"^autoCompactWindow:\s*([0-9]+)\s*$", re.M)


def agent_window(role: str) -> int | None:
    """The `autoCompactWindow` the plugin's Claude Code agent file of `role` declares in its
    frontmatter; None for a role with no file or no such key, and with no plugin root."""
    path = agent_file("claude", role)
    if path is None:
        return None
    head = FRONTMATTER.match(path.read_text(encoding="utf-8"))
    found = WINDOW.search(head[0]) if head else None
    return int(found[1]) if found else None


def role_agents(resolved: dict[str, Any] | None, host: str) -> dict[str, str | None]:
    """Each Driver role mapped to the agent its configuration starts instead of the plugin's own
    (`(generic)` for a role started as a generic agent); None for the plugin's agent."""
    roles = (resolved or {}).get("roles", {})
    out: dict[str, str | None] = {}
    for role in DRIVER_ROLES:
        rec = roles.get(role) or {}
        agent = GENERIC_AGENT if rec.get("start") == "generic" else rec.get("agent")
        out[role] = None if agent in (None, default_agent(host, role)) else agent
    return out


def _value(limits: dict[str, Any], key: str) -> int | None:
    entry = limits.get(key) or {}
    value = entry.get("value")
    return value if isinstance(value, int) else None


def context_warnings(
    limits: dict[str, Any], host: str, resolved: dict[str, Any] | None = None
) -> list[str]:
    """W1 to W3 (see the module's text): one line each, never a refusal."""
    auto, most = _value(limits, "context.autocompact"), _value(limits, "context.maximum")
    out: list[str] = []
    if auto is not None and most is not None and auto >= most:
        out.append(
            f"context warning: autocompact {auto} is at or above maximum {most}: "
            "the maximum would end a Driver before its host compacts it"
        )
    if host != "claude" or auto is None:
        return out
    others = role_agents(resolved, host)
    by_window: dict[int, list[str]] = {}
    for role in DRIVER_ROLES:
        window = None if others[role] else agent_window(role)
        if window is not None and window != auto:
            by_window.setdefault(window, []).append(role)
    out += [
        f"context warning: autocompact {auto} does not reach the plugin's agent of "
        f"{', '.join(roles)} (window {window}): set it through your own agent's file "
        "(the role's agent: key)"
        for window, roles in by_window.items()
    ]
    low, high = CLAUDE_RANGE
    if not low <= auto <= high:
        out.append(
            f"context warning: autocompact {auto} is outside Claude Code's range, "
            f"{low} to {high} (capped at the model's window)"
        )
    return out


def summary_lines(limits: dict[str, Any], host: str) -> list[str]:
    """The `context:` summary line of `playbook`; on Claude Code the limit sentence follows."""
    return [context_summary_line(limits), *([LIMIT_SENTENCE] if host == "claude" else [])]


def _setting(limits: dict[str, Any], key: str) -> str:
    entry = limits.get(key) or {}
    if entry.get("value") is None:
        return f"{key}: not set"
    label = "" if entry.get("layer") == "defaults" else f" [{entry['layer']}]"
    return f"{key} {entry['value']} from {entry['src']}{label}"


def _windows(resolved: dict[str, Any] | None, host: str) -> str:
    others = role_agents(resolved, host) if host == "claude" else dict.fromkeys(DRIVER_ROLES)
    shown = []
    for role in DRIVER_ROLES:
        if others[role]:
            shown.append(f"{role} {others[role]} (its own file)")
        else:
            window = agent_window(role)
            shown.append(f"{role} {window if window is not None else 'none'}")
    return "driver windows (Claude Code agent files): " + ", ".join(shown)


def list_lines(
    limits: dict[str, Any], host: str, resolved: dict[str, Any] | None = None
) -> list[str]:
    """The `playbook --context` list: both settings with value and source file, the limit
    sentence, the compaction of each host, the Driver agents' windows, when a change applies,
    the commands that measure, then the warnings."""
    return [
        _setting(limits, "context.autocompact"),
        _setting(limits, "context.maximum"),
        LIMIT_SENTENCE,
        COMPACTION,
        _windows(resolved, host),
        APPLIES,
        MEASURED_BY,
        *context_warnings(limits, host, resolved),
    ]
