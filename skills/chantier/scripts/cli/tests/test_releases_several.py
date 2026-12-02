"""Several releases in one batch: adding them, what each waits for as CRs arrive, `order after`
on a release, the dependency rule, one release at a time and "do not merge" while one runs."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import changes, open_batch
from conftest import Chantier
from release_world import PR, after, join, release, releases_after, untouched
from test_batch_end import patch
from test_release_waits_edit import log

from chantier.core.errors import EXIT_PRECONDITION


def test_a_second_release_waits_for_the_first_which_does_not_wait_for_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a, b), first = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    second = release(repo, chantier, "Release two")
    assert after(repo, first) == [a, b]
    assert after(repo, second) == [a, b, first]


def reading(rel: str, cr_id: str) -> str:
    """The reading of a ready CR a running release does not wait for."""
    return f"{rel} does not wait for it: order after {rel} --add {cr_id}"


def lines_of(chantier: Chantier, cr_id: str) -> tuple[str, str]:
    """The `handed back:` line `status` prints for the CR, and its `judge` ask."""
    code, out, err = chantier("status")
    assert code == 0, err
    shown = "\n".join(x for x in out if x.startswith("handed back:") and cr_id in x)
    code, out, err = chantier("judge", cr_id, "--epoch", 1)
    return shown, "\n".join(out)


@pytest.mark.parametrize("case", ["edit", "two", "acted"])
def test_a_cr_added_after_a_release_started_is_the_later_ones_and_waits_to_be_merged(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha")
    second = release(repo, chantier, "Release two")
    patch(repo, first, status="working", attempts=1)
    late, _ = join(repo, chantier, "Late")
    assert after(repo, first) == [a]
    assert after(repo, second) == [a, first, late]
    patch(repo, late, status="ready", pr=PR, pr_draft=False)
    want = f"do not merge: {reading(first, late)}"
    if case == "two":  # a second running release that does not wait for it either
        patch(repo, second, status="working", attempts=1, after=[a, first])
        want += f"; {reading(second, late)}"
    if case == "acted":  # the reading names the command whatever the release did
        log(repo, "release-go", first, action="tag v1", result="go")
    shown, ask = lines_of(chantier, late)
    assert want in shown and want in ask
    assert "waits for" not in shown + ask
    if case != "edit":
        return
    code, _, err = chantier("order", "after", first, "--add", late)
    assert code == 0, err
    shown, ask = lines_of(chantier, late)
    assert "do not merge" not in shown + ask and "ready to merge" in ask


def test_what_a_release_waits_for_changes_until_it_acts(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a, b), first = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "after", first, "--remove", b)[0] == 0
    late, _ = join(repo, chantier, "Late")
    assert after(repo, first) == [a, late], "an arrival keeps the earlier --remove"
    assert chantier("order", "after", first, "--add", b)[0] == 0
    assert after(repo, first) == [a, late, b]
    assert chantier("order", "after", first, "--note", a)[0] == 0
    assert after(repo, first) == [a]
    other, _ = join(repo, chantier, "Other")
    assert after(repo, first) == [a, other], "a replaced list is added to as well"
    patch(repo, first, status="working", attempts=1)  # started, nothing done: still editable
    for args, waits in (
        (("--add", b), [a, other, b]),
        (("--remove", a), [other, b]),
        (("--note", f"{a},{b}"), [a, b]),
    ):
        code, _, err = chantier("order", "after", first, *args)
        assert code == 0, err
        assert after(repo, first) == waits
    last, _ = join(repo, chantier, "Last")
    assert after(repo, first) == [a, b], "a started release gets nothing by itself"
    assert chantier("order", "after", first, "--add", last)[0] == 0
    assert after(repo, first) == [a, b, last]


@pytest.mark.parametrize(
    ("args", "words"),
    [
        (("second", "--remove", "first"), "releases run one at a time"),
        (("second", "--note", "a"), "releases run one at a time"),
        (("first", "--add", "second"), "was added after"),
        (("a", "--add", "first"), "a CR does not wait for a release"),
    ],
    ids=["remove-earlier", "replace-earlier-away", "add-later", "cr-waits-for-release"],
)
def test_releases_keep_the_order_they_were_added_in(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    args: tuple[str, str, str],
    words: str,
) -> None:
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha")
    ids = {"a": a, "first": first, "second": release(repo, chantier, "Release two")}
    before = untouched(repo)
    code, _, err = chantier("order", "after", ids[args[0]], args[1], ids[args[2]])
    assert code == EXIT_PRECONDITION and words in err
    assert untouched(repo) == before


def test_a_release_runs_once_the_one_before_it_has_finished(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha")
    second = release(repo, chantier, "Release two")
    patch(repo, a, status="merged")
    patch(repo, first, status="ready", pr=PR, attempts=1)
    code, _, err = chantier("take", second, "--epoch", 1)
    assert code == EXIT_PRECONDITION and f"{second} waits for {first} ready" in err
    assert "released, dropped or abandoned" in err
    patch(repo, first, status="merged")
    code, _, err = chantier("take", second, "--epoch", 1)
    assert code == 0, err


@pytest.mark.parametrize("form", ["--remove", "--note"])
def test_a_change_that_parts_a_cr_from_its_dependency_is_refused(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    (base,) = open_batch(repo, chantier, monkeypatch, "Base")
    top, _ = join(repo, chantier, "Top", depends=(base,))
    first = release(repo, chantier, "Release one")
    before = untouched(repo)
    code, _, err = chantier("order", "after", first, form, base if form == "--remove" else top)
    assert code == EXIT_PRECONDITION
    assert f"{first} would wait for {top} and not for {base}, which {top} depends on" in err
    assert untouched(repo) == before


@pytest.mark.parametrize("returning", [False, True], ids=["arriving", "returning"])
def test_a_cr_depending_on_one_a_release_leaves_out_is_left_out_of_it_alone(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, returning: bool
) -> None:
    (base, other), first = releases_after(repo, chantier, monkeypatch, "Base", "Other")
    second = release(repo, chantier, "Release two")
    assert chantier("order", "after", first, "--remove", base)[0] == 0
    top, out = join(repo, chantier, "Top", depends=(base,))
    if returning:
        assert chantier("order", "drop", top, "--note", "ready")[0] == 0
        (folder,) = (changes(repo) / "3-ready").iterdir()
        code, out, err = chantier("order", "add", "--note", folder)
        assert code == 0, err
    assert after(repo, first) == [other]
    assert after(repo, second) == [base, other, first, top]
    line = f"{first} does not wait for {top}: it depends on {base}, which {first} does not wait for"
    assert line in "\n".join(out)


def test_a_cr_taken_out_of_a_running_releases_waits_reads_draft_and_do_not_merge(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (_, b), first = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "after", first, "--remove", b)[0] == 0
    patch(repo, first, status="working", attempts=1)
    patch(repo, b, status="ready", pr=PR, pr_draft=False)
    code, out, err = chantier("status")
    assert code == 0, err
    (line,) = [x for x in out if x.startswith("handed back:") and b in x]
    assert "PR in draft" in line and f"do not merge: {reading(first, b)}" in line
    code, out, _ = chantier("judge", b, "--epoch", 1)
    ask = "\n".join(out)
    assert "PR in draft" in ask and f"do not merge: {reading(first, b)}" in ask
    assert "ready to merge" not in ask and "waits for" not in line + ask
