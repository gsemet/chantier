"""The API's ops: each of today's routes as `<area>.<verb>`, with checked arguments and a
`Result` (an HTTP status, the route's JSON answer as `data`). The handlers read and write through
the same functions the routes do (`reads`, `write_api`, `config_api`, `plansync_api`)."""

from __future__ import annotations

import os
from collections.abc import Callable
from http import HTTPStatus
from typing import Any

from pydantic import BaseModel, ValidationError

from chantier.board import (
    batch_times,
    config_api,
    dashboard_page,
    files,
    griller,
    history_page,
    journal,
    overview,
    plansync_api,
    prs,
    reads,
    write_api,
)
from chantier.board.api import protocol
from chantier.board.api.result import Result as Result  # noqa: PLC0414 - kept for the callers
from chantier.board.api.result import fail as fail  # noqa: PLC0414
from chantier.board.context import Context
from chantier.board.projects import Project
from chantier.board.reply import Reply
from chantier.core import clock, environments, newer_data
from chantier.core.errors import ChantierError
from chantier.core.files import inside, rel_in
from chantier.playbook import edit

NOT_FOUND = "not found"
COMMAND_RUNS = "refused: a client's command runs on this board; try again when it ends"
BINARY = "binary: read it over HTTP"
READ_ONLY = "refused: the read-only key acts on nothing: use the private link"
# What the public read-only key may call: every other op, today's and any added later, needs the
# private key.
READ_OPS = frozenset(
    {
        "board.get",
        "project.state",
        "project.tree",
        "project.file",
        "costs.get",
        "prs.get",
        "dashboard.get",
        "batch.times",
        "journal.get",
        "config.get",
    }
)
# What a board that met data from a newer chantier still does: the reads, the Griller's reading,
# stop and end, the seats, the costs read again, the planning sync's sync and the stop of the
# server.
# Every other op, one added later included, is refused until the board is restarted.
NEWER_OPS = READ_OPS | {
    "history.get",
    "griller.get",
    "griller.stop",
    "griller.end",
    "seats.register",
    "costs.recompute",
    "plansync.sync",
    "board.stop",
}
NEWER_REFUSED = (
    "refused: data written by a newer chantier; this board ({running}) is read-only until it is "
    "restarted on the newer build (chantier board --restart)"
)
NEWER_REFUSED_RUN = (
    "refused: data written by a newer chantier; this board ({running}) is read-only: restart it "
    "on the server's machine (chantier board --restart there)"
)


Handler = Callable[[Context, Any], Result]


def _of(status: int, data: dict[str, Any]) -> Result:
    """A route's JSON answer as a result: a refusal's `error` is the frame's."""
    failed = status >= HTTPStatus.BAD_REQUEST and "error" in data
    return Result(status, data, str(data["error"]) if failed else None)


def _project(ctx: Context, a: Any) -> Project | None:
    return reads.found(ctx, a.project)


def _on_project(read: Callable[[Context, Project, Any], Result]) -> Handler:
    def run(ctx: Context, a: Any) -> Result:
        project = _project(ctx, a)
        return fail(404, NOT_FOUND) if project is None else read(ctx, project, a)

    return run


def _board(ctx: Context, a: Any) -> Result:
    return Result(200, overview.board_data(ctx))


def _state(ctx: Context, project: Project, a: Any) -> Result:
    data, rev = reads.state_data(ctx, project)
    return Result(200, {"changed": False, "rev": rev} if a.rev == rev else data)


def _tree(ctx: Context, project: Project, a: Any) -> Result:
    found = files.tree(project.repo.store, project.repo.changes.resolve(), a.path)
    if isinstance(found, Reply):
        return fail(404, NOT_FOUND)
    return Result(200, {"path": a.path, "files": found, "now": clock.now()})


def _file(ctx: Context, project: Project, a: Any, public: bool = False) -> Result:
    root = project.repo.changes.resolve()
    target = inside(root, a.path)
    store = project.repo.store
    if target is None or not store.is_file(rel_in(store.root, target)):
        return fail(404, NOT_FOUND)
    if files.kind_of(target.name) != "text":
        return fail(415, BINARY)
    reply = files.read(store, root, a.path, public=public)
    if reply.status != HTTPStatus.OK:
        return fail(404, NOT_FOUND)
    data = {
        "text": reply.body.decode("utf-8"),
        "cut": "X-Chantier-Cut" in reply.headers,
        "sha256": reply.headers.get(files.SHA_HEADER),
    }
    return Result(200, data)


