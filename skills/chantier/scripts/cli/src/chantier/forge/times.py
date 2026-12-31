"""The forge reader's and the watcher's constants and the one environment variable that shortens
them
(see the package's docstring)."""

from __future__ import annotations

import os

# the forge reader reads the forge at most this often (the board's page keeps its own 10 s)
CYCLE_S = 20.0
QUIET_S = 20.0  # a watcher tells its events this long after the last new event of its project
# with no batch in flight (none running, none paused with open PRs), a watcher ends this long
# after the latest of its start, its last event for it that wakes and the last moment it saw one
IDLE_END_S = 7200.0
# the surface watch wakes its session this often while work of the surface is open (D24): fixed
SURFACE_WAKE_S = 600.0
# the longest the surface watch waits for the batch of a relayed go to open (`--await-batch`)
AWAIT_BATCH_S = 1800.0
STALE_CYCLES = 3  # a last read older than this many cycles is stale (taken for the owner)
POLL_S = 1.0  # a watcher looks about this often
TEST_ENV = "CHANTIER_FORGE_TEST_TIMES"
FIELDS = (2, 3, 4)  # `<cycle>:<quiet>[:<idle_end>[:<stale>]]`; `<stale>`: see `stale_s`


def _test() -> tuple[float, float, float, float | None] | None:
    text = os.environ.get(TEST_ENV)
    if not text:
        return None
    try:
        found = [float(x) for x in text.split(":")]
    except ValueError:
        return None
    if len(found) not in FIELDS or min(found) <= 0:
        return None
    cycle, quiet, *more = found
    idle_end = more[0] if more else IDLE_END_S
    return cycle, quiet, idle_end, more[1] if more[1:] else None


def cycle_s() -> float:
    test = _test()
    return test[0] if test else CYCLE_S


def quiet_s() -> float:
    test = _test()
    return test[1] if test else QUIET_S


def idle_end_s() -> float:
    test = _test()
    return test[2] if test else IDLE_END_S


def stale_s() -> float:
    """The age past which a forge read is stale: the test times' fourth field, else
    `STALE_CYCLES` cycles."""
    test = _test()
    return test[3] if test and test[3] is not None else STALE_CYCLES * cycle_s()


def wake_every_s(configured: float | None) -> float:
    """The least a watcher runs before it may end: `events.wake_every`, 0 for none; under the
    test times, no more than the test's quiet (the tests keep their short times)."""
    if configured is None:
        return 0.0
    test = _test()
    return min(configured, test[1]) if test else float(configured)


def poll_s() -> float:
    return min(POLL_S, cycle_s())
