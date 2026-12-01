"""The local long gate of a stack with releases: the releases cut the chain into parts, each
part's top runs the gate, and a `stack` waiver leaves that one run on each top."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import Chantier
from release_world import join, release, releases_after
from test_batch_end import patch
from test_gate_waiver_orders import waiver_of


def gate_line(chantier: Chantier, cr_id: str) -> str:
    code, out, err = chantier("handoff", cr_id)
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("gate:")]
    return line


def validates(*ids: str) -> str:
    return f"gate: this CR's long gate validates the stack ({', '.join(ids)})"


def waived_by(order: str, top: str) -> str:
    return f"gate: waived ({order}, stack): run no long gate; validated by {top}"


def test_each_part_between_releases_has_its_top_run_the_long_gate(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a, b), first = releases_after(
        repo, chantier, monkeypatch, "Alpha", "Beta", args=("--mode", "stack")
    )
    patch(repo, first, status="working", attempts=1)
    c, _ = join(repo, chantier, "Cee")
    d, _ = join(repo, chantier, "Dee")
    second = release(repo, chantier, "Release two")
    code, out, err = chantier("order", "waive", "stack", "--note", "one gate on each top")
    assert code == 0, err
    assert f"validated by the gates of {b}, {d}, each part's top" in "\n".join(out)
    assert waiver_of(repo, first) is None and waiver_of(repo, second) is None
    waiver = waiver_of(repo, a)
    assert waiver
    order = waiver["order"]
    assert gate_line(chantier, b) == validates(a, b)
    assert gate_line(chantier, d) == validates(c, d)
    assert gate_line(chantier, a) == waived_by(order, b)
    assert gate_line(chantier, c) == waived_by(order, d)

    e, said = join(repo, chantier, "Eee")  # it joins the upper part, on top: it takes the run
    assert f"{e} joins the stack waiver {order}: it is its part's top" in "\n".join(said)
    assert gate_line(chantier, d) == waived_by(order, e)
    assert gate_line(chantier, e) == validates(c, d, e)
    assert gate_line(chantier, a) == waived_by(order, b)

    patch(repo, first, status="abandoned")  # the release finishes: one part
    assert gate_line(chantier, b) == waived_by(order, e)
    assert gate_line(chantier, e) == validates(a, b, c, d, e)
