"""`order after`: --note replaces, --add and --remove change one entry; a ref is an id, a slug or a
path. On a prepared record of three queued CRs A, B, C, with B after A."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import Chantier
from release_world import join

from chantier import rails, rails_proven
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.status.words import takeable

World = tuple[str, str, str, str, str]  # A, B, C, the slug of C, the path of C


@pytest.fixture
def world(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> World:
    a, b, c = open_batch(repo, chantier, monkeypatch, "Alpha", "Beta", "Gamma")
    code, _, err = chantier("order", "after", b, "--note", a)
    assert code == 0, err
    path = next(x["path"] for x in record(repo)["crs"] if x["id"] == c)
    return a, b, c, path.rsplit("/", 1)[1].split("-", 1)[1], path


def after_of(repo: Path, cr: str) -> list[str]:
    after: list[str] = next(x for x in record(repo)["crs"] if x["id"] == cr).get("after", [])
    return after


def last_note(repo: Path) -> str:
    return str(record(repo)["orders"][-1]["note"])


Case = tuple[str, Callable[[World], tuple[str, ...]], list[int], str]
# (name, args after `order after`, indexes of A, B, C kept in the list, the printed line)
CASES: list[Case] = [
    ("add-id", lambda w: (w[1], "--add", w[2]), [0, 2], "now waits for {0}, {2}"),
    ("add-known", lambda w: (w[1], "--add", w[0]), [0], "now waits for {0} (unchanged)"),
    ("remove", lambda w: (w[1], "--remove", w[0]), [], "{1} waits for nothing"),
    ("remove-absent", lambda w: (w[1], "--remove", w[2]), [0], "now waits for {0} (unchanged)"),
    ("add-slug", lambda w: (w[1], "--add", w[3]), [0, 2], "now waits for {0}, {2}"),
    ("add-ready-path", lambda w: (w[1], "--add", f"3-ready/{w[3]}"), [0, 2], "{2}"),
    ("add-batch-path", lambda w: (w[1], "--add", w[4]), [0, 2], "{2}"),
    ("add-number", lambda w: (w[1], "--add", w[2].removeprefix("CR-")), [0, 2], "{2}"),
    ("target-slug", lambda w: (w[3], "--add", w[0]), [], ""),
    ("note-slug", lambda w: (w[1], "--note", w[3]), [2], "now waits for {2}"),
    ("note-none", lambda w: (w[1], "--note", "-"), [], "waits for nothing"),
]


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_each_form_leaves_the_list_and_the_order_it_should(
    repo: Path, chantier: Chantier, world: World, case: Case
) -> None:
    name, args, kept, line = case
    a, b, c = world[:3]
    target = args(world)[0]
    code, out, err = chantier("order", "after", *args(world))
    assert code == 0, err
    if name == "target-slug":  # the target is C itself: the slug of C waits for A
        target_id, kept = c, [0]
    else:
        target_id = b
    ids = [a, b, c]
    assert after_of(repo, target_id) == [ids[i] for i in kept], target
    note = ", ".join(ids[i] for i in kept) or "-"
    assert last_note(repo) == note
    assert out[0].startswith(f"[site-manager→foreman] order O-2: after {target_id} {note}")
    assert line.format(*ids) in "\n".join(out)


@pytest.mark.parametrize("ref", ["CR-999", "no-such-slug"])
def test_an_unknown_ref_is_refused_naming_the_forms(
    repo: Path, chantier: Chantier, world: World, ref: str
) -> None:
    code, _, err = chantier("order", "after", world[1], "--add", ref)
    assert code == EXIT_PRECONDITION and ref in err
    assert "its id" in err and "folder slug" in err and "path" in err
    assert after_of(repo, world[1]) == [world[0]]


def test_a_cycle_is_refused_and_the_list_is_untouched(
    repo: Path, chantier: Chantier, world: World
) -> None:
    code, _, err = chantier("order", "after", world[0], "--add", world[1])
    assert code == EXIT_PRECONDITION and "cycle" in err
    assert after_of(repo, world[0]) == []


@pytest.mark.parametrize(
    "args",
    [
        ("B", "--note", "x", "--add", "y"),
        ("B",),
        ("B", "--add", ""),
        ("B", "--note", "-", "--remove", "y"),
    ],
)
def test_the_three_forms_are_exclusive(
    chantier: Chantier, world: World, args: tuple[str, ...]
) -> None:
    given = tuple(world[1] if x == "B" else x for x in args)
    code, _, err = chantier("order", "after", *given)
    assert code == EXIT_USAGE and "--add" in err and "--remove" in err and "--note" in err


@pytest.mark.parametrize("flag", ["--add", "--remove"])
def test_add_and_remove_belong_to_after_alone(chantier: Chantier, world: World, flag: str) -> None:
    code, _, err = chantier("order", "note", world[1], flag, world[0])
    assert code == EXIT_USAGE and "order after" in err


def test_two_crs_sharing_a_slug_are_refused_with_both_ids(
    repo: Path, chantier: Chantier, world: World
) -> None:
    data = record(repo)
    by_id = {x["id"]: x for x in data["crs"]}
    by_id[world[2]]["path"] = (
        "4-batch/1-pending/9-" + by_id[world[0]]["path"].rsplit("/", 1)[1].split("-", 1)[1]
    )
    write_record(repo, data)
    slug = by_id[world[0]]["path"].rsplit("/", 1)[1].split("-", 1)[1]
    code, _, err = chantier("order", "after", world[1], "--add", slug)
    assert code == EXIT_PRECONDITION and world[0] in err and world[2] in err


@pytest.mark.parametrize("through", [False, True], ids=["directly", "through-another"])
@pytest.mark.parametrize("flag", ["--add", "--note"])
def test_a_waited_crs_new_dependency_is_one_the_release_waits_for(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, flag: str, through: bool
) -> None:
    a, b, c = open_batch(repo, chantier, monkeypatch, "Alpha", "Beta", "Gamma")
    rel, _ = join(repo, chantier, "Release", "--release")
    assert chantier("order", "after", rel, "--remove", c)[0] == 0
    if through:  # B depends on the left-out C: A reaches it through B
        assert chantier("order", "after", rel, "--remove", b)[0] == 0
        assert chantier("order", "after", b, "--note", c)[0] == 0
        assert chantier("order", "after", rel, "--add", f"{b},{c}")[0] == 0
        assert chantier("order", "after", rel, "--remove", f"{b},{c}")[0] == 0
    dep = b if through else c
    before = record(repo)
    code, _, err = chantier("order", "after", a, flag, dep)
    assert code == EXIT_PRECONDITION
    assert f"{rel} waits for {a}, which would depend on {dep if not through else b}" in err
    assert record(repo) == before


SHA, NEW = "a" * 40, "b" * 40


def said(kind: str, **kw: Any) -> EventRecord:
    return EventRecord(t="2030-01-01T10:00:00Z", actor="driver", kind=kind, cr="CR-1", **kw)


def note(text: str) -> EventRecord:
    return said("note", note=text)


ROUND = said("round", round=1)
PUSH = said("push", head=SHA)
VERIFIED = said("verdict", result="VERIFIED", head=SHA)
APPROVED = note("r1 inspector approved at aaaaaaa")
PROVEN = [ROUND, PUSH, VERIFIED, APPROVED]
CARRIED = [
    ROUND,
    said("verdict", result="VERIFIED", head=NEW),
    PUSH,
    said("carry", head=SHA, verdict_from=NEW),
    note("move bbbbbbb..aaaaaaa (restack) inspector approved at aaaaaaa"),
]
REL = {"kind": "release"}
HANDED = {"order": "O-1", "t": "2030-01-01T09:00:00Z", "from_status": "working"}
CHAINED: list[tuple[str, dict[str, Any], list[EventRecord], dict[str, Any], bool]] = [
    # (name, the CR below, its events, the waiter, met)
    ("working", {}, PROVEN, {}, True),
    ("blocked", {"status": "blocked"}, PROVEN, {}, True),
    ("carried", {}, CARRIED, {}, True),
    ("no-approval", {}, PROVEN[:-1], {}, False),
    ("no-verdict", {}, [ROUND, PUSH, APPROVED], {}, False),
    ("refused", {}, [*PROVEN, said("verdict", result="NOT VERIFIED", head=SHA)], {}, False),
    ("pushed-since", {}, [*PROVEN, said("push", head=NEW)], {}, False),
    ("new-round", {}, [*PROVEN, said("round", round=2)], {}, False),
    ("parked", {"status": "blocked", "parked": "2030-01-01T09:00:00Z"}, PROVEN, {}, False),
    ("held", {"status": "blocked", "held": "O-1"}, PROVEN, {}, False),
    ("handed-over", {"status": "blocked", "handover": HANDED}, PROVEN, {}, False),
    ("cancelled", {"status": "cancelled"}, PROVEN, {}, False),
    ("release", {}, PROVEN, REL, False),
]


@pytest.mark.parametrize(
    ("below", "told", "waiter", "met"), [c[1:] for c in CHAINED], ids=[c[0] for c in CHAINED]
)
def test_a_chained_cr_starts_on_one_approved_and_verified_at_its_pushed_head(
    below: dict[str, Any], told: list[EventRecord], waiter: dict[str, Any], met: bool
) -> None:
    one = CrEntry(**{"id": "CR-1", "status": "working", "order": 1, "pr": "u/1", **below})
    two = CrEntry(id="CR-2", status="queued", order=2, after=["CR-1"], **waiter)
    d = BatchRecord(id="batch-01", mode="parallel", status="running", slots=2, crs=[one, two])
    proved = rails_proven.proven(d, told)
    assert (not rails.unmet(d, two, proved)) is met
    assert ("CR-2" in [t.cr for t in takeable(d, told)]) is met


@pytest.mark.parametrize("between", [False, True], ids=["it-is-the-predecessor", "another-is"])
def test_in_series_the_verified_one_is_not_met_as_the_predecessor(between: bool) -> None:
    one = CrEntry(id="CR-1", status="working", order=1, pr="u/1")
    crs = [one, CrEntry(id="CR-2", status="queued", order=3, after=["CR-1"])]
    if between:  # CR-3, handed back ready, is the predecessor: CR-1 is met through `after` alone
        crs.insert(1, CrEntry(id="CR-3", status="ready", order=2, pr="u/3"))
    d = BatchRecord(id="batch-01", mode="series", status="running", slots=2, crs=crs)
    proved = rails_proven.proven(d, PROVEN)
    assert proved == {"CR-1"}
    assert rails.unmet(d, crs[-1], proved) == ([] if between else ["CR-1 working"])
    assert ("CR-2" in [t.cr for t in takeable(d, PROVEN)]) is between


def test_take_accepts_the_chained_cr_on_the_branch_of_the_verified_one(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b = open_batch(
        repo, chantier, monkeypatch, "Alpha", "Beta", args=("--mode", "stack", "--slots", 2)
    )
    assert chantier("order", "after", b, "--note", a)[0] == 0
    assert chantier("take", a, "--epoch", 1)[0] == 0
    code, _, err = chantier("take", b, "--epoch", 1)
    assert code == EXIT_PRECONDITION and "approved and verified at its pushed head" in err
    data = record(repo)
    data["crs"][0].update(pr="https://example.invalid/pr/1", head=SHA)
    write_record(repo, data)
    with (repo / ".agents" / "changes" / "4-batch" / "events.jsonl").open("a") as f:
        for e in PROVEN:
            f.write(e.model_copy(update={"cr": a}).model_dump_json(exclude_none=True) + "\n")
    code, out, err = chantier("take", b, "--epoch", 1)
    assert code == 0, err
    line = next(x for x in out if x.startswith("worktree: "))
    assert f" base {record(repo)['crs'][0]['branch']};" in line
