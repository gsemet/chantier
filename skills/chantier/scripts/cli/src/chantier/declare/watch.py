"""The parser of the `watch` command; the handler loads when it runs."""

from __future__ import annotations

import argparse

from chantier.commands.registry import NO_BATCH, Subparsers, add_command

HELP = (
    "wait in the background for the events of this project, subscribed to the Chantier Board "
    "(chantier board): the forge's (merges, CI red on a PR ready to merge), the board's writes "
    "(backlog, configuration) and the issue events an outside poller writes, with or without a "
    "batch; with no server running it starts one, detached, when the project's seat is this "
    "session's, else it ends and says why; every event is addressed (its audience: project, "
    "role:<name>, cr:<id>, session:<key> or user) and a watcher reads the lines for it: the "
    "project's, its own session's and each --for value; 20 s after the last new event for it "
    "that wakes, and no sooner than events.wake_every after its start or its last telling, it "
    "tells the events it gathered and ends, or with --stream prints them with a still watching "
    "line and runs on; it ends when the project's seat is another session's, and, while no batch "
    "runs and none is paused with an open PR, 2 h after the latest of its start, its last event "
    "that wakes and the last moment such a batch ran or was paused so; run by the session that "
    "the running or paused batch records as its Foreman, it is the Foreman's watcher: it reads "
    "only that batch's merge, red-CI, conflict and wait-met lines, starts no server (it ends at "
    "once when none runs), and never ends on the seat but when the batch records another "
    "Foreman or closes; the Site Manager's watcher also tells a stack overdue, once per CR "
    "and run (a stack batch's `take stack` due 30 minutes with no stack driver recorded), and a "
    "slot idle, once per episode and run (a slot free 20 minutes with a CR takeable, the "
    "surface not holding the project back), read from the batch's record and events; run by a "
    "session that holds, or held, a claim on an "
    "issue, it is that issue Griller's watcher: it reads only the comments addressed to it, "
    "starts no server, never ends on the seat nor after 2 h, and ends when its claim is gone "
    "or 24 h old; the server alone reads the forge, every 20 s while observed; "
    "--once --after SEQ prints the journal's lines for it past SEQ and exits; with "
    "--no-seat, an isolated Griller's seatless watcher (`help griller-offline`): it takes no "
    "seat, starts a server when none runs, and tells only the publication problems, the "
    "take-over of its server and its own end"
)


def _surface_flags(s: argparse.ArgumentParser) -> None:
    s.add_argument(
        "--surface",
        action="store_true",
        help="the Chief of Staff's watch of every project of the planning surface: blocks, "
        "questions, merges to make, batch ends, budgets exceeded and asks that need the user; it "
        "takes no seat; it wakes every 10 minutes while work is open and ends once none is "
        "(`help watcher`)",
    )
    s.add_argument(
        "--start-board",
        action="store_true",
        help="with --surface, when no Chantier Board runs, start one: only on the user's yes",
    )
    s.add_argument(
        "--await-batch",
        metavar="PROJECT",
        help="with --surface, after relaying a go to PROJECT: count work as open until its batch "
        "opens, 30 minutes at most; a watch of this session already running takes it up",
    )


def register(sub: Subparsers) -> None:
    """Declare this module's commands."""
    r = add_command(
        sub,
        "surface",
        "chantier.commands.surface_read:surface",
        "`surface read`: every project of the planning surface as the Board's All projects holds "
        "it (what waits for the user, running, queued, blocked, ended batches, each with its "
        "link and the Site Manager's seat), read from the recorded files; it ignores --project",
        NO_BATCH,
    )
    r.add_argument("action", choices=["read"])
    s = add_command(sub, "watch", "chantier.forge.watch_cmd:watch", HELP, NO_BATCH)
    _surface_flags(s)
    s.add_argument(
        "--after",
        type=int,
        metavar="SEQ",
        help="count the events whose seq is greater than this, including those written while no "
        "watcher ran (default: the journal's highest seq now)",
    )
    s.add_argument(
        "--for",
        dest="audience",
        action="append",
        metavar="AUDIENCE",
        help="also read the lines for this audience (repeatable): project, role:<name>, cr:<id>, "
        "session:<key> or user; none is the default, the project and this session",
    )
    s.add_argument(
        "--once",
        action="store_true",
        help="the pull path: print the journal's lines past --after and the next command, take "
        "no lock, reach no server, start nothing",
    )
    s.add_argument(
        "--stream",
        action="store_true",
        help="run through several events: print each block with a still watching line and run "
        "on, ending only on another session's seat, the 2 h with no batch in flight or a lost "
        "board (the form the CLI prints on Claude Code); not with --once",
    )
    s.add_argument(
        "--no-seat",
        action="store_true",
        help="the seatless watcher of an isolated Griller (`help griller-offline`): take no seat; "
        "not with --once",
    )
