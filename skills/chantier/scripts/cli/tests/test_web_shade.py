"""The Batch Kanban's column scroll shadow: the rule of `ui/shade.js` run under Node on the shipped
file, and the shipped column sheet giving the shadow no pointer event. With no Node the rule's test
skips."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")

# (name, scrollTop, clientHeight, scrollHeight) -> the state the user sees
CASES = [
    ("fits", 0, 400, 400, "off"),
    ("empty", 0, 400, 0, "off"),
    ("fits within 1px", 0, 400, 401, "off"),
    ("top", 0, 400, 900, "end"),
    ("1px from the top", 1, 400, 900, "end"),
    ("just under the top", 2, 400, 900, "top end"),
    ("middle", 200, 400, 900, "top end"),
    ("just before the end", 497, 400, 900, "top end"),
    ("1px from the end", 499, 400, 900, "top"),
    ("end", 500, 400, 900, "top"),
    ("fractional end at a zoom", 499.4, 400, 900, "top"),
]


@pytest.mark.skipif(NODE is None, reason="no Node on this machine")
@pytest.mark.parametrize(("name", "top", "height", "length", "want"), CASES)
def test_the_shadow_rule(name: str, top: float, height: int, length: int, want: str) -> None:
    assert NODE is not None
    done = subprocess.run(
        [NODE, str(HERE / "web_shade.mjs"), str(WEB)],
        input=json.dumps([[top, height, length]]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [want], name


def test_the_shadow_takes_no_pointer_event() -> None:
    css = (WEB / "css" / "components" / "column.css").read_text(encoding="utf-8")
    rule = re.search(
        r"\.column-body\[data-shade\]::before,\s*\.column-body\[data-shade\]::after\s*\{([^}]*)\}",
        css,
    )
    assert rule, "the shadow's pseudo-elements have no shared rule"
    assert "pointer-events: none" in rule[1]
    assert "position: sticky" in rule[1]
