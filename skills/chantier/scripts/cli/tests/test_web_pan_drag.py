"""The Gantt's mouse drag, run for real: `ui/pan-drag.js` under Node (`web_pan_drag.mjs`, a stubbed
scroll box) on the Gantt's own parts. A drag moves the box sideways from the background, a bar, an
end mark, a cross and the axis labels; a CR row, a PR link, and a box with nothing to scroll (the
Timeline's refusal too) do not. A machine with no Node skips."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")

START = 400  # the box's scrollLeft before the drag; the drag is 100 px to the left


@pytest.mark.skipif(NODE is None, reason="no Node on this machine")
def test_gantt_mouse_drag_pans_sideways() -> None:
    assert NODE is not None
    done = subprocess.run(
        [NODE, str(HERE / "web_pan_drag.mjs"), str(WEB)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    scrolled = json.loads(done.stdout)
    moved = ["background", "svg", "bar", "mark", "cross", "axis-label", "axis"]
    assert {k: scrolled[k] for k in moved} == dict.fromkeys(moved, START + 100)
    still = ["row", "pr-link", "fits"]
    assert {k: scrolled[k] for k in still} == dict.fromkeys(still, START)
