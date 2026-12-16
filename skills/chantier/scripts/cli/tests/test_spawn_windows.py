"""The board's real start on Windows outlives a kill of its starter's process tree by parent PID,
which is how a host's `Monitor` ends the watcher at its expiry (T3 Code, 2026-12-02). A starter
process of the test's own calls `feed.spawn` for a throwaway child, or, for the control, starts it
with a plain `Popen` and the same flags; the test kills the starter's tree and checks the child by
the PID it recorded, then stops it by that PID. No job object is used, the runner's included."""

from __future__ import annotations

import contextlib
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the launcher is Windows only")

# The throwaway child: records its PID in the file it is given, then sleeps.
CHILD = (
    "import os, sys, time\n"
    "open(sys.argv[1] + '.tmp', 'w').write(str(os.getpid()))\n"
    "os.replace(sys.argv[1] + '.tmp', sys.argv[1])\n"
    "time.sleep(120)\n"
)
# The starter, the watcher's stand-in: starts the child, prints when done, and stays alive.
STARTER = (
    "import subprocess, sys, time\n"
    "from pathlib import Path\n"
    "from chantier.forge import feed\n"
    "argv = [sys.executable, '-I', '-c', sys.argv[2], sys.argv[3]]\n"
    "if sys.argv[1] == 'spawn':\n"
    "    feed.spawn(argv, Path.cwd())\n"
    "else:\n"
    "    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW\n"
    "    n = subprocess.DEVNULL\n"
    "    subprocess.Popen(argv, stdin=n, stdout=n, stderr=n, close_fds=True, creationflags=flags)\n"
    "print('started', flush=True)\n"
    "time.sleep(120)\n"
)
WAIT_S = 20.0


def _alive(pid: int) -> bool:
    import psutil

    try:
        return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


def _kill_tree(pid: int) -> None:
    """End a process and every process whose parent PID chain leads to it, as the host does."""
    import psutil

    top = psutil.Process(pid)
    for proc in [*top.children(recursive=True), top]:
        with contextlib.suppress(psutil.NoSuchProcess):
            proc.kill()


def _recorded(pid_file: Path) -> int:
    deadline = time.monotonic() + WAIT_S
    while not pid_file.exists():
        assert time.monotonic() < deadline, "the child recorded no PID"
        time.sleep(0.05)
    return int(pid_file.read_text(encoding="utf-8"))


def _gone(pid: int) -> bool:
    deadline = time.monotonic() + WAIT_S
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    return not _alive(pid)


@pytest.mark.parametrize(("way", "survives"), [("spawn", True), ("popen", False)])
def test_the_board_outlives_a_tree_kill_of_its_starter(
    tmp_path: Path, way: str, survives: bool
) -> None:
    pid_file = tmp_path / "child.pid"
    starter = subprocess.Popen(
        [sys.executable, "-c", STARTER, way, CHILD, str(pid_file)],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        text=True,
    )
    child: int | None = None
    try:
        assert starter.stdout is not None and starter.stdout.readline().strip() == "started"
        child = _recorded(pid_file)
        _kill_tree(starter.pid)
        starter.wait(WAIT_S)
        if survives:
            time.sleep(0.5)  # a tree kill that reached it would have ended it by now
            assert _alive(child), "the child started by feed.spawn died with its starter"
        else:
            assert _gone(child), "the control child outlived its starter: the test proves nothing"
    finally:
        if starter.poll() is None:
            _kill_tree(starter.pid)
        if child is not None and _alive(child):
            _kill_tree(child)  # the child the test started, by the PID it recorded
        if starter.stdout is not None:
            starter.stdout.close()
