"""The playbook, the team and the escalation as printed lines."""

from __future__ import annotations

from typing import Any

from chantier.playbook.config import FILE, default_agent
from chantier.playbook.models import HOST_NAMES, NAMED_AGENT_MODEL_AT_START, WORKER_EFFORT
from chantier.roles_data import load_roles

GENERIC_AGENT = "(generic)"
GENERIC_TOOLS = "(the caller's, not restricted)"


def _model_text(model: dict[str, Any]) -> str:
    return f"{model['start']} ({model['id']}, {model['name']})"


def _escalation_text(entry: dict[str, Any]) -> str:
    """An escalation as printed: the model as `_model_text` gives it, and `(generic)` when the
    escalated role starts as a generic agent."""
    text = _model_text(entry)
    return f"{text} (generic)" if entry.get("mode") == "generic" else text


def _agent(rec: dict[str, Any]) -> str | None:
    """The agent a role's record names: the generic agent when the role starts generic."""
    return GENERIC_AGENT if rec.get("start") == "generic" else rec.get("agent")


def _labelled(text: str, labels: dict[str, str], key: str) -> str:
    return f"{text} [{labels[key]}]" if labels.get(key) else text


def _effort_text(effort: dict[str, str]) -> str:
    """An entry of the effort map: the value with its layer when a user layer set it, or the
    layer that took it back."""
    if "reset" in effort:
        return f"effort=(none) [reset in {effort['reset']}]"
    return _labelled(f"effort={effort['value']}", effort, "layer")


def _fields(
    rec: dict[str, Any],
    agent: str | None,
    unset_model: bool,
    labels: dict[str, str] | None = None,
    resets: dict[str, str] | None = None,
) -> str:
    """A role's keys, each followed by the layer that set it, or `reset in <layer>` when a layer
    took the value back. A value no user layer set has no label. A role started generic prints
    `agent=(generic)` and, after its model, that its tools are the caller's. `rec["effort"]` is
    the role's entry of the effort map (or None), printed after the model."""
    labels, resets = labels or {}, resets or {}

    def one(key: str, text: str) -> str:
        if key in resets and key not in rec:
            return f"{text} [reset in {resets[key]}]"
        return _labelled(text, labels, key)

    parts = [one("agent", f"agent={agent}")] if agent else []
    if rec.get("model"):
        parts.append(one("model", f"model={_model_text(rec['model'])}"))
    elif unset_model:
        parts.append(one("model", "model=(its file's)"))
    if rec.get("effort"):
        parts.append(_effort_text(rec["effort"]))
    if rec.get("start") == "generic":
        parts.append(f"tools={GENERIC_TOOLS}")
    for key in ("skills", "tools"):
        if rec.get(key):
            parts.append(one(key, f"{key}={','.join(rec[key])}"))
        elif key in resets:
            parts.append(f"{key}=(none) [reset in {resets[key]}]")
    return " ".join(parts)


def session_line(
    role: str,
    resolved: dict[str, Any] | None,
    shipped: dict[str, Any] | None,
    effort: dict[str, Any] | None,
) -> str | None:
    """A session role's line: the model in effect, always named (the user's, else the `shipped`
    one), then its effort, each with the layer that set it or took it back; no agent. None with
    nothing to name."""
    rec = (resolved or {}).get("roles", {}).get(role, {})
    layers = (resolved or {}).get("layers", {})
    labels = rec_labels(layers, role)
    reset = layers.get("resets", {}).get(role, {}).get("model")
    if "model" not in rec and reset:
        labels = {"model": f"reset in {reset}"}
    held = {"model": rec.get("model") or shipped, "effort": (effort or {}).get(role)}
    fields = _fields(held, None, False, labels)
    return f"{role}: {fields}" if fields else None


