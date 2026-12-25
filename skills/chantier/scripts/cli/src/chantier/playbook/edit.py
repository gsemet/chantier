"""The configuration as the board's Configuration page shows and edits it, role-free: `config_view`
reads the layers (`layers.py`) and says, for each host and role, the value of `agent`, `model` and
`escalation` in each layer, the one that applies (a model or an escalation as its ordered list), its
layer, how the role starts and whether the repository's file overrides what the page writes, and
the file a write changes (`Target`): the board's, the surface's `projects/<name>/chantier.yaml`
(its surface keys and `models set --surface`: the surface root's), or for `models set` with no
surface the code repository's root file. The writing is `edit_write.py`'s.
It also gives the page's limits and the context limits' warnings (`context_warnings`, never a
refusal)."""

from __future__ import annotations

import contextlib
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.files import retry
from chantier.core.repo import Repo
from chantier.playbook import (
    config,
    edit_environments,
    edit_text,
    edit_views,
    effort,
    escalation,
    layers,
    lists,
    models,
    newest,
    timing,
)
from chantier.playbook.limits_check import LIMIT_KEYS
from chantier.playbook.lines import GENERIC_AGENT, timing_warnings
from chantier.playbook.yaml_subset import Node, is_reset
from chantier.plugin_files import (
    HOSTS,
    _by_host,
    config_warnings,
    plugin_role_descriptions,
    plugin_root,
    skill_dir,
)
from chantier.roles_data import default_effort
from chantier.skill_roles import session_descriptions
from chantier.store import READ_ONLY

KEYS = ("agent", "model", "escalation", "effort")
PROJECT_LABEL = "surface project"
SURFACE_LABEL = "surface"
REPOSITORY_LABEL = "repository"
LABELS = ("defaults", "surface", PROJECT_LABEL, REPOSITORY_LABEL)
TOOLS_FILE = "the agent file's"
TOOLS_CALLER = "the caller's, not restricted"


def _defaults_path() -> Path | None:
    root = plugin_root()
    return root / "config" / "chantier.defaults.yml" if root else None


