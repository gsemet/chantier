"""Each lease refusal names the exact command, by the unit's kind and the lease's state."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from batch_helpers import events, record, write_record
from conftest import Chantier, sh
from stack_world import Batch, stack_of
from test_leases import T0, Cli, Led, at, leased  # noqa: F401  (leased is a fixture)

from chantier.core import clock, leases
from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, ChantierError
from chantier.core.records import BatchRecord, Lease, OrderRecord
from chantier.core.repo import Repo

REPO = cast(Repo, SimpleNamespace())  # a stack's and an order's lease read no gate


def held(taken: str) -> Lease:
    return Lease(n=3, taken=T0, renewed=taken, expires="2030-01-01T00:10:00Z")


@pytest.mark.parametrize(
    ("unit", "live", "words"),
    [
        ("O-1", False, "then `agents set O-1 <id> --reclaim --epoch <n>`"),
        ("stack", True, "`agents set stack - --epoch <n>` ends it; `take stack --reclaim"),
        ("O-1", True, "`agents set O-1 - --epoch <n>` ends it; `agents set O-1 <id> --reclaim"),
    ],
)
def test_check_free_names_the_command_of_the_units_kind(
    monkeypatch: pytest.MonkeyPatch, unit: str, live: bool, words: str
) -> None:
    from chantier.core import clock  # noqa: PLC0415

    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix("2030-01-01T00:05:00Z" if live else "2030-01-01T00:11:00Z")
    d = BatchRecord(id="batch-01", mode="stack", stack_lease=held(T0))
    d.orders = [OrderRecord(id="O-1", kind="qa", lease=held(T0))]
    with pytest.raises(ChantierError) as e:
        leases.check_free(REPO, d, unit, False)
    assert e.value.code == EXIT_CONFLICT and words in str(e.value)
    if live:
        assert "only on the user's word" in str(e.value)
    else:  # the stack's not confirmed one is free: `take stack` takes it with no `--reclaim`
        assert leases.check_free(REPO, d, "stack", False) == d.stack_lease


def test_a_cr_refusal_and_the_ship_with_no_lease_name_their_commands(leased: Led) -> None:  # noqa: F811
    _repo, chantier, (one, _) = leased
    resume = ("take", one, "--note", "resume: stuck", "--epoch", 1)
    at(5)
    live = chantier.bare(*resume)[2]
    assert f"`agents set {one} - --epoch <n>` ends it; `take {one} --reclaim ...` only on" in live
    code, _, err = chantier.bare("ship", one, "https://example.invalid/pr/1")
    assert code == EXIT_PRECONDITION and f"ship {one} needs --lease <n>" in err
    assert f"{one}'s lease 1 is live until 00:10:00 UTC: its Driver ships it" in err
    assert f"`agents set {one} - --epoch <n>` ends the lease and `ship` with no --lease" in err
    at(11)
    late = chantier.bare(*resume)[2]
    reclaim = f'`take {one} --reclaim --note "resume: lease not confirmed" --epoch <n>`'
    assert f"check with the host that its Driver ended, then {reclaim}" in late
    _, _, err = chantier.bare("ship", one, "https://example.invalid/pr/1")
    assert f"{one}'s lease 1 not confirmed since 00:10 UTC (1 min ago)" in err
    assert f"{reclaim} starts a new Driver, which ships it" in err
    at(5)
    assert chantier.bare("agents", "set", one, "-", "--epoch", 1)[0] == 0
    _, _, err = chantier.bare("ship", one, "https://example.invalid/pr/1")
    assert "needs --lease" not in err  # an ended lease: the stack driver ships with none


PR = "https://example.invalid/pr/1"
# a CR's command the stack driver runs, and the form its refusal names
STACK_RUNS = [
    (("ship", "{cr}", PR), "run `ship {cr} <pr link>` with no --lease"),
    (("gate", "{cr}", "unit"), "run `gate {cr} <name>…` with no --lease"),
    (("note", "{cr}", "words"), "run `note {cr} …` with no --lease"),
]
Stacked = tuple[Path, Cli, list[str]]


def origin_main(repo: Path) -> None:
    """The remote's default branch, which `ship` reads."""
    sh("git", "update-ref", "refs/remotes/origin/main", "HEAD", cwd=repo)