def _escalated(fields: str, escalation: dict[str, Any] | None) -> str:
    """A role's fields followed by its `escalation` (an entry of the map, with its layer when a
    user layer set it)."""
    if not escalation:
        return fields
    text = f"escalation={_escalation_text(escalation)}"
    if escalation.get("layer"):
        text = f"{text} [{escalation['layer']}]"
    return f"{fields} {text}".strip()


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
    roles: list[str],
    recorded: str | None = None,
    maps: tuple[dict[str, Any] | None, dict[str, Any] | None] = (None, None),
) -> list[str]:
    """The playbook, one line per role of the plugin, then one per need. `maps` are the effective
    escalation and effort maps: a role with one prints it after its model, the effort first."""
    escalation, effort = (one or {} for one in maps)
    if resolved is None:
        head = "playbook: no chantier.yaml, the plugin's agents and models"
    elif recorded:
        head = f"playbook: {_files(resolved)} as {recorded} opened it, host {host}"
    else:
        head = f"playbook: {_files(resolved)}, valid, host {host}"
    lines = [head]
    configured = (resolved or {}).get("roles", {})
    layers = (resolved or {}).get("layers", {})
    for role in roles:
        rec = configured.get(role, {})
        fields = _fields(
            {**rec, "effort": effort.get(role)},
            _agent(rec) or default_agent(host, role),
            True,
            {k: v for k, v in rec_labels(layers, role).items() if k in rec},
            layers.get("resets", {}).get(role),
        )
        lines.append(f"{role}: " + _escalated(fields, escalation.get(role)))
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


def escalate_line(escalation: dict[str, Any] | None) -> str:
    """The escalation of each role that has one on the host, or that there is none."""
    if not escalation:
        return "escalate: (none on this host)"
    return "escalate: " + "; ".join(f"{r} {_escalation_text(e)}" for r, e in escalation.items())


def fallback_line(
    found: dict[str, Any] | None,
    problems: list[str],
    host: str,
    resolved: dict[str, Any] | None = None,
) -> str:
    """The `fallback:` line: the user's ordered list of the host, each model by its start value
    and its name, then the layer that set it (none for a shipped list); `(none)` with no list;
    `not readable: <first problem>` when the configuration does not check. On a host that cannot
    start a named agent with a model, each role the playbook `resolved` starts as the user's own
    agent is named: it has no fallback."""
    if problems:
        return f"fallback: not readable: {problems[0]}"
    if not found or not found.get("models"):
        return "fallback: (none)"
    text = "fallback: " + ", ".join(_model_text(m) for m in found["models"])
    if found.get("layer") and found["layer"] != "defaults":
        text = f"{text} [{found['layer']}]"
    if not NAMED_AGENT_MODEL_AT_START[host]:
        own = [r for r, rec in (resolved or {}).get("roles", {}).items() if rec.get("agent")]
        text += "".join(f"; no fallback for {r}: its own agent" for r in own)
    return text


def ci_lines(resolved: dict[str, Any] | None) -> list[str]:
    """The `ci:` line, only when `beside_gate` is on."""
    if not resolved or not (resolved.get("ci") or {}).get("beside_gate"):
        return []
    return [
        f"ci: beside the long gate ({_layer_names(resolved, 'ci')}): push at the approved round, "
        "run the long gate while CI runs"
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


def worker_effort(record: Any) -> str | None:
    """The effort of a worker with none of its own, on the batch's host: none on a host that
    cannot apply one, and none in a batch opened before the key."""
    return None if record.effort is None else WORKER_EFFORT.get(record.host)


def _team_effort(record: Any) -> dict[str, Any]:
    """The record's effort map, where every role a Driver starts has a value: its own, else the
    host's default (a reset worker included)."""
    effort = dict(record.effort or {})
    if default := worker_effort(record):
        for role in load_roles():
            if "driver" in role.started_by and "value" not in effort.get(role.name, {}):
                effort[role.name] = {"value": default}
    return effort


def team_lines(record: Any) -> list[str]:
    """One `team:` line per role the batch's record configures, with the keys set and its effort,
    each with its layer; none for a session role, which no Driver starts."""
    resolved = record.playbook
    if not resolved:
        return []
    layers = resolved.get("layers", {})
    effort = _team_effort(record)
    return [
        f"team: {role} "
        + _escalated(
            _fields(
                {**rec, "effort": effort.get(role)},
                _agent(rec),
                False,
                rec_labels(layers, role),
            ),
            _team_escalation(rec, layers, role),
        )
        for role, rec in resolved.get("roles", {}).items()
        if rec.get("start") != "session"
    ]


def _team_escalation(
    rec: dict[str, Any], layers: dict[str, Any], role: str
) -> dict[str, Any] | None:
    """The escalation a user layer set on a configured role, with that layer's label."""
    held = rec.get("escalation")
    return {**held, "layer": rec_labels(layers, role).get("escalation")} if held else None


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
