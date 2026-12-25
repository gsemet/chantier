"""The change of a role's `agent`, `model` or `escalation` (a text, or a model list) or `effort`,
or of a limit,
in a user's configuration file, the rest kept: `edit_surface_file` for the board, in the surface's
project file, `edit_file` for `models set`, in the file its caller names (`edit.command_target`,
or `edit.surface_target` with `--surface`). One function checks and writes both, judging the new
text as the layer it is; neither appends a journal line."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.files import write_bytes
from chantier.core.repo import Repo
from chantier.lifecycle.stages import changes_lock
from chantier.playbook import config, edit, edit_text, edit_views, layers, lists, models
from chantier.playbook import edit_environments as env
from chantier.playbook.edit import KEYS, LABELS, PROJECT_LABEL, SURFACE_LABEL, Target
from chantier.playbook.limits_check import LIMIT_KEYS
from chantier.playbook.role_models import TWICE
from chantier.playbook.yaml_subset import Node
from chantier.plugin_files import HOSTS, _by_host
from chantier.roles_data import gone_roles
from chantier.store import READ_ONLY

DEFAULT_TEXT = (
    'no agent or model is named "default": to take the value back, choose "inherited" '
    "(the key is removed from the file)"
)
LISTED = ("model", "escalation")  # the keys whose value may be a list
# the keys of the surface root's file
SURFACE_CHANGES = ("surface.slots", "surface.reservation", env.KEY)
SURFACE_ALONE = (
    "surface.slots, surface.reservation and environments are written in the surface root's "
    "file: save them alone, apart from the other changes"
)


@dataclass
class Edited:
    """What a write left: the view it then gives, and whether the file was written; the target file
    as shown and whether it exists (the view's `file` is the project's even when the surface root's
    was the target)."""

    view: dict[str, Any]
    written: bool
    shown: str
    exists: bool


def _limit_one(one: dict[str, Any]) -> None:
    value = one.get("value")
    if isinstance(value, bool) or not (value is None or isinstance(value, (int, float, str))):
        raise ChantierError(
            f"'value' of {one['key']} is a whole number, or null to inherit", EXIT_USAGE
        )


def _field(value: object) -> bool:
    if isinstance(value, list):
        return all(isinstance(word, str) for word in value)
    return value is None or isinstance(value, (bool, int, float, str))


def _machines_shape(one: dict[str, Any]) -> None:
    """The `environments` list's shape; its values are for the file's own checks, so that the
    words are those of a file written by hand. An entry with nothing in it cannot be written."""
    value = one.get("value")
    if value is None:
        return
    if not isinstance(value, list) or not all(
        isinstance(e, dict) and all(_field(v) for v in e.values()) for e in value
    ):
        raise ChantierError(
            "'value' of environments is a list of {name, tags, slots, about, main}, or null",
            EXIT_USAGE,
        )
    empty = [i for i, entry in enumerate(value) if not env.cleaned(entry)]
    if empty:
        refused = ChantierError(env.EMPTY, EXIT_PRECONDITION)
        refused.rows = [{"row": i, "text": env.EMPTY} for i in empty]
        raise refused


def _value_shape(one: dict[str, Any]) -> None:
    value = one.get("value")
    if isinstance(value, list) and one["key"] in LISTED:
        if not value or not all(isinstance(v, str) and v for v in value):
            raise ChantierError(f"'value' of a {one['key']} list is one or more texts", EXIT_USAGE)
    elif value is not None and not isinstance(value, str):
        raise ChantierError(
            "'value' is a text (a model or an escalation: a list of texts too), or null to inherit",
            EXIT_USAGE,
        )


def _one(one: object) -> None:
    if not isinstance(one, dict):
        raise ChantierError("each change is {host, role, key, value} or {key, value}", EXIT_USAGE)
    if (
        "host" not in one
        and "role" not in one
        and one.get("key") in (*LIMIT_KEYS, *SURFACE_CHANGES)
    ):
        (_machines_shape if one["key"] == env.KEY else _limit_one)(one)
        return
    if one.get("host") not in HOSTS:
        raise ChantierError(f"'host' is one of {', '.join(HOSTS)}", EXIT_USAGE)
    if "role" not in one and one.get("key") == "fallback":
        raise ChantierError(config.FALLBACK_GONE.format(host=one["host"]), EXIT_PRECONDITION)
    if one.get("key") not in KEYS:
        raise ChantierError(f"'key' is one of {', '.join(KEYS)}", EXIT_USAGE)
    if not isinstance(one.get("role"), str) or not one["role"]:
        raise ChantierError("'role' is the role's name", EXIT_USAGE)
    if one["role"] in (gone := gone_roles()):
        raise ChantierError(
            f'role "{one["role"]}" is gone: set its models under "{gone[one["role"]]}"',
            EXIT_PRECONDITION,
        )
    _value_shape(one)


def _shape(changes: object) -> list[dict[str, Any]]:
    """The changes' shape: a list of `{host, role, key, value}` or, for a limit, `{key, value}` (a
    400 otherwise); a value or a list entry named `default`, or a change of a host's `fallback`,
    is refused (409), as is a role that is gone (renamed), named with its new name."""
    if not isinstance(changes, list) or not changes:
        raise ChantierError(
            "'changes' is a list of {host, role, key, value} or {key, value}", EXIT_USAGE
        )
    for one in changes:
        _one(one)
    if any(one.get("key") in SURFACE_CHANGES for one in changes) and not all(
        one.get("key") in SURFACE_CHANGES for one in changes
    ):
        raise ChantierError(SURFACE_ALONE, EXIT_USAGE)
    values = [v for one in changes for v in _entries(one.get("value"))]
    if "default" in values:
        raise ChantierError(DEFAULT_TEXT, EXIT_PRECONDITION)
    return changes


def _entries(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def _key_line(tree: Node, path: tuple[str, ...]) -> int:
    """The line of the last key of `path` the tree holds."""
    node, line = tree, 1
    for step in path:
        if node.kind != "map" or step not in node.value:
            break
        line, node = node.value[step]
    return line


def _met_twice(tree: Node, shown: str, one: dict[str, Any]) -> list[str]:
    """The refusal of a list the write sets that holds a `newest-` entry and the model it resolves
    to: read from a file, the later of the two is only ignored."""
    held: list[dict[str, Any]] = []
    for name in _entries(one["value"]):
        found = models.resolve(one["host"], name)[0]
        if not found:
            continue
        entry = lists.entry(found)
        twin = lists.same_model(one["host"], held, entry)
        if twin and lists.newest_meets_pinned(twin, entry):
            line = _key_line(tree, ("hosts", one["host"], "roles", one["role"], one["key"]))
            why = TWICE.format(role=one["role"], key=one["key"], ident=entry["id"])
            return [f"{shown}:{line}: {why}"]
        held.append(entry)
    return []


def _candidate(
    repo: Repo,
    target: Target,
    text: str,
    wanted: list[dict[str, Any]],
    shipped: tuple[dict[str, list[str]], Node | None],
) -> tuple[list[layers.Layer], list[str], list[str]]:
    """The layers as they would be with the new text (judged as the target's layer), the problems
    of that text and of the merge (a start refused on a host is the user's configuration: it
    blocks nothing, but an effort the write sets on a host that cannot apply one does), and the
    problems of the other files, which the write neither causes nor blocks on (`shipped`: the
    roles by host and the shipped defaults)."""
    roles_by_host, defaults = shipped
    tree, problems = layers.read_text(text, target.shown, target.label, roles_by_host)
    others, found = layers.read_user(repo, roles_by_host)
    user = [layer for layer in others if layer.label != target.label]
    if tree is not None:
        user.append(layers.Layer(target.label, target.path, target.shown, tree))
    user.sort(key=lambda layer: LABELS.index(layer.label))
    if tree is not None:
        set_here = [c for c in wanted if c.get("value") is not None and "host" in c]
        for host in HOSTS:
            judged = layers.judge(user, host, roles_by_host, defaults, tolerate=True)
            found_here = [
                judged.refusals.get(f"{c['role']}/effort")
                for c in set_here
                if c["host"] == host and c["key"] == "effort"
            ]
            problems += [p for p in [*judged.problems, *found_here] if p and p not in problems]
        for one in set_here:
            if one["key"] in LISTED:
                problems += _met_twice(tree, target.shown, one)
    elsewhere = [p for p in found if not p.startswith(f"{target.shown}:")]
    return user, problems, elsewhere


def _refuse_broken(old: bytes | None, target: Target, wanted: list[dict[str, Any]]) -> None:
    """A list the file holds and the checks refuse is never written over: what it describes would
    be lost."""
    if any("host" not in c and c["key"] == env.KEY for c in wanted):
        problems = env.listed(edit_text.decoded(old), target.shown)[1]
        if problems:
            raise ChantierError("\n".join(problems), EXIT_PRECONDITION)


def _refusal(text: str, target: Target, problems: list[str]) -> ChantierError:
    """The candidate's problems, those of an `environments` entry also by its place (`rows`)."""
    refused = ChantierError("\n".join(problems), EXIT_PRECONDITION)
    refused.rows = env.rows(text, target.shown, problems)
    return refused


def _refuse_early(target: Target | None) -> Target:
    if target is None:
        raise ChantierError(READ_ONLY, EXIT_PRECONDITION)
    if target.both:
        raise ChantierError(target.both, EXIT_PRECONDITION)
    return target


def _write(repo: Repo, target: Target, data: bytes) -> None:
    """The surface's file through the store; the code repository's root file, outside the store,
    directly."""
    if target.label == PROJECT_LABEL:
        repo.store.write_config(data)
    else:
        write_bytes(target.path, data)


def _edit(
    repo: Repo,
    target: Target,
    wanted: list[dict[str, Any]],
    base: tuple[bool, str | None],
    dry_run: bool,
) -> Edited:
    """Check and write, under the store's lock (`base`: whether to compare the file's hash, and
    the hash read). Refuses, writing nothing, with the problem lines. A removal of keys the file
    does not hold writes nothing, the file not created (`written` false)."""
    roles_by_host = _by_host()
    defaults, _ = layers.read_defaults(edit._defaults_path(), roles_by_host)
    with changes_lock(repo):
        old = edit._read_bytes(target.path)
        check, sha = base
        if check and edit._sha(old) != (sha.lower() if sha else None):
            raise ChantierError(
                f"{target.shown} changed since you read it: reload it", EXIT_CONFLICT
            )
        edit_text.check_utf8(old, target.shown)
        if not any(c["value"] is not None or edit_text.holds(old, c) for c in wanted):
            user, found = layers.read_user(repo, roles_by_host)
            view = edit._view(repo, user, defaults, found, (target, old))
            return Edited(view, False, target.shown, old is not None)
        _refuse_broken(old, target, wanted)
        text = edit_text.new_text(old, target.shown, wanted)
        shipped = (roles_by_host, defaults)
        user, problems, elsewhere = _candidate(repo, target, text, wanted, shipped)
        if problems:
            raise _refusal(text, target, problems)
        data = old
        if not dry_run:
            data = edit_text.file_bytes(text, old)
            _write(repo, target, data)
    view = edit._view(repo, user, defaults, elsewhere, (target, data))
    if dry_run and target.label == SURFACE_LABEL:  # the file's list is read from disk
        view["surface"]["environments"] = edit_views.machines_view(
            env.listed(text, target.shown)[0]
        )
    return Edited(view, not dry_run, target.shown, data is not None)


def edit_surface_file(
    repo: Repo, changes: object, base_sha256: str | None, dry_run: bool
) -> dict[str, Any]:
    """Set (a text, or a model list) or remove (None) each role's `agent`, `model`, `escalation`
    or `effort` for a host, or a limit (`LIMIT_KEYS`: a whole number), in the surface's project
    file (a surface key, `SURFACE_CHANGES`, the whole `environments` list among them, in the
    surface root's file instead, by itself), and
    return the view it then gives. Refuses, writing nothing, with a reason: no surface,
    a file changed since read, both file names, a value the checks refuse (the problem lines, the
    file, the new text's line numbers). With `dry_run` it writes nothing."""
    wanted = _shape(changes)
    surface = wanted[0]["key"] in SURFACE_CHANGES
    target = _refuse_early(edit.surface_target(repo) if surface else edit._writable(repo))
    if surface and target.label != SURFACE_LABEL:
        raise ChantierError(READ_ONLY, EXIT_PRECONDITION)
    if not dry_run:
        repo.check_publish([], config=True)
    return _edit(repo, target, wanted, (True, base_sha256), dry_run).view


def edit_file(repo: Repo, changes: object, target: Target | None) -> Edited:
    """`models set`'s write, in the target its caller names, checked as the board's save is (for
    either surface file, the planning sync must run: the store's refusal); no stale check, no
    journal line."""
    wanted = _shape(changes)
    target = _refuse_early(target)
    if target.label in (PROJECT_LABEL, SURFACE_LABEL):
        repo.check_publish([], config=True)
    return _edit(repo, target, wanted, (False, None), False)
