"""`chantier rules` and `chantier playbook`."""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from chantier.core.batch import read_batch, resolve_batch
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo
from chantier.lifecycle.stages import specifying_markers
from chantier.playbook import context
from chantier.playbook.choice import read_offered
from chantier.playbook.lines import (
    View,
    escalate_line,
    events_line,
    limits_line,
    long_gate_lines,
    playbook_lines,
    timing_lines,
    timing_warnings,
)
from chantier.playbook.long_gate import load_long_gate
from chantier.plugin_files import (
    INSTRUCTIONS,
    chief_prompt_lines,
    config_warnings,
    detect_host,
    plugin_roles,
    project_instructions,
    read_limits,
    read_playbook,
    read_timing,
    read_wake_rules,
    recorded_timing,
    surface_instructions,
    user_files,
)
from chantier.plugin_lists import read_starts
from chantier.plugin_sessions import session_roles

MD_LINK = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)]*)?\)|^\[[^\]]+\]:\s*(\S+\.md)\s*$", re.M)


def _candidates(path: Path, root: Path, target: str, seen: list[Path]) -> Iterator[Path]:
    """The files a link may name, the first one that is in the project and not seen yet."""
    for raw in (path.parent / target, root / target):
        try:
            candidate = raw.resolve()
        except OSError:
            continue
        if candidate.is_file() and candidate.is_relative_to(root) and candidate not in seen:
            yield candidate


def linked(path: Path, root: Path, seen: list[Path], depth: int) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    for m in MD_LINK.finditer(text):
        target = m.group(1) or m.group(2)
        if target.startswith(("http://", "https://", "/")) or ".." in target.split("/"):
            continue
        found = next((c for c in _candidates(path, root, target, seen) if c), None)
        if found:
            seen.append(found)
            if depth > 1:
                linked(found, root, seen, depth - 1)


def _live_lines(
    repo: Repo,
    host: str,
    timing: dict[str, Any] | None,
    made: dict[str, Any] | None,
    in_batch: bool,
) -> list[str]:
    """The lines read live at each call, a batch's too (never frozen with it): the long gate's
    commands, the timing, the limits, the Drivers' context limits with their warnings (for the
    playbook `made`) and the watcher's wake rules."""
    gate = load_long_gate(repo)
    lines = (
        long_gate_lines(gate.commands, gate.ignored)
        if not gate.problems
        else [f"long gate: not readable: {gate.problems[0]}"]
    )
    lines += timing_lines(timing, host) + timing_warnings(timing, host) + config_warnings(repo)
    limits, last = read_limits(repo)
    lines.append(
        limits_line(limits, specifying_markers(repo))
        if not in_batch or not last
        else f"limits: not readable: {last[0]}"
    )
    if in_batch and last:
        lines.append(f"context: not readable: {last[0]}")
    else:
        lines += context.summary_lines(limits, host) + context.context_warnings(limits, host, made)
    wake = read_wake_rules(repo)
    lines.append(
        events_line(wake)
        if not wake["events_problems"]
        else f"events: not readable: {wake['events_problems'][0]}"
    )
    return lines


def playbook(args: argparse.Namespace) -> tuple[list[str], int]:
    """The project's playbook: which agent and models each role of the plugin runs, and the model
    and effort of each session role. The models, the escalations and the effort are read from
    `chantier.yaml` now, as a start reads them; with `--batch`, the agents, skills and tools are
    those the batch opened with. The long gate, the limits and the events are read live in both.
    With `--context`, the Drivers' context limits alone (`context.list_lines`)."""
    repo = Repo.find()
    if args.batch:
        d = read_batch(repo, resolve_batch(repo, args.batch))
        made, host, timing = d.playbook, d.host, recorded_timing(d)
        label = d.id or args.batch
        offered = read_offered(host, args.offered, args.provider)
        starts, lost = read_starts(repo, host, d)
    else:
        host = detect_host(args.host)
        offered = read_offered(host, args.offered, args.provider)
        made, problems = read_playbook(repo, host)
        timing, more = read_timing(repo, host)
        starts, extra = read_starts(repo, host)
        _, last = read_limits(repo)
        problems += [p for p in dict.fromkeys([*more, *extra, *last]) if p not in problems]
        label, lost = None, []
        if problems:
            return [
                f"playbook: the configuration ({', '.join(user_files(repo)) or 'no user file'}) "
                f"is not valid ({len(problems)} problems)",
                *problems,
            ], EXIT_PRECONDITION
    if getattr(args, "context", False):
        return _context_list(repo, host, made)
    view = View(starts, offered, lost[0] if lost else None)
    lines = playbook_lines(made, host, (plugin_roles(host), session_roles(host)), label, view)
    lines += _live_lines(repo, host, timing, made, bool(args.batch))
    # first lines to copy as printed: the Chief of Staff's all, the Foreman's (in a batch) only
    # those of the agents whose description says the Foreman starts them
    started_by = "Foreman" if args.batch else None
    lines += chief_prompt_lines(host, repo.root.as_posix(), started_by, starts)
    lines.append(escalate_line(view))
    return lines, 0


def _context_list(repo: Repo, host: str, made: dict[str, Any] | None) -> tuple[list[str], int]:
    """`playbook --context`: the Drivers' context limits read live, or the problems that stop
    their reading."""
    limits, problems = read_limits(repo)
    if problems:
        return [
            f"playbook: the configuration ({', '.join(user_files(repo)) or 'no user file'}) "
            f"is not valid ({len(problems)} problems)",
            *problems,
        ], EXIT_PRECONDITION
    return context.list_lines(limits, host, made), 0


def rules(args: argparse.Namespace) -> list[str]:
    """The project's rules: its instruction file and the local Markdown files it links, two
    levels deep. Every role reads them before its own card; they rank above it."""
    repo = Repo.find()
    return rules_of(repo, surface_instructions(repo))


def rules_of(repo: Repo, outer: Path | None) -> list[str]:
    """`rules` for `repo`, `outer` the surface's instructions file (none in-project; on a
    Driver's machine, the copy the CR's files hold)."""
    found = project_instructions(repo)
    if not found and not outer:
        raise ChantierError(f"no {', '.join(INSTRUCTIONS)} in {repo.session_root}: ask your parent")

    def listed(first: Path | None, root: Path) -> list[str]:
        if not first:
            return []
        seen = [first.resolve()]
        linked(first.resolve(), root.resolve(), seen, 2)
        return [
            f"{p.as_posix()} ({sum(1 for _ in p.open(encoding='utf-8', errors='replace'))} lines)"
            for p in seen
        ]

    if not repo.external and not outer:
        return [*listed(found, repo.root), *config_warnings(repo)]
    beside = repo.surface_root if repo.external else (outer or repo.root).parent
    return [
        "project:",
        *listed(found, repo.root),
        "surface:",
        *listed(outer, beside),
        *config_warnings(repo),
    ]
