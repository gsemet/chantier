"""The `watch` command's handler: its arguments checked, then the watcher (`watch.py`) run, or
the pull path (`watch --once --after SEQ`); with `--no-seat`, the seatless watcher."""

from __future__ import annotations

import argparse
import sys
import time

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.repo import Repo
from chantier.forge import times as forge_times
from chantier.forge.watch import EVENTS, Watch
from chantier.forge.watch_lines import Ended
from chantier.forge.watch_reads import Rules, checked, once
from chantier.forge.watch_seatless import SeatlessWatch
from chantier.plugin_files import read_wake_rules


def watch(args: argparse.Namespace) -> list[str] | tuple[list[str], int]:
    repo = Repo.find()
    last = checked(repo, args)
    if args.once:
        return once(repo, args.after, args.audience or [])
    rules = read_wake_rules(repo)
    if rules["events_problems"]:
        raise ChantierError(
            f"watch: {rules['events_problems'][0]}: fix it, then start the watcher again",
            EXIT_PRECONDITION,
        )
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
