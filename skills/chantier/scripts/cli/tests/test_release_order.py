"""Releases in a stack or a series: each sits above every CR it waits for, `stack` and `order
mode` keep it there, and a CR a running release does not wait for stays a draft."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import record
from conftest import Chantier
from release_world import PR, join, releases_after, untouched
from test_batch_end import patch

from chantier.commands import forge_stack
from chantier.core.errors import EXIT_PRECONDITION
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import ranked
from chantier.core.repo import Repo
from chantier.stacks import chain, in_order, stack_base, start_base


def loaded(repo: Path) -> BatchRecord:
    return BatchRecord.model_validate(record(repo))


def entry(d: BatchRecord, cr_id: str) -> CrEntry:
    return next(c for c in d.crs if c.id == cr_id)


def stacked(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> tuple[str, str, str, str]:
    """A and B, the release that waits for them, then C, added once the release has started."""
    (a, b), rel = releases_after(
        repo, chantier, monkeypatch, "Alpha", "Beta", args=("--mode", mode)
    )
    patch(repo, rel, status="working", attempts=1)
    c, _ = join(repo, chantier, "Late")
    return a, b, rel, c


@pytest.mark.parametrize("mode", ["stack", "series"])
def test_a_release_sits_above_what_it_waits_for_and_a_later_cr_above_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    a, b, rel, c = stacked(repo, chantier, monkeypatch, mode)
    for cr_id in (a, b, c):
        patch(repo, cr_id, stacked=True)
    d = loaded(repo)
    here = Repo.find(repo)
    assert [x.id for x in in_order(d)] == [a, b, rel, c]
    assert stack_base(d, entry(d, rel), here, planned=True) == entry(d, b).branch
    top = stack_base if mode == "stack" else start_base
    assert top(d, entry(d, c), here) == entry(d, rel).branch
    for state in ("merged", "abandoned"):  # the order stays once the release has finished
        patch(repo, rel, status=state)
        assert [x.id for x in ranked(loaded(repo).crs)] == [a, b, rel, c]


def test_in_a_series_a_cr_above_a_release_starts_once_it_is_handed_back_ready(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b, rel, c = stacked(repo, chantier, monkeypatch, "series")
    for cr_id in (a, b):
        patch(repo, cr_id, status="merged")
    before = untouched(repo)
    code, _, err = chantier("take", c, "--epoch", 1)
    assert code == EXIT_PRECONDITION and f"{rel} working" in err
    assert untouched(repo) == before
    patch(repo, rel, status="ready", pr=PR)
    code, out, err = chantier("take", c, "--epoch", 1)
    assert code == 0, err
    assert entry(loaded(repo), c).start_on == entry(loaded(repo), rel).branch, out


@pytest.mark.parametrize(
    ("named", "words"),
    [
        ("c,rel", "{c} cannot sit under {rel}: {rel} does not wait for it"),
        ("c,a", "{a} cannot sit above {rel}, nor above a CR {rel} does not wait for"),
    ],
    ids=["release-named", "release-not-named"],
)
def test_stack_refuses_an_order_that_puts_a_cr_on_the_wrong_side_of_a_release(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    named: str,
    words: str,
) -> None:
    a, _, rel, c = stacked(repo, chantier, monkeypatch, "stack")
    ids = {"a": a, "rel": rel, "c": c}
    before = untouched(repo)
    code, _, err = chantier("stack", *(ids[x] for x in named.split(",")))
    assert code == EXIT_PRECONDITION and words.format(**ids) in err
    assert untouched(repo) == before


def test_out_of_draft_refuses_a_cr_a_running_release_does_not_wait_for(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, rel, c = stacked(repo, chantier, monkeypatch, "stack")
    patch(repo, c, status="ready", pr=PR, pr_draft=True, stacked=True)
    before = untouched(repo)
    code, _, err = chantier("stack", "--out-of-draft", c)
    reading = f"{rel} does not wait for it: order after {rel} --add {c}"
    assert code == EXIT_PRECONDITION and f"{c}: it stays a draft: {reading}" in err
    assert untouched(repo) == before
    d = loaded(repo)  # the row `forge-stack show` reads carries the same reading
    assert forge_stack._row(d, Repo.find(repo), entry(d, c), "4")["held"] == reading


def test_order_mode_places_each_release_by_its_own_waits(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    b, _ = join(repo, chantier, "Beta")
    c, _ = join(repo, chantier, "Gamma")
    assert chantier("order", "after", rel, "--remove", b)[0] == 0
    code, _, err = chantier("order", "mode", "--note", "stack")
    assert code == 0, err
    assert [x.id for x in chain(loaded(repo))] == [a, c, rel, b]
