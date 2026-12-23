"""The Gantt's mouse drag, run for real: `ui/pan-drag.js` under Node (`web_pan_drag.mjs`, a stubbed
scroll box) on the Gantt's own parts. A drag moves the box sideways from the background, a bar, an
end mark, a cross, the axis labels and the pill at an arrow's origin; a CR row, a PR link, and a box
with nothing to scroll (the Timeline's refusal too) do not. With the Timeline's option (`grab`) a
press on a block, a dot or a lane head drags on both axes and its click is swallowed; one that moves
under 5px is a click, and a control or a view without the option does not drag. A machine with no
Node skips."""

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
    moved = ["background", "svg", "bar", "mark", "cross", "axis-label", "axis", "pill"]
    assert {k: scrolled[k] for k in moved} == dict.fromkeys(moved, START + 100)
    still = ["row", "pr-link", "fits"]
    assert {k: scrolled[k] for k in still} == dict.fromkeys(still, START)


@pytest.mark.skipif(NODE is None, reason="no Node on this machine")
def test_timeline_drag_may_start_on_a_block_or_a_head() -> None:
    assert NODE is not None
    done = subprocess.run(
        [NODE, str(HERE / "web_pan_drag.mjs"), str(WEB)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    grab = json.loads(done.stdout)["grab"]
    dragged = {"left": START + 100, "top": 40, "swallowed": True}
    for name in ("block", "head", "dot"):
        assert {k: grab[name][k] for k in dragged} == dragged, name
    # the press that drags keeps its own mouse down on a block (focus, click), and a head's too
    assert grab["block"]["prevented"] is False
    still = {"left": START, "top": 0, "swallowed": False}
    assert {k: grab["still"][k] for k in still} == still
    for name in ("control", "off"):
        assert grab[name]["left"] == START, name
