"""A stack delivered `final` (CR-597): the one predicate for the ask (`stack_final`), what
`next`, `judge`, `asks`, the shape line and `status` read from it, and the commands that set it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import batch_of, changes, events, host, open_batch, record, write_record
from conftest import Chantier
from test_driver_prompt import brief_path
from test_stack_first_ready import DRAFT, PR, READY, REPO, T0, T1, T2, ask, back, batch

from chantier.commands.judge import _final_clauses
from chantier.core.errors import EXIT_USAGE
from chantier.core.repo import Repo
from chantier.stack_final import holds, mark, reading
from chantier.stack_shape import shape_line
from chantier.stack_upkeep import status_lines
from chantier.stack_words import CONTINUOUS, FINAL, delivery_of, is_final
from chantier.status.due import stack_judges
from chantier.status.write import write_batch

ARGPARSE_EXIT = 2
SHAPES = 2  # the `status --refresh` line and the Foreman's brief
FINAL_ = {"delivery": FINAL}
S = {**READY, "stacked": True}  # in the stack already: no `take stack` owed
LAST = {"status": "queued", "pr": None}  # a CR not started, with no PR


def blocked(reason: str) -> dict[str, Any]:
    return {"status": "blocked", "pr": None, "blocked_reason": reason}


# (id, the CRs, the fields, the asks, the events, whether the ask is due)
CASES: list[Any] = [
    ("complete", [S, S], {}, [], [back(1, T0), back(2, T0)], True),
    ("a CR working", [READY, {"status": "working", "pr": None}], {}, [], [back(1, T0)], False),
    ("a CR can start", [READY, LAST], {"slots": 1}, [], [back(1, T0)], False),
    ("no slots: nothing can move", [READY, LAST], {"slots": 0}, [], [back(1, T0)], True),
    ("budget spent", [READY, LAST], {"slots": 1, "budget_usd": 1, "spent_usd": 2}, [], [], True),
    ("blocked on a question", [READY, blocked("question: which?")], {}, [], [back(1, T0)], True),
    ("blocked, waits on its way", [READY, blocked("waits: CI")], {}, [], [back(1, T0)], False),
    ("blocked, to take back", [READY, blocked("unheld: the user")], {}, [], [back(1, T0)], False),
    ("a stack driver", [S, S], {"stack_agent": "s"}, [], [back(1, T0), back(2, T0)], False),
    (
        "asked in full: nothing new",
        [S, S],
        {},
        [ask("stack-ready-to-merge CR-1=x CR-2=y")],
        [back(1, T0), back(2, T0)],
        False,
    ),
    (
        "a marked ask names nothing",
        [S, S],
        {},
        [ask(f"stack-ready-to-merge CR-1=x {mark(['CR-2'])}")],
        [back(1, T0), back(2, T0)],
        True,
    ),
    (
        "an earlier partial ask, a CR to name",
        [S, S],
        {},
        [ask("stack-ready-to-merge CR-1=x")],
        [back(1, T0), back(2, T1)],
        True,
    ),
    ("a take stack owed", [READY, READY], {}, [], [back(1, T0), back(2, T0)], False),
    ("a parallel batch", [S, S], {"mode": "parallel"}, [], [back(1, T0)], False),
]


@pytest.mark.parametrize(
    ("crs", "fields", "asks", "evs", "due"), [x[1:] for x in CASES], ids=[x[0] for x in CASES]
)
def test_the_final_ask_is_due_once_the_stack_is_complete_or_nothing_can_move(
    crs: list[dict[str, Any]],
    fields: dict[str, Any],
    asks: list[Any],
    evs: list[Any],
    due: bool,
) -> None:
    d = batch(crs, asks=asks, **{"delivery": FINAL, "slots": 0, **fields})
    items = stack_judges(REPO, d, evs)
    assert reading(REPO, d, evs).due is due and len(items) == int(due)
    if due:
        assert "left out" in items[0].text or reading(REPO, d, evs).complete


def test_the_default_reads_continuous_and_changes_nothing() -> None:
    d = batch([DRAFT, READY])
    assert (delivery_of(d), is_final(d), holds(d, [back(2, T0)])) == (CONTINUOUS, False, False)
    assert [x.kind for x in stack_judges(REPO, d, [back(2, T0)])] == ["judge"]
    assert not is_final(batch([READY], delivery=FINAL, mode="parallel"))


def test_a_ready_cr_asks_again_after_a_new_hand_back_once_due() -> None:
    d = batch([S, S], delivery=FINAL, asks=[ask("stack-ready-to-merge CR-1=x CR-2=y", T1)])
    assert stack_judges(REPO, d, [back(1, T0), back(2, T0)]) == []
    assert len(stack_judges(REPO, d, [back(1, T0), back(2, T0), back(2, T2)])) == 1


def test_a_cr_left_out_is_named_with_why() -> None:
    d = batch([READY, blocked("question: which?")], delivery=FINAL, slots=0)
    [item] = stack_judges(REPO, d, [back(1, T0)])
    assert "left out: CR-2 blocked: question: which?" in item.text


def test_judge_words_no_ask_for_a_ready_cr_while_not_due() -> None:
    d = batch([READY, {"status": "working", "pr": None}], delivery=FINAL)
    assert not holds(d, [back(1, T0)])
    assert [x.text for x in stack_judges(REPO, d, [back(1, T0)])] == []


@pytest.mark.parametrize(
    ("fields", "held", "want"),
    [
        ({"delivery": FINAL}, False, "held until the stack's one ask"),
        ({"delivery": FINAL}, True, "delivery: final"),
        ({}, False, ""),
    ],
    ids=["final, not due", "final, due", "continuous"],
)
def test_the_shape_line_holds_the_alone_ask_only_until_the_one_ask(
    fields: dict[str, Any], held: bool, want: str
) -> None:
    line = " ".join(shape_line(batch([DRAFT, READY], **fields), held))
    assert (want in line) if want else ("held until" not in line and "delivery: final" not in line)


# -- the commands ------------------------------------------------------------------------------


def test_open_and_order_set_the_delivery_both_ways(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack"))
    assert record(repo).get("delivery") is None
    assert "stack delivery: continuous-stack" in " ".join(chantier("status")[1])
    code, out, err = chantier("order", "delivery", "--note", "final")
    assert code == 0, err
    assert "no further partial ask" in " ".join(out)
    assert record(repo)["delivery"] == "final"
    assert "stack delivery: final (one ask when the stack is complete" in " ".join(
        chantier("status")[1]
    )
    mark_ = [e for e in events(repo) if e["kind"] == "delivery"]
    assert (mark_[-1]["delivery"], mark_[-1]["previous"]) == ("final", "continuous-stack")
    log = len(events(repo))
    code, out, err = chantier("order", "delivery", "--note", "final")  # in force: nothing recorded
    assert code == 0 and "already delivers final" in " ".join(out) and len(events(repo)) == log
    code, out, err = chantier("order", "delivery", "--note", "continuous-stack")
    assert code == 0 and record(repo)["delivery"] == "continuous-stack"
    chantier("order", "mode", "--note", "parallel")
    assert record(repo)["delivery"] == "continuous-stack"  # `order mode` keeps it
    assert "stack delivery" not in " ".join(chantier("status")[1])  # none on a parallel batch


@pytest.mark.parametrize("word", ["fast", "-", ""])
def test_a_wrong_delivery_is_a_usage_error_and_nothing_is_written(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, word: str
) -> None:
    open_batch(repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack"))
    path = changes(repo) / "4-batch" / "batch.json"
    before = (path.read_bytes(), len(events(repo)))
    code, _, err = chantier("order", "delivery", "--note", word)
    assert code == EXIT_USAGE and "continuous-stack" in err and "final" in err
    assert (path.read_bytes(), len(events(repo))) == before


def test_open_takes_the_delivery_and_refuses_another_word(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack", "--delivery", FINAL))
    assert record(repo)["delivery"] == FINAL
    with pytest.raises(SystemExit) as refused:
        chantier("open", "x", "--delivery", "fast")
    assert refused.value.code == ARGPARSE_EXIT


def test_judge_and_asks_hold_a_partial_ask_while_not_due(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b = open_batch(
        repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack", "--delivery", FINAL)
    )
    data = record(repo)
    data["crs"][0].update(status="ready", pr="https://github.com/o/r/pull/1", pr_draft=False)
    data["crs"][0]["pr_base"] = "main"
    data["crs"][1]["status"] = "working"
    write_record(repo, data)
    line = {"t": T0, "actor": "driver", "kind": "handback", "cr": a, "result": "ready"}
    with (changes(repo) / "4-batch" / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    code, out, err = chantier("judge", a, "--epoch", 1, "--record", "the user said so")
    assert code == 0, err
    assert out[0].startswith("no ask:") and "still to come" in out[0] and not record(repo)["asks"]
    code, out, err = chantier("asks", f"ready-to-merge {a} https://github.com/o/r/pull/1")
    assert code == 0, err
    assert "delivery final, not due; to come: " + b in record(repo)["asks"][0]["text"]
    assert any("on the user's word or a `deliver by` time" in x for x in out)


# -- releases: the part under one, the PRs above it, what is left out -----------------------------

NOW = "2026-12-01T11:00:00Z"
REL: dict[str, Any] = {  # CR-2: a release that runs, and waits for CR-1 only
    **{"kind": "release", "status": "blocked", "blocked_reason": "merge: the user", "pr": None},
    **{"attempts": 1, "after": ["CR-1"]},
}
ABOVE: dict[str, Any] = {
    **READY,
    "stacked": True,
    "pr_draft": True,
}  # CR-3: ready above it, held back as a draft
WAITS: dict[str, Any] = {"status": "queued", "pr": None, "after": ["CR-2"]}
PUBLISHED: dict[str, Any] = {
    **REL,
    "status": "merged",
}  # CR-2 has ended: CR-3 leaves the chain's draft
SENT = "stack-ready-to-merge CR-1=x after CR-2 is published: CR-3=y"
AFTER = f"after CR-2 is published: CR-3={PR}3"
BACK = [back(1, T0), back(3, T0)]


def read(
    crs: list[dict[str, Any]], evs: list[Any], asks: list[Any] | None = None, **fields: Any
) -> tuple[list[str], list[str], list[str]]:
    """The `due:` items, the `status` stack lines and the `judge` clauses of one world."""
    d = batch(crs, delivery=FINAL, asks=asks or [], **fields)
    return (
        [x.text for x in stack_judges(REPO, d, evs)],
        status_lines(REPO, d, evs, NOW),
        _final_clauses(REPO, d, evs),
    )


def test_a_release_that_can_still_start_asks_nothing() -> None:
    free = {"kind": "release", "status": "queued", "pr": None, "attempts": 0, "after": ["CR-1"]}
    assert read([S, free, WAITS], [back(1, T0)], slots=1)[0] == []


def test_the_part_under_a_release_is_due_when_what_is_above_waits_for_its_end() -> None:
    items, lines, clauses_ = read([S, REL, WAITS], [back(1, T0)], slots=1)
    assert len(items) == 1 and items[0].startswith("CR-1 handed back")
    assert "left out: CR-2 blocked: merge: the user; CR-3 waits for CR-2" in items[0]
    assert clauses_ == [items[0].split("; ", 1)[1]]
    assert "merge CR-1 " in lines[0] and "after" not in " ".join(lines)


def test_ready_prs_above_a_running_release_are_listed_for_after_its_publication() -> None:
    items, lines, clauses_ = read([S, REL, ABOVE], BACK)
    assert len(items) == 1 and f"; {AFTER}" in items[0]
    assert clauses_ == [AFTER, "left out: CR-2 blocked: merge: the user"]
    assert lines[-1] == "stack: after CR-2 is published: CR-3"
    assert "merge CR-1 " in lines[0]  # the part under the release is to merge now


def test_after_an_ask_naming_them_the_publication_makes_no_second_ask() -> None:
    sent = [ask(SENT)]
    items, lines, _ = read([S, REL, ABOVE], BACK, sent)  # the ask names the part and the rest
    assert items == [] and lines[-1].startswith("stack: after CR-2 is published")
    items, lines, clauses_ = read([S, PUBLISHED, S], BACK, sent)  # published, out of draft
    assert (items, clauses_) == ([], [])
    assert lines == [
        f"stack: 2 of 2 PRs mergeable: merge CR-3 {PR}3 (the top of the mergeable part); "
        "to come: none (the record's; `forge-stack show` reads the forge)"
    ]


def test_a_cr_taken_back_and_handed_back_again_makes_one_ask_due() -> None:
    sent = [ask(SENT)]
    items, _, _ = read([S, PUBLISHED, S], [*BACK, back(3, T2)], sent)
    assert items == [
        'CR-1, CR-3 handed back stack-ready-to-merge, no ask yet (`asks "stack-ready-to-merge …"`)'
    ]


def test_a_cr_above_a_release_with_no_pr_is_left_out_not_named_for_after() -> None:
    nopr = {"status": "ready", "pr": None}
    items, lines, _ = read([S, REL, nopr], BACK)
    assert "left out: CR-2 blocked: merge: the user; CR-3 CR-2 under it is not ready" in items[0]
    assert "after" not in items[0].split("left out")[0] and "after" not in " ".join(lines)


@pytest.mark.parametrize(
    ("other", "why"),
    [
        ({"status": "ready", "held": "O-1", "pr": f"{PR}3"}, "CR-3 held (order O-1)"),
        (
            {
                "status": "blocked",
                "parked": T0,
                "blocked_reason": "parked: x",
                "pr": None,
                "waits": [{"id": "W-1", "type": "merge", "ref": "PR 9", "cleared_at": None}],
            },
            "CR-3 parked (PR 9)",
        ),
        ({**READY, "pr_draft": True, "stacked": True}, "CR-2 PR in draft, waits for its turn out"),
    ],
    ids=["held", "parked", "PR in draft"],
)
def test_a_cr_outside_the_chain_or_in_draft_is_left_out_with_why(
    other: dict[str, Any], why: str
) -> None:
    ask_ = blocked("question: which?")
    crs = [S, ask_, other] if "held" in other or "parked" in other else [S, other, ask_]
    items, _, _ = read(crs, [back(1, T0), back(2, T0)])
    assert why in items[0], items


def test_a_paused_batch_reads_like_a_running_one() -> None:
    worlds: list[Any] = [([S, S], [back(1, T0), back(2, T0)]), ([S, REL, ABOVE], BACK)]
    for crs, evs in worlds:
        assert read(crs, evs, status="paused") == read(crs, evs)


# -- what `status` and the shape line carry -------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "want"),
    [
        (
            ("--mode", "stack"),
            ("stack", "continuous-stack", "a stack of PRs, delivered continuous"),
        ),
        (("--mode", "stack", "--delivery", FINAL), ("stack", FINAL, "delivered final")),
        (("--mode", "parallel"), ("parallel", None, "independent PRs (parallel)")),
    ],
    ids=["default", "final", "parallel"],
)
def test_the_status_files_carry_the_delivery_of_a_stack_only(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    args: tuple[str, ...],
    want: tuple[str, str | None, str],
) -> None:
    mode, delivery, md = want
    open_batch(repo, chantier, monkeypatch, "A", "B", args=args)
    folder = changes(repo) / "4-batch"
    write_batch(Repo.find(repo), batch_of(repo), folder)
    view = json.loads((folder / "STATUS.json").read_text(encoding="utf-8"))
    text = (folder / "STATUS.md").read_text(encoding="utf-8")
    assert (view["mode"], view["delivery"]) == (mode, delivery)
    assert ("delivered" in text) is (delivery is not None) and md in text.replace(
        "delivered continuous-stack", "delivered continuous"
    )


@pytest.mark.parametrize("delivery", [FINAL, CONTINUOUS])
def test_the_shape_line_names_the_final_delivery_only(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, delivery: str
) -> None:
    host(monkeypatch, "claude")
    open_batch(
        repo, chantier, monkeypatch, "A", "B", args=("--mode", "stack", "--delivery", delivery)
    )
    # a wake that cannot read the spend (no transcripts here) still prints the batch's lines
    out = chantier("status", "--refresh", "--batch", record(repo)["id"], "--epoch", 1)[1]
    code, brief, err = chantier("brief", "foreman", "--epoch", "1")
    assert code == 0, err
    facts = brief_path(brief).read_text(encoding="utf-8")
    shapes = [x for x in [*out, *facts.splitlines()] if x.startswith("shape stack:")]
    assert len(shapes) == SHAPES and all(
        x.endswith("; delivery: final") is (delivery == FINAL) for x in shapes
    )
    assert any(
        x == f"stack delivery: {delivery}" or x.startswith(f"stack delivery: {delivery} (")
        for x in out
    )


@pytest.mark.parametrize("delivery", [FINAL, CONTINUOUS])
def test_the_stack_line_drops_merge_while_the_ask_is_not_due_and_returns_once_named(
    delivery: str,
) -> None:
    crs: list[dict[str, Any]] = [S, {"status": "working", "pr": None}]
    evs = [back(1, T0)]
    named = [ask("stack-ready-to-merge CR-1=x")]
    merge = "merge CR-1 "

    def out(asks: list[Any]) -> str:
        return " ".join(status_lines(REPO, batch(crs, delivery=delivery, asks=asks), evs, NOW))

    assert (merge in out([])) is (delivery == CONTINUOUS)
    assert merge in out(named)
    assert ("held until the stack's one ask" in out([])) is (delivery == FINAL)
