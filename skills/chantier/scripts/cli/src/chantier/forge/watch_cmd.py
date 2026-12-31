"""The `watch` command's handler: its arguments checked, then the watcher (`watch.py`) run, or
the pull path (`watch --once --after SEQ`); with `--no-seat`, the seatless watcher; with
`--surface`, the surface watch (`watch_surface.py`)."""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any

from chantier.core import surface
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.forge import times as forge_times
from chantier.forge.watch import EVENTS, Watch
from chantier.forge.watch_lines import Ended
from chantier.forge.watch_reads import Rules, checked, once
from chantier.forge.watch_seatless import SeatlessWatch
from chantier.forge.watch_surface import SurfaceWatch
from chantier.plugin_files import read_wake_rules

_FLAGS = {"after": "--after", "audience": "--for", "once": "--once", "no_seat": "--no-seat"}


def surface_watch(args: argparse.Namespace) -> tuple[list[str], int]:
    """The surface watch: the whole surface's, whatever `--project` says."""
    given = {n: getattr(args, n) for n in _FLAGS}
    mine = [n for n, v in given.items() if v is not None and v is not False and v != []]
    if mine:
        raise ChantierError(
            f"watch --surface takes no {_FLAGS[mine[0]]}",
            EXIT_USAGE,
        )
    home = surface.home(surface.root_of())
    rules = _wake_rules(surface.as_a_whole(home))
    return run(
        SurfaceWatch(
            home,
            rules=Rules(
                [], forge_times.wake_every_s(rules["seconds"]), rules["other"], args.stream
            ),
            start_board=args.start_board,
        )
    )


def _wake_rules(repo: Repo) -> dict[str, Any]:
    rules = read_wake_rules(repo)
    if rules["events_problems"]:
        raise ChantierError(
            f"watch: {rules['events_problems'][0]}: fix it, then start the watcher again",
            EXIT_PRECONDITION,
        )
    return rules


def watch(args: argparse.Namespace) -> list[str] | tuple[list[str], int]:
    if args.surface:
        return surface_watch(args)
    if args.start_board:
        raise ChantierError("watch: --start-board goes with --surface", EXIT_USAGE)
    repo = Repo.find()
    last = checked(repo, args)
    if args.once:
        return once(repo, args.after, args.audience or [])
    rules = _wake_rules(repo)
    kind = SeatlessWatch if args.no_seat else Watch
    return run(
        kind(
            repo,
            last if args.after is None else args.after,
            rules=Rules(
                args.audience or [],
                forge_times.wake_every_s(rules["seconds"]),
                rules["other"],
                args.stream,
            ),
        )
    )


def run(w: Watch) -> tuple[list[str], int]:
    """Start the watcher, print its start lines, poll until it ends: its last lines and code.
    With `--stream`, each block of events is printed in one write as it comes, and it polls on."""
    try:
        try:
            print("\n".join(w.start()), flush=True)
        except Ended as e:
            return [e.line], e.code
        while True:
            now = time.monotonic()
            reason = w.poll(now)
            if reason == EVENTS and w.stream:
                print("\n".join(w.tell(now)), flush=True)
            elif reason is not None:
                return w.lines(reason), w.code(reason)
            time.sleep(forge_times.poll_s())
    finally:
        w.close()
        sys.stdout.flush()