def _sha(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


@dataclass
class Target:
    """The file a write changes, its folder's existing one, else `chantier.yaml`, and the layer it
    is judged as: the surface's project file, its root file, or the code repository's root
    file."""

    path: Path
    shown: str
    both: str | None  # the line of Q1's refusal when both names are present
    label: str = PROJECT_LABEL


def _target(repo: Repo, label: str = PROJECT_LABEL) -> Target:
    if label == PROJECT_LABEL:
        folder = repo.project_folder
    else:
        folder = repo.surface_root if label == SURFACE_LABEL else repo.root
    found = [folder / n for n in config.FILES if (folder / n).is_file()]
    path = (
        repo.store.config_path if label == PROJECT_LABEL else (found or [folder / config.FILE])[0]
    )
    if path is None:
        raise ChantierError(READ_ONLY, EXIT_PRECONDITION)
    both = None
    if len(found) > 1:
        both = f"{' and '.join(layers.display(repo, p) for p in found)} are both present: keep one"
    return Target(path, layers.display(repo, path), both, label)


def command_target(repo: Repo) -> Target:
    """The file `models set` writes without `--surface`: the surface's project file, the one the
    board writes; with no surface, the code repository's root file, in its main checkout."""
    return _target(repo) if repo.external else _target(repo, REPOSITORY_LABEL)


def surface_target(repo: Repo) -> Target | None:
    """The surface root's `chantier.yaml`, the file the surface keys and `models set --surface`
    are saved in; None with no planning surface."""
    return _target(repo, SURFACE_LABEL) if repo.external and repo.surface_root.is_dir() else None


def _read_bytes(path: Path) -> bytes | None:
    return retry(path.read_bytes) if path.is_file() else None


# --- reading ------------------------------------------------------------------------------------


def _leaf(tree: Node | None, path: tuple[str, ...]) -> str | list[str] | None:
    """What a layer holds at a path: its text, the texts of a list of several (a list of one is its
    text), `"reset"` for a plain `default`, `~` or `null` at the leaf or above it, None when it
    holds nothing."""
    node = tree
    for key in path:
        if node is None or node.kind != "map" or key not in node.value:
            return None
        node = node.value[key][1]
        if is_reset(node):
            return "reset"
    if node is None or node.kind == "map":
        return None
    texts = [str(item.value) for item in lists.items(node)]
    return texts[0] if len(texts) == 1 else texts or None


def _by_layer(
    defaults: Node | None, user: list[layers.Layer], path: tuple[str, ...]
) -> dict[str, str | list[str] | None]:
    held = {layer.label: layer.tree for layer in user}
    return {
        label: _leaf(defaults if label == "defaults" else held.get(label), path) for label in LABELS
    }


def _model_entry(model: models.Model) -> dict[str, str]:
    held = {"id": model.id, "name": model.name}
    return held | ({"alias": model.alias} if model.alias else {})


def _effective_model(
    host: str, role: str, node: Node | None, defaults: Node | None
) -> dict[str, Any]:
    """The list of models that applies to a role, its first entry (`effective`) and its layer."""
    if node is not None and "model" in node.value:
        held = node.value["model"][1]
        entries, layer = [_model_entry(m) for m in lists.held_models(host, held)], held.layer
    else:
        shipped = lists.default_list(defaults, host, role, "model")
        entries, layer = [_model_entry(m) for m in shipped], "defaults"
    return {
        "effective": entries[0] if entries else None,
        "list": entries,
        "layer": layer if entries else None,
    }


def _effective_agent(host: str, role: str, node: Node | None, start: str) -> tuple[str, str | None]:
    if start == "generic":
        return GENERIC_AGENT, None
    if node is not None and "agent" in node.value:
        held = node.value["agent"][1]
        return str(held.value), held.layer
    return config.default_agent(host, role), "defaults"


def _overridden(user: list[layers.Layer], host: str, role: str) -> tuple[str | None, list[str]]:
    """The code repository's file, when it sets or resets a key the page writes for this row."""
    repository = next((layer for layer in user if layer.label == "repository"), None)
    if repository is None:
        return None, []
    keys = [
        k for k in KEYS if _leaf(repository.tree, ("hosts", host, "roles", role, k)) is not None
    ]
    return (repository.display if keys else None), keys


def _effort_row(
    host: str, role: str, user: list[layers.Layer], defaults: Node | None
) -> dict[str, Any]:
    """The role's effort on a host: what applies, what would apply with the page's key removed
    (`inherited`), and whether the host can start an agent with one (`allowed`)."""

    def applied(held: list[layers.Layer]) -> tuple[str | None, str | None]:
        found = effort.effort_map(defaults, held, host).get(role, {})
        if "value" in found:
            return found["value"], found.get("layer", "defaults")
        return default_effort(role, host), None

    allowed = models.EFFORT_AT_START[host]
    value, layer = applied(user) if allowed else (None, None)
    below = [one for one in user if one.label != PROJECT_LABEL]
    return {
        "layers": _by_layer(defaults, user, ("hosts", host, "roles", role, "effort")),
        "effective": value,
        "layer": layer,
        "inherited": applied(below)[0] if allowed else None,
        "allowed": allowed,
    }


def _row(
    host: str,
    role: str,
    user: list[layers.Layer],
    defaults: Node | None,
    judged: layers.Judged,
) -> dict[str, Any]:
    node = judged.nodes.get(role)
    refusal = judged.refusals.get(role)
    rec = judged.roles.get(role) or {}
    session = role in judged.sessions  # no agent: neither its name nor its tools
    start = "refused" if refusal else str(rec.get("start", "session" if session else "plugin"))
    agent, agent_layer = (None, None) if session else _effective_agent(host, role, node, start)
    where, keys = _overridden(user, host, role)
    return {
        "role": role,
        "agent": {
            "layers": _by_layer(defaults, user, ("hosts", host, "roles", role, "agent")),
            "effective": agent,
            "layer": agent_layer,
        },
        "model": {
            "layers": _by_layer(defaults, user, ("hosts", host, "roles", role, "model")),
            **_effective_model(host, role, node, defaults),
        },
        "escalation": escalation.row(host, role, node, defaults, judged.refusals)
        | {"layers": _by_layer(defaults, user, ("hosts", host, "roles", role, "escalation"))},
        "effort": _effort_row(host, role, user, defaults),
        "overridden_by": where,
        "overridden_keys": keys,
        "start": start,
        "refusal": refusal,
        "tools": None if session else TOOLS_CALLER if start == "generic" else TOOLS_FILE,
        "session": session,
    }


def _catalog(host: str) -> list[dict[str, Any]]:
    """The host's models; on Copilot each carries its `plans` as `copilot-models.json` gives them
    (None when the entry is not there), read again at each call."""
    if host != "copilot":
        return [{"id": m.id, "name": m.name} for m in models.MODELS[host]]
    plans = {m["id"]: m.get("plans") for m in models.copilot_catalog()}
    return [{"id": m.id, "name": m.name, "plans": plans.get(m.id)} for m in models.MODELS[host]]


def _words(host: str, rows: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """What each word a layer writes in a list means on the host, as a start reads it: the exact
    model (`id`) and, for a family, its `newest-` alias: written so, or, on Claude Code alone, a
    bare family word (`opus`), which means the same."""
    families = {m.alias for m in models.families(host).values()}
    held = [v for r in rows for k in ("model", "escalation") for v in r[k]["layers"].values() if v]
    words = (w for v in held if v != "reset" for w in ([v] if isinstance(v, str) else v))
    out: dict[str, dict[str, str]] = {}
    for word in words:
        if found := models.resolve(host, word)[0]:
            bare = models.NEWEST + word.strip().lower()
            alias = bare if host == "claude" and bare in families else found.alias
            out[word] = {"id": found.id} | ({"alias": alias} if alias else {})
    return out


def _host(
    host: str,
    roles_by_host: dict[str, list[str]],
    user: list[layers.Layer],
    defaults: Node | None,
    problems: list[str],
) -> tuple[dict[str, Any], layers.Judged]:
    judged = layers.judge(user, host, roles_by_host, defaults, tolerate=True)
    problems += [p for p in judged.problems if p not in problems]
    own = session_descriptions(skill_dir(), plugin_root())
    descriptions = plugin_role_descriptions(host) | own
    held = timing.timing_from(user, defaults)[host] if defaults else None
    rows = [
        {**_row(host, r, user, defaults, judged), "description": descriptions.get(r)}
        for r in roles_by_host[host]
    ]
    return {
        "name": models.HOST_NAMES[host],
        "named_agent_model_at_start": models.NAMED_AGENT_MODEL_AT_START[host],
        "open_models": host in models.OPEN_MODEL_HOSTS,
        "catalog": _catalog(host),
        "families": [
            {"alias": m.alias, "id": m.id, "name": m.name} for m in models.families(host).values()
        ],
        "timing_warnings": timing_warnings(held, host),
        "roles": rows,
        "words": _words(host, rows),
        "fallback": edit_views.no_fallback(LABELS),
    }, judged


def _flat(node: Node, path: tuple[str, ...]) -> list[dict[str, str]]:
    """The merged tree's leaves, each with its layer, but each role's `agent`, `model`,
    `escalation` and `effort` (not shown)."""
    if node.kind == "map":
        return [
            leaf for key, (_, child) in node.value.items() for leaf in _flat(child, (*path, key))
        ]
    if path[:1] == ("hosts",) and path[-1] in (*KEYS, "effort"):
        return []
    if path[:1] == ("hosts",) and path[2:3] == ("timing",):
        return []  # the page shows it under Settings
    if ".".join(path) in LIMIT_KEYS or path[:1] == ("surface",):
        return []  # the page shows it under Settings, or for all projects
    if path[:1] == ("environments",):
        return []  # a list of machines, not a value: the page shows it under Settings
    value = ", ".join(n.value for n in node.value) if node.kind == "list" else node.value
    return [{"path": ".".join(path), "value": str(value), "layer": node.layer}] if value else []


def _batch(repo: Repo) -> str | None:
    try:
        found = repo.batch_ids()
    except (ChantierError, OSError, ValueError):
        return None
    return found[0] if found else None


def _surface(user: list[layers.Layer], defaults: Node | None, target: Target | None) -> Any:
    """The surface group: its two keys and the `environments`, the file they are saved in and that
    file's hash; None with no planning surface."""
    if target is None:
        return None
    data = _read_bytes(target.path)
    machines = None
    if not target.both:
        with contextlib.suppress(UnicodeDecodeError):  # the view's problems name the file
            machines = edit_environments.listed(edit_text.decoded(data), target.shown)[0]
    return edit_views.surface_view(user, defaults, target.shown, _sha(data), machines)


def _view(
    repo: Repo,
    user: list[layers.Layer],
    defaults: Node | None,
    problems: list[str],
    held: tuple[Target | None, bytes | None],
) -> dict[str, Any]:
    target, data = held  # the file a write changed, or the page's (None with no surface), its bytes
    if target is not None and target.label == SURFACE_LABEL:
        target = _writable(repo)  # the surface group has its own file, below
        data = _read_bytes(target.path) if target else None
    surface = surface_target(repo)
    roles_by_host = _by_host()
    hosts: dict[str, Any] = {}
    last: layers.Judged | None = None
    for host in HOSTS:
        hosts[host], last = _host(host, roles_by_host, user, defaults, problems)
    assert last is not None
    return {
        "hosts": hosts,
        "timing": edit_views.timing_view(user, defaults),
        "limits": (limits := edit_views.limits_view(user, defaults)),
        "context_warnings": edit_views.context_warnings(hosts, limits),
        "gone_warnings": config_warnings(repo),
        "newest": newest.moves_in_use(repo, hosts),
        "surface": _surface(user, defaults, surface),
        "others": _flat(last.merged.tree, ()),
        "files": [
            {"label": "defaults", "path": layers.DEFAULTS_DISPLAY},
            *({"label": layer.label, "path": layer.display} for layer in user),
        ],
        "problems": problems,
        "writable": target is not None,
        "file": target.shown if target else None,
        "sha256": _sha(data),
        "batch": _batch(repo),
    }


def _writable(repo: Repo) -> Target | None:
    return _target(repo) if repo.external and repo.project_folder.is_dir() else None


def config_view(repo: Repo) -> dict[str, Any]:
    """The Configuration page's data: see the module's text."""
    roles_by_host = _by_host()
    defaults, problems = layers.read_defaults(_defaults_path(), roles_by_host)
    user, found = layers.read_user(repo, roles_by_host)
    target = _writable(repo)
    data = _read_bytes(target.path) if target else None
    return _view(repo, user, defaults, [*problems, *found], (target, data))
