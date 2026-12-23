"""`chantier preflight`: the checks before a batch."""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

from chantier import __version__
from chantier.autosync.site import GUIDELINES
from chantier.commands.allow_samples import CAPABILITIES
from chantier.commands.declared_surface import surface_warning
from chantier.commands.permissions import SETTINGS_SHOWN, commands_not_allowed
from chantier.commands.plansync_line import entry as plansync_entry
from chantier.commands.plansync_line import line as plansync_line
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.files import read_text
from chantier.core.git import default_branch, git
from chantier.core.repo import Repo, SurfaceChoice
from chantier.core.surface_batches import other_batches
from chantier.plansync import lines
from chantier.plugin_files import (
    INSTRUCTIONS,
    agent_problems,
    detect_host,
    project_instructions,
    read_playbook,
    skill_dir,
    skill_version,
    surface_instructions,
    sync_command,
)


class _Report:
    """The lines of the report, and whether every check that can fail passed."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.ok = True

    def check(self, tag: str, passed: bool, good: str, bad: str, warn: bool = False) -> None:
        if not warn:
            self.ok &= passed
        state = "ok  " if passed else "warn" if warn else "FAIL"
        self.lines.append(f"{tag} {state} {good if passed else bad}")


def _check_host(r: _Report, host: str | None, direct: bool) -> None:
    entry = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "")
    if host == "t3code":
        r.check(
            "P1",
            bool(os.environ.get("T3CODE_THREAD_ID")),
            "host is a T3 Code thread",
            "host is T3 Code but T3CODE_THREAD_ID is empty: not a T3 Code session",
        )
    elif host == "copilot":
        r.check(
            "P1",
            bool(os.environ.get("COPILOT_AGENT_SESSION_ID")),
            "host is a Copilot agent session",
            "host is Copilot but COPILOT_AGENT_SESSION_ID is empty: not a Copilot agent session",
        )
    elif direct:  # the Chief of Staff steers: no session to start
        r.check(
            "P1",
            bool(entry),
            f"host is Claude Code ({entry})",
            "host is unknown (CLAUDE_CODE_ENTRYPOINT is empty), not a Claude Code, Copilot or "
            "T3 Code session",
        )
    else:
        r.check(
            "P1",
            entry == "claude-desktop",
            "host is Claude Desktop",
            f"host is {entry or 'unknown'} (CLAUDE_CODE_ENTRYPOINT), not claude-desktop, "
            "Copilot or T3 Code",
        )


def _open_project(r: _Report) -> Repo | None:
    try:
        return Repo.find(Path(os.getcwd()))
    except SurfaceChoice as e:  # a surface: the projects are listed, a command names one
        r.lines.append(
            f"P6 ok   a planning surface with projects {', '.join(e.names)}: pass --project <name>"
        )
    except ChantierError as e:
        r.check("P6", False, "", str(e))
    return None


def _check_agents(r: _Report, host: str | None) -> None:
    if not host:
        r.check("P4", False, "", "unknown host: no agents to check")
        return
    problems = agent_problems(host)
    r.check(
        "P4",
        not problems,
        f"the plugin's agents are at {__version__} on {host}",
        "; ".join(problems),
    )


def _check_tools(r: _Report, repo: Repo | None) -> None:
    missing = [t for t in ("uv", "git") if shutil.which(t) is None]
    sv = skill_version()
    sync = sync_command(repo) if os.name == "nt" else None
    tail = (
        f"; dev mode on Windows: $CHANTIER runs --no-sync; sync with {sync} only when no "
        "chantier process runs (the board, a gate): os error 32 otherwise"
        if sync
        else ""
    )
    r.check(
        "P5",
        not missing and sv == __version__,
        f"chantier {__version__}, uv and git found{tail}",
        f"{', '.join(missing) + ' missing' if missing else 'uv and git found'}; "
        f"CLI {__version__}, SKILL.md {sv}{tail}",
    )


def _check_checkout(r: _Report, repo: Repo) -> None:
    here = repo.session_checkout()
    top = here.top or Path(os.getcwd()).resolve()
    good = here.owner in ("project", "surface", "clone") and here.top is not None
    if not repo.external:
        ok = f"in the main checkout of {repo.root.name}"
        bad = f"session folder {top} is not the repository root {repo.root}"
    else:
        ok = (
            f"in the project's main checkout {repo.clone}; the plan is in the surface "
            f"{repo.surface_root}"
            if here.owner == "clone"
            else f"in the main checkout of the surface {repo.surface_root.name}"
        )
        bad = (
            f"session folder {top} is neither the surface's checkout {repo.surface_root} "
            f"nor the project's clone {repo.clone}: start the session in one of them"
        )
    r.check("P6", good and here.top == here.main.resolve(), ok, bad)
    r.check(
        "P7",
        not here.linked,
        "not a linked worktree",
        repo.linked_text(here, top),
    )
    if warned := surface_warning(repo, "preflight"):
        r.lines.append(f"P6 warn {warned}")


def _check_instructions(r: _Report, repo: Repo) -> None:
    found = project_instructions(repo)
    missing = repo.missing_clone()
    if missing:
        r.check("P8", False, "", missing)
    else:
        r.check(
            "P8",
            found is not None,
            f"project instructions: {found.name if found else ''}",
            f"no {', '.join(INSTRUCTIONS)}: ask the user how the project builds and tests",
        )


def _check_playbook(r: _Report, repo: Repo, host: str) -> None:
    made, problems = read_playbook(repo, host)
    r.check(
        "P12",
        not problems,
        f"{', '.join(made['files'])} valid: {len(made['roles'])} roles configured"
        if made
        else "no chantier.yaml: the plugin's agents and models",
        f"{problems[0] if problems else ''}"
        f"{f' (and {len(problems) - 1} more)' if len(problems) > 1 else ''}: "
        "run `$CHANTIER playbook`",
    )


def _check_surface(r: _Report, repo: Repo) -> None:
    here = git("branch", "--show-current", cwd=repo.surface_root, check=False)
    main = default_branch(repo.surface_root)
    r.check(
        "P11",
        not main or here == main,
        f"the surface is on its default branch ({here})",
        f"the surface is on {here or 'no branch'}, its default branch is {main}: it is "
        "always worked on its default branch",
        warn=True,
    )


_WHY = (
    "the host's auto-mode classifier judges each command at run time, and in a remote session "
    "(Remote Control) nobody may be there to answer its prompt: {cap} may stop at the first one"
)


def _wanted(args: argparse.Namespace) -> set[str]:
    """The capabilities the batch will use, from the words `open` takes."""
    wanted = {"batch"}
    if getattr(args, "mode", None) == "stack":
        wanted.add("stack")
    if getattr(args, "autonomous_releases", 0) > 0:
        wanted.add("release")
    if getattr(args, "grant_fixes", False):
        wanted.add("fixes")
    return wanted


def _check_allow(r: _Report, repo: Repo | None, wanted: set[str]) -> None:
    gaps, unreadable = commands_not_allowed(repo, wanted)
    note = f" (unreadable: {', '.join(unreadable)})" if unreadable else ""
    for cap, gap in gaps.items():
        label = CAPABILITIES[cap]
        r.check(
            "P10",
            not gap.missing and not gap.advice,
            f"{label}: the commands its agents run are allowed by your settings{note}",
            (
                f"{label}: {gap.missing} of {gap.total} commands its agents run are not allowed "
                f"by your settings ({SETTINGS_SHOWN}){note}: {'; '.join(gap.named)}"
                f"{'; denied: ' + '; '.join(gap.blocked) if gap.blocked else ''}; "
                f"{_WHY.format(cap=label)}; the rules are in "
                f'{skill_dir().as_posix()}/references/hosts/claude-code.md, "Allow rules"'
                if gap.missing
                else f"{label}: the commands its agents run are allowed by your settings{note}"
            )
            + gap.advice,
            warn=True,
        )
    # listening to issues is not a batch's: `issues on` checks it
    left = [label for cap, label in CAPABILITIES.items() if cap not in gaps and cap != "issues"]
    if left:  # on the last P10 line: the report stays within ten lines
        r.lines[-1] += (
            f"; not checked here: {', '.join(left)} (checked at the go when the batch uses them)"
        )


def _surface_rules(repo: Repo) -> str:
    """The text of the surface's own rules (its root `AGENTS.md`), empty when it has none."""
    rules = surface_instructions(repo)
    if rules is None:
        return ""
    try:
        return read_text(rules, errors="replace")
    except OSError:
        return ""