@pytest.fixture
def stacked(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> Stacked:
    """A stack batch at T0: CR one taken, then the stack (lease 1 of each)."""
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(T0)
    batch = Batch("stack-lease", ("Stack lease a", "Stack lease b"), took=1, after=origin_main)
    ids = [c["id"] for c in stack_of(batch, repo, chantier, monkeypatch)]
    cli = cast(Cli, chantier)
    code, _, err = cli.bare("take", "stack", "--epoch", 1)
    assert code == 0, err
    gate = "long_gate:\n  commands:\n    unit: git --version\n"
    (repo / "chantier.yaml").write_text(gate, encoding="utf-8")
    return repo, cli, ids


def own_lease(repo: Path, cr: str, number: int, *, handed_back: bool) -> None:
    """The CR's own lease `number`: ended with the CR handed back ready, else live."""
    data = record(repo)
    c = next(x for x in data["crs"] if x["id"] == cr)
    c["lease"] |= {"n": number, "ended": T0 if handed_back else None}
    c["status"] = "ready" if handed_back else "working"
    write_record(repo, data)


@pytest.mark.parametrize(
    ("number", "handed_back", "words"),
    [
        (2, True, "lease 1 is the stack's, not {cr}'s: "),
        (1, True, "{cr}'s lease 1 ended: if it was yours, stop at once, nothing recorded; if you"),
        (2, False, "{cr}'s lease 2 is live: its Driver runs it (nothing recorded; `help lease`)"),
    ],
    ids=["stack-only", "both-numbers", "cr-lease-live"],
)
def test_the_stacks_number_on_a_crs_command_names_what_to_run(
    stacked: Stacked, number: int, handed_back: bool, words: str
) -> None:
    repo, cli, (one, _) = stacked
    own_lease(repo, one, number, handed_back=handed_back)
    before = record(repo), events(repo)
    for argv, form in STACK_RUNS:
        code, _, err = cli.bare(*(a.format(cr=one) for a in argv), "--lease", 1)
        assert code == EXIT_PRECONDITION and words.format(cr=one) in err, err
        assert (form.format(cr=one) in err) == handed_back, err
        assert "claim lost" not in err and "stop now" not in err
    assert (record(repo), events(repo)) == before  # nothing recorded, no lease renewed
    if handed_back:  # the form the refusal names is accepted, as before
        code, _, err = cli.bare("ship", one, PR)
        assert code == 0, err
        assert cli.bare("access", "push", one, "--lease", 1)[1][-1] == (
            f"push: refused: {one} is ready"
        )
    else:
        assert cli.bare("access", "push", one, "--lease", 1)[1][-1] == (
            f"push: refused: lease 1 is the stack's, not {one}'s"
        )


def test_the_stacks_number_on_a_drivers_command_and_any_other_number(stacked: Stacked) -> None:
    repo, cli, (one, _) = stacked
    own_lease(repo, one, 2, handed_back=False)
    code, _, err = cli.bare("round", one, "--lease", 1)
    assert code == EXIT_PRECONDITION and f"is the stack's: `round {one}` is {one}'s Driver's" in err
    assert "`lease stack`, among others) (nothing recorded; `help lease`)" in err
    code, _, err = cli.bare("msg", "steering", "note", "words", "--cr", one, "--lease", 1)
    runnable = f"`msg steering <kind> <text> --cr {one}` is {one}'s Driver's"
    assert code == EXIT_PRECONDITION and runnable in err, err
    code, _, err = cli.bare("note", one, "words", "--lease", 9)
    assert code == EXIT_CONFLICT and "claim lost" in err and "was taken again (lease 2)" in err
    assert cli.bare("note", one, "words", "--lease", 2)[0] == 0
    own_lease(repo, one, 1, handed_back=True)
    code, _, err = cli.bare("phase", one, "rebase", "--lease", 1)
    assert code == EXIT_PRECONDITION, err
    own_lease(repo, one, 1, handed_back=False)
    data = record(repo)
    next(x for x in data["crs"] if x["id"] == one)["lease"]["ended"] = T0  # `agents set -`
    write_record(repo, data)
    code, _, err = cli.bare("round", one, "--lease", 1)
    stop = f"{one}'s lease 1 ended: if it was yours, stop at once, nothing recorded; lease 1 is"
    assert code == EXIT_PRECONDITION and stop in err, err
    assert cli.bare("access", "push", one, "--lease", 1)[1][-1] == (
        f"push: refused: lease 1 is the stack's; it was also {one}'s lease, ended at "
        f"{T0[11:16]} UTC: stop if it was yours"
    )


@pytest.mark.parametrize("cleared", [False, True], ids=["take-stack", "agents-set-dash-first"])
def test_a_not_confirmed_stack_lease_is_taken_over_with_no_reclaim(
    stacked: Stacked, cleared: bool
) -> None:
    repo, cli, _ = stacked
    take = ("take", "stack", "--epoch", 1)
    at(5)
    code, _, err = cli.bare(*take)
    assert code == EXIT_CONFLICT and "stack is held" in err
    at(11)
    if cleared:
        assert cli.bare("agents", "set", "stack", "-", "--epoch", 1)[0] == 0
        assert record(repo)["stack_lease"]["ended"]
    code, _, err = cli.bare(*take)
    assert code == 0, err
    lease = record(repo)["stack_lease"]
    assert (lease["n"], lease["ended"]) == (2, None)
    reclaims = [(e["lease"], e["state"]) for e in events(repo) if e["kind"] == "reclaim"]
    assert reclaims == ([] if cleared else [(1, "not confirmed")])


def test_a_stale_stack_lease_with_a_recorded_driver_names_the_route_that_runs(
    stacked: Stacked,
) -> None:
    _, cli, (one, two) = stacked
    assert cli.bare("agents", "set", "stack", "agent-s", "--epoch", 1)[0] == 0
    at(11)
    code, out, err = cli.bare("next", "--epoch", 1)
    assert code == 0, err
    due = next(ln for ln in out if "stack: lease not confirmed" in ln)
    assert "`agents set stack - --epoch 1` then `take stack --epoch 1`" in due
    assert "--reclaim" not in due
    for argv in (("stack", one, two), ("forge-stack", "create")):
        code, _, err = cli.bare(*argv)
        assert code == EXIT_PRECONDITION and "needs --lease <n>" in err, err
        assert "`agents set stack - --epoch <n>` then `take stack --epoch <n>`" in err
        assert "--reclaim" not in err
