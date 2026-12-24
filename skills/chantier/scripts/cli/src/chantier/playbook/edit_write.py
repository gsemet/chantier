"""The change of a role's `agent`, `model` or `escalation` (a text, or a model list), or of a limit,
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
from chantier.playbook import config, edit, edit_text, layers
from chantier.playbook.edit import KEYS, LABELS, PROJECT_LABEL, SURFACE_LABEL, Target
from chantier.playbook.limits_check import LIMIT_KEYS
from chantier.playbook.yaml_subset import Node
from chantier.plugin_files import HOSTS, _by_host
from chantier.roles_data import gone_roles
from chantier.store import READ_ONLY

DEFAULT_TEXT = (
    'no agent or model is named "default": to take the value back, choose "inherited" '
    "(the key is removed from the file)"
)
LISTED = ("model", "escalation")  # the keys whose value may be a list
SURFACE_CHANGES = ("surface.slots", "surface.reservation")  # the keys of the surface group
SURFACE_ALONE = (
    "surface.slots and surface.reservation are written in the surface root's file: "
    "save them alone, apart from the other changes"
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
        _limit_one(one)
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


def _candidate(
    repo: Repo,
    target: Target,
    text: str,
    roles_by_host: dict[str, list[str]],
    defaults: Node | None,
) -> tuple[list[layers.Layer], list[str], list[str]]:
    """The layers as they would be with the new text (judged as the target's layer), the problems
    of that text and of the merge (a start refused on a host is the user's configuration: it
    blocks nothing), and the problems of the other files, which the write neither causes nor
    blocks on."""
    tree, problems = layers.read_text(text, target.shown, target.label, roles_by_host)
    others, found = layers.read_user(repo, roles_by_host)
    user = [layer for layer in others if layer.label != target.label]
    if tree is not None:
        user.append(layers.Layer(target.label, target.path, target.shown, tree))
    user.sort(key=lambda layer: LABELS.index(layer.label))
    if tree is not None:
        for host in HOSTS:
            judged = layers.judge(user, host, roles_by_host, defaults, tolerate=True)
            problems += [p for p in judged.problems if p not in problems]
    elsewhere = [p for p in found if not p.startswith(f"{target.shown}:")]
    return user, problems, elsewhere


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
        if not any(c["value"] is not None or edit_text.holds(old, c) for c in wanted):
            user, found = layers.read_user(repo, roles_by_host)
            view = edit._view(repo, user, defaults, found, (target, old))
            return Edited(view, False, target.shown, old is not None)
        text = edit_text.new_text(old, target.shown, wanted)
        user, problems, elsewhere = _candidate(repo, target, text, roles_by_host, defaults)
        if problems:
            raise ChantierError("\n".join(problems), EXIT_PRECONDITION)
        data = old
        if not dry_run:
            data = edit_text.file_bytes(text, old)
            _write(repo, target, data)
    view = edit._view(repo, user, defaults, elsewhere, (target, data))
    return Edited(view, not dry_run, target.shown, data is not None)


def edit_surface_file(
    repo: Repo, changes: object, base_sha256: str | None, dry_run: bool
) -> dict[str, Any]:
    """Set (a text, or a model list) or remove (None) each role's `agent`, `model` or
    `escalation` for a host, or a limit (`LIMIT_KEYS`: a whole number), in the surface's project
    file (a surface key, `SURFACE_CHANGES`, in the surface root's file instead, by itself), and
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
