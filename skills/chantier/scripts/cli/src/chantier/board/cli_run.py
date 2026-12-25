"""The `cli.run` op: one chantier command of a client logged in with `chantier login`, run as a
child process of this build in the served planning folder, on this machine. The server judges the
arguments itself (never trusting the client's), and gives back the command's output, its exit code
and its launch form. The command edits what it edits when run locally; the server adds nothing."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from typing import Any

from chantier import plugin_files
from chantier.board.api.result import Result, fail
from chantier.board.context import Context
from chantier.board.projects import Project
from chantier.board.reads import found
from chantier.core import environments, observation
from chantier.core import remote_wire as wire
from chantier.core.ids import normalize_cr
from chantier.core.repo import Repo

TIMEOUT_S = 600.0
NOT_FOUND = "not found"
NUL = "\x00"


def child_env(server: Mapping[str, str], client: Mapping[str, str]) -> dict[str, str]:
    """The child's environment: the server's without any name a client may send (a command never
    speaks for the session that started the server), then the client's, then the mark that tells
    the command it runs for a client."""
    mine = (*wire.FORWARDED_ENV, observation.ENVELOPE)
    kept = {k: v for k, v in server.items() if k not in mine}
    return {**kept, **client, wire.VIA_SERVER: "1"}


def _nul(a: Any) -> bool:
    texts = [*a.argv, *a.env, *a.env.values(), a.project or "", a.stdin or ""]
    return any(NUL in t for t in texts)


def judge(a: Any) -> tuple[str, str | None]:
    """The command's name and why its arguments are refused (a 400), or None."""
    from chantier.cli import Usage, _parser  # noqa: PLC0415 - the CLI imports every command

    if _nul(a):
        return "", "cli.run: a NUL character in the arguments"
    if outside := sorted(set(a.env) - set(wire.FORWARDED_ENV)):
        return "", f"cli.run: env {outside[0]} is not one a client may send"
    from chantier.near_misses import normalize  # noqa: PLC0415 - with the CLI above

    argv = normalize(list(a.argv))
    parser = _parser(quiet=True)
    try:
        args = parser.parse_args(argv)
    except Usage as e:
        return "", f"cli.run: {e}"
    cmd = str(args.cmd)
    stepped = cmd in wire.STEPPED and a.caller is not None and args.step is not None
    if cmd in wire.NEVER_REMOTE and not stepped:
        return cmd, f"cli.run: {cmd} does not run through the server"
    if opt := wire.holds_taken_over(argv, parser, cmd):
        return cmd, f'cli.run: argv holds {opt}: the server names the project from "project"'
    return cmd, None


def _heard(repo: Repo, a: Any) -> str:
    """Keep that a logged-in machine was heard; the line saying its clock differs, but for
    `status`, which says it itself."""
    from chantier.cli import _parser  # noqa: PLC0415 - the CLI imports every command
    from chantier.near_misses import normalize  # noqa: PLC0415 - with the CLI above

    args = _parser(quiet=True).parse_args(normalize(list(a.argv)))  # `judge` accepted them
    named = getattr(args, "cr", None) or getattr(args, "unit", None)
    cr = normalize_cr(named) if isinstance(named, str) else None
    cr = cr if cr and cr.startswith("CR-") else None
    line = environments.heard(repo, a.caller.environment, cr, a.caller.at)
    return f"{line}\n" if line and args.cmd != "status" else ""


def command(project: Project, argv: list[str]) -> list[str]:
    """The child's command line: this interpreter, the chantier package, this build's skill, and
    the project's folder when it is in an external surface."""
    option = ["--project", str(project.repo.project_folder)] if project.repo.external else []
    skill = str(plugin_files.skill_dir())
    return [
        sys.executable,
        "-m",
        "chantier",
        "--profile",
        "local",
        "--skill",
        skill,
        *option,
        *argv,
    ]


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", "replace").replace("\r\n", "\n")


def _given(out: str) -> tuple[str, dict[str, Any]]:
    """The output without the lines `observation.give` wrote, and what they hold."""
    kept: list[str] = []
    given: dict[str, Any] = {}
    for line in out.split("\n"):
        if line.startswith(observation.GIVEN):
            given.update(json.loads(line.removeprefix(observation.GIVEN)))
        else:
            kept.append(line)
    return "\n".join(kept), given


def run(ctx: Context, a: Any) -> Result:
    cmd, why = judge(a)
    if why is not None:
        return fail(400, why)
    project = found(ctx, a.project or ctx.projects.home_id)
    if project is None:
        return fail(404, NOT_FOUND)
    repo = project.repo
    env, stdin = child_env(os.environ, a.env), a.stdin or ""
    clock = ""
    if a.caller is not None:  # what the machine says goes on stdin, never the command line
        env[observation.ENVELOPE], stdin = "1", observation.envelope(a.caller, a.stdin)
        clock = _heard(repo, a)
    ctx.runs.begin()
    try:
        done = subprocess.run(
            command(project, a.argv),
            cwd=repo.surface_root if repo.external else repo.root,
            input=stdin.encode("utf-8"),
            capture_output=True,
            timeout=TIMEOUT_S,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return fail(504, f"cli.run: {cmd} ran past {TIMEOUT_S:g} s; stopped")
    finally:
        ctx.runs.end()
    ctx.settle(project)
    out, given = _text(done.stdout), dict[str, Any]()
    if a.caller is not None:
        out, given = _given(out)
    return Result(
        200,
        {
            **({"given": given} if given else {}),
            "code": done.returncode,
            "stdout": out,
            "stderr": _text(done.stderr) + clock,
            "version": ctx.version,
            "launch": plugin_files.cli_command(repo),
        },
    )
