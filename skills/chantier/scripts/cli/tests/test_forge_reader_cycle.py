"""The forge reader's cycle: each event it reads from the forge (a merge, a red CI, a PR in conflict
with its base) lands once in its own project's journal, by its duplicate key.

No test reaches a forge (`connectors.read` is replaced) and none sleeps."""

from __future__ import annotations

from typing import Any

import pytest
from forge_world import B1, CYCLE, LINK, MAIN, T1, T2, World, crs_of, merged, shape, write_batch

from chantier.core.ended import ABANDONED

RED_A, RED_B = {"checks": "failing", "head": "a" * 40}, {"checks": "failing", "head": "b" * 40}
A, B = "a" * 40, "b" * 40
C_A, C_B = {"conflicting": True, "head": A}, {"conflicting": True, "head": B}
ONE, TWO = (1, "forge", "pr-conflicting@1", "CR-1", A), (2, "forge", "pr-conflicting@1", "CR-1", B)
TWO_A, RED_ONE = (
    (2, "forge", "pr-conflicting@1", "CR-1", A),
    (1, "forge", "checks-red@1", "CR-1", A),
)
MERGED_ONE = (1, "forge", "merged@1", "CR-1", None)
# (what the forge shows for alpha's PRs 10 and 11 at each cycle, alpha's journal after it, and
# optionally the record's status of CR-1 when it is not `ready`)
CYCLES: list[Any] = [
    (
        "merged into main, once",
        [{10: merged(MAIN, T1)}, {10: merged(MAIN, T1)}],
        [[MERGED_ONE]] * 2,
    ),
    (
        "into another CR's branch, then landed",
        [{11: merged(B1, T1)}, {11: merged(B1, T1), 10: merged(MAIN, T2)}],
        [
            [(1, "forge", "merged@1", "CR-2", None)],
            [
                (1, "forge", "merged@1", "CR-2", None),
                (2, "forge", "merged@1", "CR-1", None),
                (3, "forge", "merged@1", "CR-2", "CR-1"),
            ],
        ],
    ),
    (
        "red CI by head",
        [{10: RED_A}, {10: RED_A}, {10: RED_B}],
        [[RED_ONE]] * 2 + [[RED_ONE, (2, "forge", "checks-red@1", "CR-1", B)]],
    ),
    ("conflict by PR and head", [{10: C_A}] * 3 + [{10: C_B}], [[ONE]] * 3 + [[ONE, TWO]]),
    ("conflict on a working CR's draft", [{10: {**C_A, "state": "draft"}}], [[ONE]], "working"),
    ("conflict once the forge has computed it", [{10: {"checking": True}}, {10: C_A}], [[], [ONE]]),
    *[
        (f"no conflict for a {s} CR", [{10: C_A}], [[]], s)
        for s in ("merged", "cancelled", ABANDONED)
    ],
    ("no conflict with no head", [{10: {**C_A, "head": None}}], [[]]),
    ("no conflict on a closed PR", [{10: {**C_A, "state": "closed"}}], [[]]),
    ("none on a merged PR", [{10: {**merged(MAIN, T1), **C_A}}], [[MERGED_ONE]]),
    ("red CI and conflict both", [{10: {**RED_A, **C_A}}], [[RED_ONE, TWO_A]]),
]


@pytest.mark.parametrize(
    ("label", "reads", "expected", "status"),
    [(*c, "ready")[:4] for c in CYCLES],
    ids=[c[0] for c in CYCLES],
)
def test_a_hub_cycle_writes_each_event_once(
    world: World, label: str, reads: list[Any], expected: list[Any], status: str
) -> None:
    crs = crs_of("alpha")
    crs[0]["status"] = status  # CR-1's status in the record
    write_batch(world.project("alpha"), "running", crs)
    for step, (forge, want) in enumerate(zip(reads, expected, strict=True)):
        world.forge = forge
        world.reader.cycle(step * CYCLE)
        assert shape(world.journal("alpha")) == want, label
        assert world.journal("beta") == []  # an event lands in its own project's journal only
        assert world.journal("gamma") == world.journal("delta") == []
        assert any(LINK.format("alpha", 10) in c for c in world.calls), label  # it was read
