"""The forge reader and `chantier watch`.

The forge reader is the Chantier Board (`chantier board`, `loop.py`), one per planning surface (or
repository) and machine: it holds the OS file lock in the git folder
(`chantier/board-forge.lock`), which no other process takes, and it is the only process that reads
the forge (`state.py` holds `board.json`, which names the Board and its forge reader). While a
client observes it, it reads the forge, for every project of the surface, at most once every 20 s,
and appends the events it finds to each project's `forge-journal.jsonl`.

Each watcher (`watch.py`) is a client of that server: it subscribes to the `events` topic of its
project from its cursor (`feed.py`) and reads no journal file and no forge. With no server running
it starts one, detached, when the project's seat is this session's, else it ends and says why. It
reads the lines for it (see `journal.py`: every line is addressed), and ends 20 s after the last
new event for it that wakes, and no sooner than `events.wake_every` after its start, which wakes
its session; or 2 h after its start with no such event; or when the project's seat is another
session's. It runs with or without a batch. A watch run by the session that the running or paused
batch records as its Foreman reads only that batch's merge, red-CI, conflict and wait-met lines,
starts no server (the seat is the Chief of Staff's), and ends when the batch records another
Foreman or closes, never on the seat. The Chief of Staff's watcher (never the Foreman's) also
reads the open batch's record and events every 10 s and tells, once per CR and run, a stack
overdue: a running stack batch's `take stack` due 30 minutes with no stack driver recorded
(`watch_stack.py`, `stack_upkeep.overdue`), and a slot idle 20 minutes with a CR takeable
(`stack_upkeep.idle`, any batch mode); it records nothing and appends no journal line. Each
watcher holds a lock of its own per project and session
(`chantier/watch-<project>/<session>.lock`, `lock.py`); `status`, `open`, `take`, `order`
and the switch to direct mode read it to print the `watch: not running` line
(`autostart.py`, naming the Chief of Staff's or the Foreman's watcher) when no watcher of the
session runs: to the Foreman's session and the seat holder's (and a run with no session key); with
no seat, or a seat that cannot be told, it says so first; with another session's seat, a session
that is not the Foreman is told nothing.

The one test seam: the environment variable `CHANTIER_FORGE_TEST_TIMES`, read only by `times.py`,
as `<cycle>:<quiet>[:<idle_end>[:<stale>]]` in seconds (for example `0.5:3`, `0.5:3:10` or
`0.5:3:10:600`), shortens the 20 s cycle, the 20 s quiet and the watcher's 2 h idle end for the
scenario. `<stale>` is the age past which a forge read is stale, for `status` and the watcher's net,
instead of 3 cycles. There is no command-line option for them."""