def _public_file(ctx: Context, project: Project, a: Any) -> Result:
    """`project.file` for the read-only key."""
    return _file(ctx, project, a, public=True)


def _costs(ctx: Context, project: Project, a: Any) -> Result:
    return Result(200, reads.costs_data(ctx, project))


def _recompute(ctx: Context, project: Project, a: Any) -> Result:
    ctx.live(project).start()
    return Result(202, {"computing": True, "now": clock.now()})


def _prs(ctx: Context, project: Project, a: Any) -> Result:
    data, _ = reads.state_of(ctx, project, ask=False)
    return Result(200, prs.answer(ctx.reads, project.id, data, project.repo, a.batch))


def _dashboard(ctx: Context, a: Any) -> Result:
    """The Dashboard's figures; `*` asks for every project of the surface at once, summed per
    batch number. Nothing is written and the forge is not read."""
    if a.project == history_page.ALL:
        ctx.projects.refresh()
        histories = {
            p.id: reads.state_of(ctx, p, ask=False)[0]["history"] for p in ctx.projects.all()
        }
        return Result(200, {**dashboard_page.answer_all(histories, a.range), "now": clock.now()})
    project = _project(ctx, a)
    if project is None:
        return fail(404, NOT_FOUND)
    data, _ = reads.state_of(ctx, project, ask=False)
    return Result(200, {**dashboard_page.answer(data["history"], a.range), "now": clock.now()})


def _batch_times(ctx: Context, project: Project, a: Any) -> Result:
    """A closed batch's CRs' times and where each came from; 404 for an unknown or running batch."""
    found = batch_times.answer(ctx, project, a.batch)
    return fail(404, NOT_FOUND) if found is None else Result(200, found)


def _history(ctx: Context, a: Any) -> Result:
    """The History page's answer; `*` asks for every project of the surface at once."""
    if a.project == history_page.ALL:
        ctx.projects.refresh()
        return Result(200, history_page.answer(ctx, ctx.projects.all(), a.period, a.date, a.tz))
    project = _project(ctx, a)
    if project is None:
        return fail(404, NOT_FOUND)
    return Result(200, history_page.answer(ctx, project, a.period, a.date, a.tz))


def _seat(ctx: Context, a: Any) -> Result:
    if not ctx.seats.add(a.project or ctx.projects.home_id, a.session):
        return fail(404, NOT_FOUND)
    return Result(200, {"seats": ctx.seats.count(), "now": clock.now()})


def _journal(ctx: Context, project: Project, a: Any) -> Result:
    return Result(200, journal_data(project))


def journal_data(project: Project) -> dict[str, Any]:
    """The board's own journal since the last rescan."""
    entries = journal.since_rescan(project.repo.store, project.repo.changes)
    return {"entries": entries, "count": len(entries), "now": clock.now()}


def _config(ctx: Context, project: Project, a: Any) -> Result:
    return Result(200, edit.config_view(project.repo))


def _writes(op: write_api.Op, command: str) -> Handler:
    def run(ctx: Context, a: Any) -> Result:
        project = _project(ctx, a)
        if project is None:
            return fail(404, NOT_FOUND)
        data = a.model_dump(exclude_unset=True, exclude_none=True, exclude={"project"})
        turn = ctx.griller.running() if ctx.griller else None
        busy = (turn["project"], turn["item"]) if turn and turn["project"] == project.id else None
        body, status = write_api.execute(project, op, command, data, busy)
        ctx.settle(project)  # the write's files are read now: the next read shows them
        return _of(status, body)

    return run


def _griller_get(ctx: Context, project: Project, a: Any) -> Result:
    return Result(200, {**ctx.griller.get(project, a.item), "now": clock.now()})


def _griller(act: Callable[[Context, Project, Any], Result]) -> Handler:
    def run(ctx: Context, project: Project, a: Any) -> Result:
        try:
            return act(ctx, project, a)
        except griller.Refused as e:
            return fail(e.status, e.text)

    return _on_project(run)


def _griller_send(ctx: Context, project: Project, a: Any) -> Result:
    turn = ctx.griller.send(project, a.item, a.text, a.sender)
    return Result(202, {"turn": turn.value(), "now": clock.now()})


def _griller_stop(ctx: Context, project: Project, a: Any) -> Result:
    return Result(200, {"stopped": ctx.griller.stop(project.id, a.item), "now": clock.now()})


def _griller_end(ctx: Context, project: Project, a: Any) -> Result:
    ctx.griller.end(project.id, a.item)
    return Result(200, {"ended": True, "now": clock.now()})


