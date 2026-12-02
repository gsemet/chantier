"""What a release waits for changes until it acts, not until it starts: what acting is, the
refusal and its routes once it has, the line `order add` prints, a CR that already stands on the
release, the relay line, and a stack's or a series' release following its waits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, events
from conftest import Chantier
from release_world import PR, after, join, releases_after, untouched
from test_batch_end import cr, patch
from test_release_order import entry, loaded, stacked

from chantier.core.errors import EXIT_PRECONDITION
from chantier.core.repo import Repo
from chantier.stacks import in_order, stack_base

RELAY = "has started: the steering session relays the new wait to its Driver"
ACTED = "has started and has acted"
FORMS = (("--add", "b"), ("--remove", "a"), ("--note", "b"))


def log(repo: Path, kind: str, cr_id: str, **more: Any) -> None:
    """One line appended to the open batch's events, as a command would log it."""
    line = {"t": "2026-12-02T00:00:00Z", "actor": "driver", "kind": kind, "cr": cr_id, **more}
    with (changes(repo) / "4-batch" / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")


def log_bytes(repo: Path) -> bytes:
    return (changes(repo) / "4-batch" / "events.jsonl").read_bytes()


def started(repo: Path, rel: str, status: str = "working", **fields: Any) -> None:
    patch(repo, rel, status=status, attempts=1, **fields)


# each act: the entry's fields it sets, the events it logs, the words its refusal names it by
ACTS: dict[str, tuple[dict[str, Any], list[tuple[str, dict[str, Any]]], str]] = {
    "pr": ({"pr": PR}, [], f"PR {PR}"),
    "ship": ({}, [("ship", {"head": "abc"}), ("ship", {"head": "def"})], "pushed branch {b}"),
    "push": ({}, [("push", {"head": "abc", "branch": "{b}"})] * 2, "pushed branch {b}"),
    "approval": ({"approvals": ["tag v1"]}, [], "approval: tag v1"),
    "procedure": ({"procedure": "run it"}, [], "procedure word: run it"),
    "go": ({}, [("release-go", {"action": "tag v1", "result": "go"})], "go: tag v1"),
    "published": ({}, [("release-published", {"note": "v1"})], "published: v1"),
    "merged": ({"merged_pr": PR}, [], f"merged: {PR}"),
}


def act(repo: Path, rel: str, kind: str) -> str:
    """Give the started release one act; the words its refusal names it by."""
    branch = cr(repo, rel).get("branch") or "?"
    fields, logged, words = ACTS[kind]
    if fields:
        patch(repo, rel, **fields)
    for event, more in logged:
        log(repo, event, rel, **{k: v.format(b=branch) for k, v in more.items()})
    return words.replace("{b}", branch)


UNDONE = {"go", "published", "merged"}
EDITS = 4  # the edits of the relay test, one `depends` event each


@pytest.mark.parametrize(
    "kind", ["pr", "ship", "push", "approval", "procedure", "go", "published", "merged"]
)
def test_a_release_that_has_acted_keeps_its_waits(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    (a, b), rel = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "after", rel, "--remove", b)[0] == 0
    started(repo, rel, status="blocked")
    words = act(repo, rel, kind)
    before, log_before = untouched(repo), log_bytes(repo)
    ids = {"a": a, "b": b}
    for form, ref in FORMS:
        code, _, err = chantier("order", "after", rel, form, ids[ref])
        assert code == EXIT_PRECONDITION and f"{rel} {ACTED} (" in err, err
        assert words in err and "changed only before it acts. Left: " in err
        route = "order abandon" if kind in UNDONE else "order drop"
        assert f"`{route} {rel} --note" in err
        assert err.count(f"`order drop {rel}") + err.count(f"`order abandon {rel}") == 1
    assert untouched(repo) == before and log_bytes(repo) == log_before
    assert cr(repo, rel).get("approvals", []) == (["tag v1"] if kind == "approval" else [])
    assert cr(repo, rel).get("procedure") == ("run it" if kind == "procedure" else None)


@pytest.mark.parametrize("kind", ["pr", "go"])
def test_the_refusal_names_each_route_as_its_command_takes_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    started(repo, rel, pr=PR)  # a recorded PR and a live Driver
    if kind == "go":
        log(repo, "release-go", rel, action="tag v1", result="go")
    verb, other = ("drop", "abandon") if kind == "pr" else ("abandon", "drop")
    route = ("order drop", "--note trash") if kind == "pr" else ("order abandon", "--note gone")
    code, _, err = chantier("order", "after", rel, "--remove", a)
    assert code == EXIT_PRECONDITION
    assert f"{route[0]} {rel} --note" in err and f"`order {other} {rel}" not in err
    assert "taken once its Driver has handed it back" in err
    assert (f"a drop is refused while its PR {PR} is open" in err) == (kind == "pr")
    code, _, err = chantier(*route[0].split(), rel, *route[1].split())
    assert (
        code == EXIT_PRECONDITION and f"{verb} is taken once its Driver has handed it back" in err
    )
    patch(repo, rel, status="ready")
    code, _, err = chantier("order", "after", rel, "--remove", a)
    assert code == EXIT_PRECONDITION and "taken once its Driver" not in err
    tail = "joins again with `order add --release`" if kind == "pr" else "stays until released"
    assert tail in err
    code, _, err = chantier(*route[0].split(), rel, *route[1].split())
    assert code == 0, err


@pytest.mark.parametrize("kind", ["grant", "refused-go"])
def test_a_release_with_nothing_spent_takes_the_edit_once_started(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    (a, b), rel = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    started(repo, rel)
    if kind == "grant":
        patch(repo, rel, grant={"autonomous": 1, "published": 0, "fixes": True})
    else:
        log(repo, "release-go", rel, action="tag v1", result="budget")
    assert chantier("order", "after", rel, "--remove", b)[0] == 0
    assert after(repo, rel) == [a]
    assert chantier("order", "after", rel, "--note", f"{a},{b}")[0] == 0
    assert after(repo, rel) == [a, b]


def test_a_release_not_started_loses_its_word_and_a_leaving_one_is_refused(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (_, b), rel = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "after", rel, "--remove", b)[0] == 0
    patch(repo, rel, procedure="run it")
    assert chantier("order", "after", rel, "--add", b)[0] == 0
    assert cr(repo, rel).get("procedure") is None
    started(repo, rel, left_to="trash")
    before = untouched(repo)
    code, _, err = chantier("order", "after", rel, "--remove", b)
    assert code == EXIT_PRECONDITION and f"{rel} has started:" in err and ACTED not in err
    assert untouched(repo) == before


@pytest.mark.parametrize("case", ["line", "depends", "acted"])
def test_order_add_names_the_edit_for_a_started_release(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    (a, b), rel = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "after", rel, "--remove", b)[0] == 0
    started(repo, rel, status="blocked")
    if case == "acted":
        patch(repo, rel, approvals=["tag v1"])
    late, out = join(repo, chantier, "Late", depends=(b,) if case == "depends" else ())
    text = "\n".join(out)
    assert after(repo, rel) == [a]
    if case == "depends":
        assert f"{rel} does not wait for {late}: it depends on {b}, which {rel} does not" in text
        assert "makes it wait" not in text
        return
    line = (
        f"{rel} does not wait for {late} (it has started and has done nothing that cannot be "
        f"undone): order after {rel} --add {late} makes it wait"
    )
    assert (line in out) == (case == "line")
    if case == "acted":
        assert f"{rel} does not wait for" not in text
        return
    assert chantier("order", "after", rel, "--add", late)[0] == 0
    patch(repo, late, status="ready", pr=PR.replace("346", "347"), pr_draft=False)
    code, out, err = chantier("status")
    assert code == 0, err
    assert "do not merge" not in "\n".join(x for x in out if late in x)
    code, out, _ = chantier("judge", late, "--epoch", 1)
    assert "ready to merge" in "\n".join(out)


@pytest.mark.parametrize("mode", ["stack", "series", "parallel"])
@pytest.mark.parametrize("how", ["ranked", "start_on"])
def test_nothing_is_put_under_a_release_a_started_cr_stands_on(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str, how: str
) -> None:
    a, b, rel, c = stacked(repo, chantier, monkeypatch, mode)
    if how == "start_on":
        patch(repo, c, start_on=cr(repo, rel)["branch"])
    patch(repo, c, status="working", attempts=1)
    before, log_before = untouched(repo), log_bytes(repo)
    for form, refs in (("--add", c), ("--note", f"{a},{b},{c}")):
        code, _, err = chantier("order", "after", rel, form, refs)
        if mode == "parallel":
            assert code == 0, err
            assert chantier("order", "after", rel, "--note", f"{a},{b}")[0] == 0
            continue
        assert code == EXIT_PRECONDITION
        assert err.strip().endswith(
            f"order after: {c} has started and stands on {rel} (standing on it: {c}): nothing "
            "is put under a release that already carries a CR's commits"
        )
        assert untouched(repo) == before and log_bytes(repo) == log_before
    if mode != "parallel":
        patch(repo, c, status="queued", attempts=0)  # not started: `above` does not name it
        assert chantier("order", "after", rel, "--add", c)[0] == 0


@pytest.mark.parametrize("status", ["working", "blocked", "queued"])
def test_a_started_release_that_gains_a_wait_says_who_relays_it(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, status: str
) -> None:
    (a, b), rel = releases_after(repo, chantier, monkeypatch, "Alpha", "Beta")
    assert chantier("order", "after", rel, "--remove", b)[0] == 0
    if status != "queued":
        started(repo, rel, status=status)
    relay = f"{rel} {RELAY} (this command sends it nothing)"
    kinds = [e["kind"] for e in events(repo)]
    for args, adds in (
        (("--add", b), True),
        (("--remove", b), False),
        (("--note", f"{a},{b}"), True),
        (("--add", a), False),
    ):
        code, out, err = chantier("order", "after", rel, *args)
        assert code == 0, err
        assert out.count(relay) == (1 if adds and status != "queued" else 0), out
    new = [e["kind"] for e in events(repo)][len(kinds) :]
    assert new.count("depends") == EDITS and set(new) == {"depends", "order"}, new
    journal = changes(repo) / "4-batch" / "forge-journal.jsonl"
    assert not journal.exists() or "msg@1" not in journal.read_text("utf-8")


@pytest.mark.parametrize("mode", ["stack", "series", "parallel"])
def test_a_started_release_in_an_order_follows_its_waits(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    a, b, rel, c = stacked(repo, chantier, monkeypatch, mode)
    for cr_id in (a, b, c):
        patch(repo, cr_id, stacked=True)
    here = Repo.find(repo)
    d = loaded(repo)
    if mode != "parallel":
        assert [x.id for x in in_order(d)] == [a, b, rel, c]
        assert stack_base(d, entry(d, rel), here, planned=True) == entry(d, b).branch
    code, out, err = chantier("order", "after", rel, "--add", c)
    assert code == 0, err
    follow = [x for x in out if "place and base follow its waits" in x]
    if mode == "parallel":
        assert follow == []
        return
    d = loaded(repo)
    assert follow == [
        f"{rel}'s place and base follow its waits: it now stands on {entry(d, c).branch}; the "
        "stack driver restacks it (`help stack-restack`)"
    ]
    assert out.index(follow[0]) > next(i for i, x in enumerate(out) if RELAY in x)
    assert rel in [e for e in events(repo) if e["kind"] == "depends"][-1].get("moved", [])
    assert stack_base(d, entry(d, rel), here, planned=True) == entry(d, c).branch
    assert [x.id for x in in_order(d)] == [a, b, c, rel]
    assert chantier("order", "after", rel, "--remove", c)[0] == 0
    d = loaded(repo)
    assert [x.id for x in in_order(d)] == [a, b, rel, c]
    assert stack_base(d, entry(d, rel), here, planned=True) == entry(d, b).branch
    if mode == "stack":  # a CR with a PR moved across the release owes its restack
        patch(repo, b, status="ready", attempts=1, pr=PR)
        assert chantier("order", "after", rel, "--remove", b)[0] == 0
        out = chantier("next", "--epoch", 1)[1]
        assert f"restack owed: {b} moved across {rel}" in "\n".join(out)


def test_order_hold_of_a_release_is_still_refused(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (_,), rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    started(repo, rel)
    before = untouched(repo)
    code, _, err = chantier("order", "hold", rel)
    assert code == EXIT_PRECONDITION and "the release stays above the CRs it waits for" in err
    assert untouched(repo) == before
