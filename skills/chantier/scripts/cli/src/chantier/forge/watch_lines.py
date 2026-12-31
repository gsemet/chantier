"""The watcher's lines (`watch.py`): how it tells an event the Board gave it, its last lines when
it cannot link or ends, and the start line's clause for a board of another version, one constant
each, so the tests read them from here."""

from __future__ import annotations

from typing import Any

from chantier.forge import journal, schemas
from chantier.forge.schemas import PUBLISHED

FAILED = 1
SEAT_LINE = "watch: the seat of {project} is another session's now; ended"
NO_KEY = (
    "watch: this run has no session key (the host gave no session id), so it cannot hold the "
    "seat of {project}; no board started; ended (`help watcher`): for the Site Manager, "
    "start the watcher from the session's own background command, or the board by hand "
    "({cli} board --seat <session id> --forge-always)"
)
NO_SEAT = (
    "watch: no seat for {project}, so no board started; ended (`help watcher`): for the Site "
    "Manager, take the seat ({cli} seat take <session id>), then start again: {watch}"
)
NO_TRANSCRIPT = (
    "watch: the seat of {project} records no session transcript, so it cannot be told this "
    "session's; no board started; ended (`help watcher`): for the Site Manager, take the "
    "seat again from this session ({cli} seat take <session id>), then start again: {watch}"
)
UNREADABLE_SEAT = (
    "watch: the seat of {project} cannot be read ({error}), so no board started; ended "
    "(`help watcher`): for the Site Manager, take the seat again ({cli} seat take <session id>), "
    "then start again: {watch}"
)
NOT_STARTED = (
    "watch: the board did not start within 20 s (`help board`): for the Site Manager, start "
    "it with {cli} board --seat {session} and read its error"
)
STRAY = (
    "watch: the link reached the Board of PID {stray}, but board.json records PID {pid} (the "
    "one that holds the forge reader) and this watcher is not subscribed to it; ended: for the "
    "Site Manager, stop the stray Board ({stop}), then start again: {watch}"
)
BAD_KEY = (
    "watch: the board at {where} refused the key of board.json (`help board`): for the Site "
    "Manager, restart it: stop it ({stop}), then start again: {watch}"
)
REFUSED = (
    "watch: the board at {where} refused this watcher: {sentence} (`help board`): for the Site "
    "Manager, restart it to run this version: stop it ({stop}), then start again: {watch}"
)
NOT_SERVED = (
    "watch: the board at {where} does not serve the events of {project} ({error}) "
    "(`help board`): for the Site Manager, restart it: stop it ({stop}), then start again: "
    "{watch}"
)
NO_BOARD = (
    "; no board started: a chantier dev session holds its seat and its build serves this "
    "surface; linking when its board runs"
)
OTHER_VERSION = "; board is chantier {version}: restart it to run this version"
EVENTS_END = (
    "watch: {name} still running: for the Site Manager, start again in the background now: {watch}"
)
IDLE_END = (
    "watch: no event for {name} in 2 h; ended, so a session that has ended leaves no board "
    "running (`help watcher`): for the Site Manager, start again in the background now: {watch}"
)
# the ends of a watcher on a Board it cannot use (`watch.py`, `watch_confirm.py`)
LINK_ENDS = {
    "key": BAD_KEY,
    "refused": REFUSED,
    "not_served": NOT_SERVED,
    "stray": STRAY,
    "silent": "watch: {silent}",
}
# the net (`watch_net.py`): a merge the Board's read of the batch's PRs shows and the record
# does not hold, or why that read was not made
FORGE_CHECK = (
    "watch: forge check: {cr} {pr} merged on the forge at {at} {into}, not recorded: {then}"
)
FORGE_NOT_MADE = "watch: forge check not made: {why}"
STREAM_TOLD = (
    "watch: {name} told up to cursor {n}; still watching (if this watcher stops, start again: "
    "{watch})"
)

