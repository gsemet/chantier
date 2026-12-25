"""The board's Configuration routes: the view of the configuration and the change of a role's
`agent`, `model`, `escalation` or `effort`, or of the limits, in the planning
surface's project file. The reading, the checks and the writing are the CLI's (`playbook/edit.py`);
this module only routes to them and adds the journals' lines: the board's own, and, for each key
whose effective value changed, one `config@1` line in the forge journal (a signal the watcher and
`status` carry to the Chief of Staff). A `config@1` event its model refuses is set aside: the save
stays written and the reply's `error` says `skipped: <message>`. A save's reply carries the context
limits' warnings (`context_warnings`, never a refusal) in its `lines`."""

from __future__ import annotations

from typing import Any

from chantier.board import journal
from chantier.commands import surface_told
from chantier.core.errors import EXIT_USAGE, ChantierError
from chantier.core.files import rel_in
from chantier.core.records import read_batch_json
from chantier.core.repo import Repo
from chantier.forge import journal as forge_journal
from chantier.playbook import edit, edit_write
from chantier.playbook.edit_write import SURFACE_CHANGES
from chantier.playbook.limits_check import LIMIT_KEYS

APPLIES = "applies at the next batch"  # an agent
STARTS_APPLIES = "applies at the next start"  # a model, an escalation or an effort
CONTEXT_APPLIES = "applies from each Driver's next take"


def _applies(changes: list[dict[str, Any]]) -> list[str]:
    """When the roles' changes of a save apply; with both kinds, each line names its own."""
    keys = {c["key"] for c in changes if "role" in c}
    found = []
    if others := keys - {"agent"}:
        found.append(("effort" if others == {"effort"} else "model", STARTS_APPLIES))
    if "agent" in keys:
        found.append(("agent", APPLIES))
    return [f"{kind}: {line}" for kind, line in found] if len(found) > 1 else [f[1] for f in found]


def _names(machines: list[dict[str, Any]] | None) -> str | None:
    """The names of the machines, joined; None with none."""
    return ", ".join(m["name"] for m in machines) if machines else None


def _word(change: dict[str, Any], view: dict[str, Any]) -> str:
    """One change as the journal says it: `coder.model = gpt-6.1-terra (copilot)` (a list's
    entries joined by ", "), and where the code repository's file overrides it, `, overridden by
    <path>`."""
    if change["key"] == "environments":  # the names only
        return f"environments = {_names(view['surface']['environments']) or 'none'}"
    value = change["value"] if change["value"] is not None else "inherited"
    if isinstance(value, list):
        value = ", ".join(value)
    if change["key"] in SURFACE_CHANGES:
        return f"{change['key']} = {value}"
    if "host" not in change:
        held = view["limits"][change["key"]]
        overridden = f", overridden by {held['overridden_by']}" if held["overridden_by"] else ""
        return f"{change['key']} = {value}{overridden}"
    words = f"{change['role']}.{change['key']} = {value} ({change['host']})"
    row: dict[str, Any] = next(
        (r for r in view["hosts"][change["host"]]["roles"] if r["role"] == change["role"]), {}
    )
    if change["key"] in row.get("overridden_keys", []):
        words += f", overridden by {row['overridden_by']}"
    return words


def _open_batch(repo: Repo) -> tuple[str, int] | None:
    """The id and the recorded slots of the batch running or paused, None with none."""
    path = repo.batches / "batch.json"
    if not repo.store.is_file(rel_in(repo.store.root, path)):
        return None
    try:
        d = read_batch_json(repo.store, path)
    except (OSError, ValueError, ChantierError):
        return None
    return (d.id, d.slots) if d.status in ("running", "paused") else None


def _shown(value: Any) -> str:
    return "not set" if value is None else str(value)


def _limit_line(key: str, old: Any, new: Any, batch: tuple[str, int] | None) -> str:
    """What happens next for a limit that changed, role-free."""
    move = f"{_shown(old)} -> {_shown(new)}"
    if key == "environments":
        return f"environments changed ({_shown(new)}): from the next take"
    if key in SURFACE_CHANGES:
        return f"{key} {move}: from the next take"
    if key == "specifying.parallel":
        return f"specifying {move}: from the next start"
    if key.startswith("context."):
        return f"{key} {move}: {CONTEXT_APPLIES}"
    if batch:
        return f"slots {move}: {batch[0]} keeps {batch[1]} until an order slots"
    return f"slots {move}: from the next open"