def _check_plansync(r: _Report, repo: Repo) -> None:
    """P13: the planning sync, external mode only, read-only. A planning sync that fails (`blocked`,
    `stopped`) fails the report, so no batch starts on it; `offline`, `conflict` and no planning
    sync
    warn; two more warn lines while the surface's rules still name its autosync tool or a hand
    pull or push."""
    if not repo.external:
        return
    entry = plansync_entry(repo)
    line = plansync_line(repo)
    kind = entry.get("state")
    r.check(
        "P13",
        kind in lines.LIVE_STATES,
        f"the planning sync runs: {line.removeprefix('planning sync: ')}",
        line,
        warn=kind not in lines.FAILING_STATES,
    )
    rules = _surface_rules(repo)
    if GUIDELINES in rules:
        r.check(
            "P13",
            False,
            "",
            "the surface's rules name its autosync tool: chantier's planning sync replaces it; "
            "remove the mention from the surface's AGENTS.md",
            warn=True,
        )
    if "git pull" in rules or "git push" in rules:
        r.check(
            "P13",
            False,
            "",
            "the surface's rules name a hand pull or push: chantier's planning sync pushes every "
            "commit of the surface while it runs, nobody pulls or pushes it by hand; remove it "
            "from the surface's AGENTS.md",
            warn=True,
        )


def _check_project(r: _Report, repo: Repo, host: str | None) -> None:
    _check_checkout(r, repo)
    _check_instructions(r, repo)
    if host:
        _check_playbook(r, repo, host)
    if repo.external:
        _check_surface(r, repo)
    _check_plansync(r, repo)
    if repo.external:
        r.lines.append(f"P14 ok   {other_batches(repo) or 'no other batch on this surface'}")


def preflight(args: argparse.Namespace) -> tuple[list[str], int]:
    r = _Report()
    direct = getattr(args, "direct", False)
    try:
        host = detect_host()
    except ChantierError:
        host = None
    _check_host(r, host, direct)
    repo = _open_project(r)
    _check_agents(r, host)
    _check_tools(r, repo)
    if repo:
        _check_project(r, repo, host)
    if host == "claude":
        _check_allow(r, repo, _wanted(args))
    own = "P3, P9" if direct else "P2, P3, P9"
    r.lines.append(f"{own} and 'not unattended' are the Chief of Staff's own checks")
    r.lines.append("preflight passed" if r.ok else "preflight FAILED: start nothing")
    return r.lines, 0 if r.ok else EXIT_PRECONDITION