# the Site Manager's watcher (`watch_stack.py`): a stack due 30 minutes with no `take stack`
STACK_OVERDUE = "watch: {words}; for the Site Manager: {tail}"
OVERDUE_FOREMAN = "tell the Foreman that a `take stack` is due; ask the owner nothing"
OVERDUE_DIRECT = "take it yourself (`take stack --epoch <n>`); ask the owner nothing"
# a slot free for 20 minutes with a CR takeable (`stack_upkeep.idle`), any batch mode
SLOT_IDLE = "watch: {words}; for the Site Manager: {tail}"
IDLE_FOREMAN = (
    "tell the Foreman to take them now (`next --epoch`), or to record the dependency first "
    "(`order after`; `order hold` only on the user's word); ask the owner nothing"
)
IDLE_DIRECT = "take it yourself (`take <cr> --epoch <n>`); ask the owner nothing"


FOREMAN_NO_SERVER = (
    "watch: no Chantier Board runs for {project}, and the Foreman's watcher starts none; ended: "
    "until the Site Manager's watcher or the board starts one, the timer is the Foreman's wake"
)
FOREMAN_OTHER = (
    "watch: {batch} no longer records this session as its Foreman (another Foreman, or direct "
    "mode); ended"
)
FOREMAN_CLOSED = "watch: {batch} is closed; the Foreman's watcher ended"
FOREMAN_EVENTS_END = (
    "watch: {name} still running: for the Foreman, start again in the background now: {watch}"
)
FOREMAN_IDLE_END = (
    "watch: no event for {name} in 2 h; the Foreman's watcher ended: for the Foreman, start "
    "again in the background now: {watch}"
)
# the seatless watcher (`watch --no-seat`, `watch_seatless.py`), an isolated Griller's
SEATLESS_NO_KEY = (
    "watch: this run has no session key (the host gave no session id), so no watcher can be told "
    "apart for {project}; no Board started; ended (`help griller-offline`): for an isolated "
    "Griller, go on locally"
)
SEATLESS_NOT_STARTED = (
    "watch: the Chantier Board did not start within 20 s (`help griller-offline`): for an "
    "isolated Griller, go on locally; a Site Manager starts the board"
)
# its ends on a Board it cannot use: an isolated Griller stops and restarts no Board
_SEATLESS_END = (
    "; ended (`help griller-offline`): for an isolated Griller, grill on with no watcher (`seat` "
    "says whether a planning sync publishes what you record); the Board is a Site Manager's "
    "or the "
    "user's to restart"
)
SEATLESS_LINK_ENDS = {
    "key": "watch: the board at {where} refused the key of board.json" + _SEATLESS_END,
    "refused": "watch: the board at {where} refused this watcher: {sentence}" + _SEATLESS_END,
    "not_served": (
        "watch: the board at {where} does not serve the events of {project} ({error})"
        + _SEATLESS_END
    ),
    "stray": (
        "watch: the link reached the Board of PID {stray}, but board.json records PID {pid}, "
        "so this watcher is not subscribed to the recorded one" + _SEATLESS_END
    ),
    "silent": "watch: the board at {where} holds this surface and does not answer" + _SEATLESS_END,
}
SEATLESS_TOOK_OVER = (
    "watch: a Site Manager's session took over the Chantier Board of {project} (PID {pid}); "
    "still watching"
)
SEATLESS_STREAM_TOLD = (
    "watch: {project} told up to cursor {n}; still watching (if this watcher stops, for an "
    "isolated Griller, start again at the user's next message, after the isolation test: {watch})"
)
SEATLESS_EVENTS_END = (
    "watch: {project} still running: for an isolated Griller, start again in the background now, "
    "after the isolation test: {watch}"
)
SEATLESS_IDLE_END = (
    "watch: no publication event for {project} in 2 h; ended: for an isolated Griller, start "
    "again at the user's next message: {watch}"
)
SEATLESS_NO_LINK = (
    "watch: the Chantier Board of {project} did not answer and a seat of the surface names a "
    "session; ended: start again at the user's next message, after the isolation test: {watch}"
)
# the journal lines the seatless watcher tells: the planning sync's publication problems and their
# end
SEATLESS_TYPES = ("sync-conflict@1", "sync-blocked@1", "sync-late@1", "sync-resumed@1")