def _printable(value: Any) -> Any:
    """A model's `{id, name}` is written as its `newest-` alias, else its id (its name without
    one), a text as it is."""
    if isinstance(value, dict):
        return value.get("alias") or value.get("id") or value.get("name")
    return value


def _held(view: dict[str, Any], change: dict[str, Any]) -> Any:
    """The effective value the view shows for a change's key (a role's `agent`, `model`,
    `escalation` or `effort`, or a limit), printable, a list of several joined by ", "; None when
    nothing applies."""
    if change["key"] == "environments":
        return view["surface"]["environments"]
    if change["key"] in SURFACE_CHANGES:
        return view["surface"][change["key"].partition(".")[2]]["effective"]
    if "host" not in change:
        return view["limits"][change["key"]]["effective"]
    row: dict[str, Any] = next(
        (r for r in view["hosts"][change["host"]]["roles"] if r["role"] == change["role"]), {}
    )
    held = row.get(change["key"]) or {}
    if held.get("list"):  # the whole list: a reorder moves it
        return ", ".join(str(_printable(m)) for m in held["list"])
    return _printable(held.get("effective"))


def _dotted(change: dict[str, Any]) -> str:
    if "host" not in change:
        return str(change["key"])
    return f"hosts.{change['host']}.roles.{change['role']}.{change['key']}"


def _config_changes(
    changes: list[dict[str, Any]], before: dict[str, Any], after: dict[str, Any]
) -> list[tuple[str, Any, Any]]:
    """The keys of the changes whose effective value moved: `(dotted key, old, new)`, in the
    order of the changes, one per key."""
    out: list[tuple[str, Any, Any]] = []
    for c in changes:
        key = _dotted(c)
        if any(o[0] == key for o in out):
            continue
        old, new = _held(before, c), _held(after, c)
        if old != new:  # a machine's slots move the key; the line holds names only
            if key == "environments":
                old, new = _names(old), _names(new)
            out.append((key, old, new))
    return out


def _event(key: str, old: Any, new: Any, batch: tuple[str, int] | None) -> dict[str, Any]:
    """The forge journal's `config@1` event of one key."""
    return {
        "type": "config@1",
        "key": key,
        "old": old,
        "new": new,
        "batch": batch[0] if batch else None,
    }


def _freed(repo: Repo, moved: list[tuple[str, Any, Any]]) -> list[str]:
    """A raised `surface.slots` frees slots: the reservations and the `surface-slot@1` line of
    each project entitled (`surface_told`), the save already written. A failure only warns."""
    for key, old, new in moved:
        if key == "surface.slots" and isinstance(old, int) and isinstance(new, int) and new > old:
            try:
                return surface_told.freed(repo, new - old, "board (surface.slots raised)", True)
            except (ChantierError, OSError, ValueError) as e:
                return [f"warning: the freed slots were not told: {e}"]
    return []


def _put(repo: Repo, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
    base, dry = data.get("base_sha256"), data.get("dry_run", False)
    if base is not None and not isinstance(base, str):
        raise ChantierError("'base_sha256' is a text, or null for a file not there yet", EXIT_USAGE)
    if not isinstance(dry, bool):
        raise ChantierError("'dry_run' is true or false", EXIT_USAGE)
    before = edit.config_view(repo)
    view = edit_write.edit_surface_file(repo, data.get("changes"), base, dry)
    body: dict[str, Any] = {
        "ok": True,
        "dry_run": dry,
        "lines": [],
        "journal": [],
        "view": view,
        "sha256": view["sha256"],
    }
    if not dry:
        surface = data["changes"][0]["key"] in SURFACE_CHANGES  # saved alone: its own file
        words = "; ".join(_word(c, view) for c in data["changes"])
        moved = _config_changes(data["changes"], before, view)
        batch = _open_batch(repo)
        accepted, refused = forge_journal.set_aside([_event(k, o, n, batch) for k, o, n in moved])
        forge_journal.append(repo, accepted, "board")
        if refused:
            body["error"] = forge_journal.skipped(refused)
        body["lines"] = [
            f"wrote {view['surface']['file'] if surface else view['file']}",
            *(
                _limit_line(k, o, n, batch)
                for k, o, n in moved
                if k in LIMIT_KEYS + SURFACE_CHANGES
            ),
            *_applies(data["changes"]),
            *view["context_warnings"],
        ]
        body["lines"] += _freed(repo, moved)
        body["journal"] = [journal.record(repo, "config", [], words)]
    return body, 200


WRITE = (_put, "board config")