def _environment(ctx: Context, project: Project, a: Any) -> Result:
    if a.remove:
        return Result(200, {"removed": environments.remove(project.repo, a.name)})
    if why := environments.name_reason(a.name):
        return fail(400, f"environment {a.name!r}: {why}")
    if not a.clone or not a.worktrees:
        return fail(400, "an environment names its clone and its worktrees folder")
    told = a.model_dump(exclude={"project", "remove"})
    environments.register(project.repo, environments.Environment(**told))
    return Result(200, {"registered": a.name})


def _cli_run(ctx: Context, a: Any) -> Result:
    from chantier.board import cli_run  # noqa: PLC0415 - it imports this module

    return cli_run.run(ctx, a)


def _sync(ctx: Context, a: Any) -> Result:
    body, status = plansync_api.sync_data(ctx)
    return _of(status, body)


def _board_stop(ctx: Context, a: Any) -> Result:
    """The board's clean stop (Ctrl-C's path: the `finally` of `serve` runs, the planning sync's
    last
    cycle included), refused while a client's command runs, so none is cut."""
    if ctx.runs.running():
        return fail(409, COMMAND_RUNS)
    ctx.stop()
    return Result(200, {"stopping": True, "pid": os.getpid()})


HANDLERS: dict[str, Handler] = {
    "board.get": _board,
    "project.state": _on_project(_state),
    "project.tree": _on_project(_tree),
    "project.file": _on_project(_file),
    "costs.get": _on_project(_costs),
    "costs.recompute": _on_project(_recompute),
    "prs.get": _on_project(_prs),
    "dashboard.get": _dashboard,
    "history.get": _history,
    "batch.times": _on_project(_batch_times),
    "seats.register": _seat,
    "environments.register": _on_project(_environment),
    "journal.get": _on_project(_journal),
    "config.get": _on_project(_config),
    "config.put": _writes(*config_api.WRITE),
    "plansync.sync": _sync,
    "board.stop": _board_stop,
    "cli.run": _cli_run,
    "griller.get": _griller(_griller_get),
    "griller.send": _griller(_griller_send),
    "griller.stop": _griller(_griller_stop),
    "griller.end": _griller(_griller_end),
    **{name: _writes(op, command) for name, (op, command) in write_api.WRITES.items()},
}


def problem(e: ValidationError) -> str:
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"])
    return f"{where!r}: {first['msg']}" if where else str(first["msg"])


def checked(model: type[BaseModel], args: Any) -> BaseModel | str:
    """The arguments as their model, or the text of the first thing wrong with them."""
    if not isinstance(args, dict):
        return "the arguments are a JSON object"
    try:
        return model.model_validate(args)
    except ValidationError as e:
        return problem(e)


def deny(access: str, name: str, allowed: frozenset[str]) -> Result | None:
    """The 403 of the read-only key for a name (an op, a topic) outside its allow-list."""
    return fail(403, READ_ONLY) if access != "write" and name not in allowed else None


def newer_refusal(name: str) -> Result | None:
    """The 409 of an op that writes, once the board met data from a newer chantier."""
    found = newer_data.found()
    if found is None or name in NEWER_OPS or name not in HANDLERS:
        return None
    line = NEWER_REFUSED_RUN if name == "cli.run" else NEWER_REFUSED
    return fail(409, line.format(running=found["running"]))


def call(ctx: Context, name: str, args: Any, access: str = "write") -> Result:
    """One op: 403 for the read-only key outside `READ_OPS` (before anything else is looked at),
    409 for a write of a board that met newer data (`NEWER_OPS`), 404 for an unknown one, 400
    naming the argument that is missing, extra or mistyped, 500 when the record could not be
    read."""
    refused = deny(access, name, READ_OPS) or newer_refusal(name)
    if refused is not None:
        return refused
    model, handler = protocol.OP_ARGS.get(name), HANDLERS.get(name)
    if access != "write" and name == "project.file":
        handler = _on_project(_public_file)
    if model is None or handler is None:
        return fail(404, f"unknown op {name!r}")
    a = checked(model, args)
    if isinstance(a, str):
        return fail(400, a)
    try:
        found = handler(ctx, a)
    except (OSError, ValueError, KeyError, ChantierError):
        return fail(500, reads.UNREADABLE)
    if access != "write" and name == "board.get" and found.data is not None:
        found.data = reads.for_read_key(ctx, found.data)  # never the private key in a link
    return found