# the surface watch (`watch --surface`, `watch_surface.py`)
SURFACE_NO_KEY = (
    "watch: this run has no session key (the host gave no session id), so no watcher of the "
    "surface can be told apart; no Board started; ended: say once that no event will reach this "
    "session, and read the surface again at each message of the user ({cli} surface read)"
)
SURFACE_NO_BOARD = (
    "watch: no Chantier Board runs for this planning surface; none started; ended: ask the user "
    "once this session whether to start it (it runs in the background and publishes the surface "
    "through their own git). On yes: {watch}. On no: say that no event will reach this session, "
    "and answer from the recorded files ({cli} surface read)"
)
SURFACE_NOT_STARTED = (
    "watch: the Chantier Board did not start within 20 s (`help board`): say that no event will "
    "reach this session, and answer from the recorded files ({cli} surface read)"
)
_SURFACE_END = (
    "; ended: no event reaches this session now; answer from `surface read` and start again at "
    "the user's next message: {watch}"
)
SURFACE_LINK_ENDS = {
    "key": "watch: the board at {where} refused the key of board.json" + _SURFACE_END,
    "refused": "watch: the board at {where} refused this watcher: {sentence}" + _SURFACE_END,
    "not_served": "watch: the board at {where} does not serve the surface ({error})" + _SURFACE_END,
    "stray": (
        "watch: the link reached the Board of PID {stray}, but board.json records PID {pid}, "
        "so this watcher is not subscribed to the recorded one" + _SURFACE_END
    ),
    "silent": "watch: the board at {where} holds this surface and does not answer" + _SURFACE_END,
}
SURFACE_START = "watch: the planning surface, for blocks, questions, merges, batch ends, budgets"
SURFACE_AWAITED = (
    "watch: a surface watch of this session already runs; it now waits for {project}'s batch too; "
    "start no other"
)
SURFACE_NO_LINK = (
    "watch: the Chantier Board of the planning surface did not answer and a seat of the surface "
    "names a session, so none is started" + _SURFACE_END
)
SURFACE_STREAM_TOLD = (
    "watch: surface events told; still watching (if this watcher stops, start again: {watch})"
)
SURFACE_EVENTS_END = "watch: the surface is still watched: start again in the background: {watch}"
SURFACE_IDLE_END = (
    "watch: no work of the surface is known to be open (no batch running, no paused one with an "
    "open PR, no due ask unread); ended: arm no further wake and no watch; start again at the "
    "user's next message, or when you relay a go, then with --await-batch <project>: {watch}"
)
_SURFACE_QUIET = "tell the user only what is new and needs them, else say nothing"
SURFACE_WAKE_END = (
    "watch: 10 minutes, work still open: run `surface read` and start again in the background: "
    "{watch}; " + _SURFACE_QUIET
)
SURFACE_STREAM_WAKE = (
    "watch: 10 minutes, work still open: run `surface read`; "
    + _SURFACE_QUIET
    + "; still watching (if this watcher stops, start again: {watch})"
)


# the lines the Foreman acts on: the forge's merges, red CI, conflicts and waits met, and its
# Drivers' messages, and a surface slot reserved for the project
FOREMAN_TYPES = (
    "merged@1",
    "checks-red@1",
    "pr-conflicting@1",
    "wait-cleared@1",
    "msg@1",
    "surface-slot@1",
)


class Ended(Exception):
    """The watcher ends with this last line and this exit code."""

    def __init__(self, line: str, code: int = FAILED) -> None:
        super().__init__(line)
        self.line, self.code = line, code


def told(e: dict[str, Any]) -> str:
    """The line an event is told by: the sentence the Board gives (as `text`) a line of a
    published type, not newer, addressed, whose payload it accepts; else its type's text."""
    type_, text = e.get("type"), e.get("text")
    if (
        isinstance(type_, str)
        and type_ in PUBLISHED
        and not journal.newer(e)
        and e.get("audience")
        and isinstance(text, str)
        and schemas.check(type_, {k: v for k, v in e.items() if k not in journal.HEADER}) is None
    ):
        return text
    return journal.event_text(e)
