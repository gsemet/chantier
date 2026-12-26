"""The playbook, the team and the escalation as printed lines."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chantier.playbook import choice
from chantier.playbook.config import FILE, default_agent
from chantier.playbook.lists import Starts
from chantier.playbook.models import HOST_NAMES, OPEN_MODEL_HOSTS

# a role's layer labels, then the layers that took a key back
Labels = tuple[dict[str, str], dict[str, str]]
GENERIC_AGENT = "(generic)"
GENERIC_TOOLS = "(the caller's, not restricted)"


@dataclass(frozen=True)
class View:
    """What `playbook` shows of a start: what a start reads now, what the session says is offered,
    and, when the configuration cannot be read in a batch, the first problem."""

    starts: Starts
    offered: choice.Offered | None = None
    unread: str | None = None


def _labelled(text: str, labels: dict[str, str], key: str) -> str:
    return f"{text} [{labels[key]}]" if labels.get(key) else text


def _effort_text(effort: dict[str, str]) -> str:
    """An entry of the effort map: the value with its layer when a user layer set it, or the
    layer that took it back."""
    if "reset" in effort:
        return f"effort=(none) [reset in {effort['reset']}]"
    return _labelled(f"effort={effort['value']}", effort, "layer")


def _list_text(role: str, key: str, held: dict[str, Any], view: View) -> tuple[str, str | None]:
    """A role's `model=` or `escalation=` part, with the layer of a user list or the layer that
    took one back, and the line that says none of the list is available."""
    found = choice.choose(held["list"], view.offered)
    text = f"{key}={choice.choice_text(found)}"
    reset = view.starts.resets.get(role, {}).get(key)
    if held.get("layer"):
        text = f"{text} [{held['layer']}]"
    elif reset:
        text = f"{text} [reset in {reset}]"
    if found.chosen:
        return text, None
    if key == "model":
        return text, choice.none_model(role, found)
    return text, choice.none_escalation(found)


def _agent_parts(
    role: str, rec: dict[str, Any], agent: str, view: View, labels: Labels
) -> list[str]:
    """`agent=`, with the layer that set it or took it back; `(generic)` when the model chosen
    starts a generic agent."""
    named, resets = labels
    held = view.starts.models.get(role)
    first = choice.choose(held["list"], view.offered).chosen if held else None
    if first and first.get("mode") == "generic":
        return [f"agent={GENERIC_AGENT}"]
    if rec.get("agent"):
        return [_labelled(f"agent={rec['agent']}", named, "agent")]
    if "agent" in resets:
        return [f"agent={agent} [reset in {resets['agent']}]"]
    return [f"agent={agent}"]


def _needs_parts(rec: dict[str, Any], labels: Labels) -> list[str]:
    named, resets = labels
    parts = []
    for key in ("skills", "tools"):
        if rec.get(key):
            parts.append(_labelled(f"{key}={','.join(rec[key])}", named, key))
        elif key in resets:
            parts.append(f"{key}=(none) [reset in {resets[key]}]")
    return parts


def role_lines(
    role: str, rec: dict[str, Any], agent: str | None, view: View, layers: dict[str, Any]
) -> list[str]:
    """A role's line, then the lines that say a list of it has no available model. `rec` is the
    role as configured (a batch's, as it opened), `agent` the plugin's agent (None for a session,
    which is no agent). The models and the effort are those of `view`, read now. A role started
    generic prints that its tools are the caller's."""
    named = rec_labels(layers, role)
    labels = ({k: v for k, v in named.items() if k in rec}, layers.get("resets", {}).get(role, {}))
    parts = _agent_parts(role, rec, agent, view, labels) if agent else []
    generic = f"agent={GENERIC_AGENT}" in parts
    none: list[str] = []
    models = view.starts.models.get(role)
    escalation = view.starts.escalation.get(role)
    if view.unread is None:
        if models:
            text, line = _list_text(role, "model", models, view)
            parts.append(text)
            none += [line] if line else []
        elif agent and role in view.starts.agents:
            parts.append("model=(its file's)")
        if role in view.starts.effort:
            parts.append(_effort_text(view.starts.effort[role]))
    if generic:
        parts.append(f"tools={GENERIC_TOOLS}")
    parts += _needs_parts(rec, labels)
    if view.unread is None and escalation:
        text, line = _list_text(role, "escalation", escalation, view)
        parts.append(text)
        none += [line] if line else []
    return [f"{role}: {' '.join(parts)}", *none] if parts else []


def _files(resolved: dict[str, Any]) -> str:
    """The user files read, weakest first; a record from before the layers has one `file`."""
    return ", ".join(resolved.get("files") or [resolved.get("file") or FILE])


def _layer_names(resolved: dict[str, Any], key: str) -> str:
    """The distinct layers behind the `prices` entries (or the one behind `ci`), in order."""
    if key == "prices":
        names = list(dict.fromkeys((resolved.get("price_layers") or {}).values()))
    else:
        names = [resolved.get("layers", {}).get("ci")]
    return ", ".join(n for n in names if n) or FILE  # a record from before the layers: the file


_PRICE_NOTES = {
    "copilot": "prices: not used on Copilot, whose records carry the price",
}


def playbook_lines(
    resolved: dict[str, Any] | None,
    host: str,
    roles: tuple[list[str], list[str]],
    recorded: str | None,
    view: View,
) -> list[str]:
    """The playbook: one line per role of the plugin, then one per session role (`roles`: both),
    then one per need. `resolved` is the configuration (a batch's, as it opened), `view` what a
    start reads now."""
    agents, sessions = roles
    if resolved is None:
        head = "playbook: no chantier.yaml, the plugin's agents and models"
    elif recorded:
        head = f"playbook: {_files(resolved)} as {recorded} opened it, host {host}"
    else:
        head = f"playbook: {_files(resolved)}, valid, host {host}"
    lines = [head]
    if view.unread is not None:
        lines.append(f"models: not readable: {view.unread}")
    elif host in OPEN_MODEL_HOSTS and view.offered is None:
        lines.append(choice.NOT_TOLD)
    configured = (resolved or {}).get("roles", {})
    layers = (resolved or {}).get("layers", {})
    for role in agents:
        rec = configured.get(role, {})
        lines += role_lines(role, rec, default_agent(host, role), view, layers)
    for role in sessions:
        lines += role_lines(role, {}, None, view, layers)
    if resolved and resolved.get("prices"):
        names = _layer_names(resolved, "prices")
        lines.append(f"prices: {', '.join(resolved['prices'])} ({names}, above the built-in table)")
        if note := _PRICE_NOTES.get(host):
            lines.append(note)
    lines += ci_lines(resolved)
    lines += [
        f"needs: {role}: "
        + "; ".join(
            _labelled(f"{k} {', '.join(rec[k])}", rec_labels(layers, role), k)
            for k in ("skills", "tools")
            if rec.get(k)
        )
        for role, rec in configured.items()
        if rec.get("skills") or rec.get("tools")
    ]
    return lines


def rec_labels(layers: dict[str, Any], role: str) -> dict[str, str]:
    """The label of the layer behind each key of a role, `{}` for a record from before them."""
    found: dict[str, str] = layers.get("roles", {}).get(role, {})
    return found


def escalate_line(view: View) -> str:
    """The escalation chosen for each role that has one on the host, or that there is none."""
    if view.unread is not None:
        return f"escalate: not readable: {view.unread}"
    if not view.starts.escalation:
        return "escalate: (none on this host)"
    chosen = []
    for role, held in view.starts.escalation.items():
        found = choice.choose(held["list"], view.offered)
        text = choice.entry_text(found.chosen) if found.chosen else choice.NONE_WORD
        chosen.append(f"{role} {text}")
    return "escalate: " + "; ".join(chosen)


def ci_lines(resolved: dict[str, Any] | None) -> list[str]:
    """The `ci:` line, only when `beside_gate` is on."""
    if not resolved or not (resolved.get("ci") or {}).get("beside_gate"):
        return []
    return [
        f"ci: beside the long gate ({_layer_names(resolved, 'ci')}): push at the approved round, "
        "run the long gate while CI runs (`help ci-beside-gate`)"
    ]


IGNORED_COMMANDS = (
    "long_gate.commands in {path} ignored: only the code repository's root chantier.yaml names "
    "a long gate's command"
)


def long_gate_lines(commands: dict[str, str], ignored: list[str]) -> list[str]:
    """The `long gate:` lines: the names and commands of the code repository's root
    `chantier.yaml`, or that none is named; then one line for each surface file whose
    `long_gate.commands` is ignored."""
    if commands:
        named = ", ".join(f"{n} ({c})" for n, c in commands.items())
        first = f"long gate: {named} (chantier.yaml: long_gate.commands)"
    else:
        first = "long gate: none named in chantier.yaml (long_gate.commands)"
    return [first, *(f"long gate: {IGNORED_COMMANDS.format(path=p)}" for p in ignored)]


def ci_source(resolved: dict[str, Any] | None) -> str:
    """Where `beside_gate` was set: the layer's label, or the file's name in an old record."""
    return _layer_names(resolved or {}, "ci")


def team_lines(record: Any) -> list[str]:
    """One `team:` line per role the batch's record configures with an agent, skills or tools,
    each with its layer; none for a session role, which no Driver starts. A model and an effort
    are not here: each start reads them with `brief`."""
    resolved = record.playbook
    if not resolved:
        return []
    layers = resolved.get("layers", {})
    out = []
    for role, rec in resolved.get("roles", {}).items():
        if rec.get("start") == "session":
            continue
        named = rec_labels(layers, role)
        parts = [_labelled(f"agent={rec['agent']}", named, "agent")] if rec.get("agent") else []
        parts += _needs_parts(rec, (named, {}))
        if parts:
            out.append(f"team: {role} {' '.join(parts)}")
    return out


SECONDS_PER_MINUTE = 60
TIMING_WORDS = {
    "steering_wake": "steering wake",
    "cache_ttl": "cache TTL",
    "ci_reruns": "CI re-runs",
}


def minutes(seconds: int) -> str:
    """A duration as the CLI prints it: `30 min`, or `1 min 30 s` when not whole minutes."""
    whole, rest = divmod(seconds, SECONDS_PER_MINUTE)
    return f"{whole} min {rest} s" if rest else f"{whole} min"


def _timing_entry(setting: str, entry: dict[str, Any]) -> str:
    value = str(entry["value"]) if setting == "ci_reruns" else minutes(entry["value"])
    text = f"{TIMING_WORDS[setting]} {value}"
    return text if entry["layer"] == "defaults" else f"{text} [{entry['layer']}]"


def _timing_rows(timing: dict[str, Any], host: str) -> list[tuple[str, dict[str, Any]]]:
    """Each printed row of a host: its name and the settings it reads, in a fixed order. A
    Copilot host also has `other models`: the general values."""
    name = HOST_NAMES[host]
    rows: list[tuple[str, dict[str, Any]]] = []
    for column, settings in timing["columns"].items():
        label = f"{column} models" if host == "copilot" else column
        rows.append((f"{name} {label}", {s: e for s, e in settings.items() if e is not None}))
    if host == "copilot":
        rows.append((f"{name} other models", {s: e for s, e in timing["general"].items() if e}))
    return rows


def timing_lines(timing: dict[str, Any] | None, host: str) -> list[str]:
    """One `timing:` line per column of the host, with the settings that column reads, each
    followed by the layer that set it (none for a shipped default)."""
    if not timing:
        return []
    return [
        f"timing: {name}: " + ", ".join(_timing_entry(s, e) for s, e in settings.items())
        for name, settings in _timing_rows(timing, host)
    ]


def _limit_text(name: str, entry: dict[str, Any] | None) -> str:
    if entry is None or entry.get("value") is None:
        return f"{name}: not set"
    text = f"{name} {entry['value']}"
    return text if entry["layer"] == "defaults" else f"{text} [{entry['layer']}]"


def limits_line(limits: dict[str, Any], markers: list[str]) -> str:
    """The `limits:` line: how many CRs are specified at once (and the `work/specifying` markers
    counted against it, by CR folder), then the slots of a new batch, each followed by the layer
    that set it (none for a shipped default); `at the limit` when the markers reach the limit."""
    parallel = limits.get("specifying.parallel")
    unset = not parallel or parallel["value"] is None
    first = _limit_text("specifying parallel" if unset else "specifying", parallel)
    held = f"markers {len(markers)}" + (f" ({', '.join(markers)})" if markers else "")
    line = f"limits: {first}, {held}; {_limit_text('batch slots', limits.get('batch.slots'))}"
    if parallel and parallel["value"] is not None and len(markers) >= parallel["value"]:
        line += "; specifying at the limit"
    return line


def context_summary_line(limits: dict[str, Any]) -> str:
    """The `context:` summary line of `playbook`: the Drivers' autocompact and maximum, each
    followed by the layer that set it (none for a shipped default), `not set` with no value."""
    return (
        f"context: {_limit_text('autocompact', limits.get('context.autocompact'))}, "
        f"{_limit_text('maximum', limits.get('context.maximum'))}"
    )


def events_line(rules: dict[str, Any]) -> str:
    """The `events:` line: how soon after its start a watcher may end, followed by the layer that
    set it (none for a shipped default)."""
    if rules.get("text") is None:
        return "events: wake every: not set"
    text = f"events: wake every {rules['text']}"
    return text if rules["layer"] == "defaults" else f"{text} [{rules['layer']}]"


def timing_warnings(timing: dict[str, Any] | None, host: str) -> list[str]:
    """One line for each column whose steering wake is longer than its cache TTL."""
    if not timing:
        return []
    out = []
    for name, settings in _timing_rows(timing, host):
        wake, ttl = settings.get("steering_wake"), settings.get("cache_ttl")
        if wake and ttl and wake["value"] > ttl["value"]:
            out.append(
                f"timing: {name}: steering wake {minutes(wake['value'])} is above the cache TTL "
                f"{minutes(ttl['value'])}: each wake starts cold"
            )
    return out


def timing_text(timing: dict[str, Any] | None, host: str) -> str:
    """The timing lines on one line, for the brief."""
    return "; ".join(line.removeprefix("timing: ") for line in timing_lines(timing, host))
