"""The Batch page's mode chip names a stack's delivery: what the board's state carries, and the
shipped `batch-head.js` run under Node (`web_batch_chip_probe.mjs`, skipped with no node)."""

from __future__ import annotations

import html
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from forge_world import World

from chantier.board.state import project_state

WEB = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web"
CONTINUOUS = "You are asked to merge as soon as a part of the stack is ready."
FINAL = "You are asked to merge once, when everything that can be merged is ready."
CONTINUE = "La demande de merge arrive dès qu'une partie de la stack est prête."
FINALE = "La demande de merge arrive une seule fois, quand tout ce qui peut l'être est prêt."


@pytest.mark.parametrize(
    ("mode", "recorded", "expected"),
    [
        ("stack", "continuous-stack", "continuous-stack"),
        ("stack", "final", "final"),
        ("stack", None, None),  # not `delivery_of`, which reads it as continuous-stack
        ("parallel", "continuous-stack", None),
    ],
)
def test_the_state_gives_a_stacks_recorded_delivery(
    world: World, mode: str, recorded: str | None, expected: str | None
) -> None:
    path = world.project("alpha") / "changes" / "4-batch" / "batch.json"
    data = json.loads(path.read_text(encoding="utf-8")) | {"mode": mode}
    if recorded:
        data["delivery"] = recorded
    path.write_text(json.dumps(data), encoding="utf-8")
    state = project_state("alpha", world.repo("alpha"), True, None)
    assert state["batch"]["delivery"] == expected


@pytest.fixture(scope="module")
def probe() -> dict[str, Any]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [node, str(Path(__file__).with_name("web_batch_chip_probe.mjs")), str(WEB) + "/"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    out: dict[str, Any] = json.loads(done.stdout)
    return out


@pytest.mark.parametrize(
    ("lang", "names", "sentences"),
    [
        ("en", ("Continuous stack", "Final stack", "Series", "Parallel"), (CONTINUOUS, FINAL)),
        ("fr", ("Stack continue", "Stack final", "Série", "Parallèle"), (CONTINUE, FINALE)),
    ],
)
def test_the_chip_and_its_tooltip_name_the_delivery(
    probe: dict[str, Any], lang: str, names: tuple[str, ...], sentences: tuple[str, str]
) -> None:
    continuous, final, series, parallel = names
    got = {name: {k: html.unescape(v) for k, v in row.items()} for name, row in probe[lang].items()}
    stack = got["none"]["tip"]  # today's sentence, which each delivery's follows
    assert {name: row["chip"] for name, row in got.items()} == {
        "continuous": f"{continuous} · Foreman",
        "final": f"{final} · Foreman",
        "none": "Stack · Foreman",
        "unknown": "Stack · Foreman",
        "series": f"{series} · Foreman",
        "parallel": f"{parallel} · Foreman",
        "direct": f"{final} · direct",
        "closed": "Stack · Foreman",
        "gitlab": f"{final} · Foreman",
    }
    assert got["continuous"]["tip"] == f"{stack} {sentences[0]}"
    assert got["final"]["tip"] == got["direct"]["tip"] == f"{stack} {sentences[1]}"
    assert got["unknown"]["tip"] == got["closed"]["tip"] == stack
    assert all(s not in got[m]["tip"] for m in ("series", "parallel") for s in sentences)
    assert "PR" in stack and "MR" in got["gitlab"]["tip"] and "PR" not in got["gitlab"]["tip"]
    assert got["gitlab"]["tip"].endswith(sentences[1])
    assert {row["stack"] for row in got.values()} == {"Stack"}  # the switch keeps its word
