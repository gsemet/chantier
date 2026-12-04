"""The calls folded into other commands (CR-578): `gate`, `push` and `ship` record their phase,
`phase` takes `--note` and `--hold`, `ship` takes `--hold`, with the same facts and the same
checks as the standalone `phase`, `note` and `lease hold`; the cards ask for no call more."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, events, name_gate, record, write_record
from conftest import SKILL, sh
from test_gate_carry import commit
from test_leases import Led, at, cr_of, leased  # noqa: F401
from test_push import World, _bare, world  # noqa: F401

from chantier.commands import delivery, gate
from chantier.core import clock
from chantier.core.errors import (
    EXIT_CONFLICT,
    EXIT_EXTERNAL,
    EXIT_PRECONDITION,
    EXIT_USAGE,
    ChantierError,
)

PR = "https://github.com/acme/demo/pull/7"
GATE = "ok"
PHASE_KEYS = ("phase", "phase_detail", "phase_at")
# what each fold runs, then the standalone calls it replaces; the lease number is added to each
FOLDED: dict[str, tuple[tuple[str, ...], list[tuple[str, ...]]]] = {
    "phase --note": (
        ("phase", "{cr}", "inspector", "r1", "--note", "r1 done"),
        [("note", "{cr}", "r1 done"), ("phase", "{cr}", "inspector", "r1")],
    ),
    "phase --hold": (
        ("phase", "{cr}", "verifier", "--hold"),
        [("phase", "{cr}", "verifier"), ("lease", "{cr}", "hold")],
    ),
    "ship --hold": (
        ("ship", "{cr}", PR, "--hold", "60"),
        [("ship", "{cr}", PR), ("lease", "{cr}", "hold", "--minutes", "60")],
    ),
    "gate": (("gate", "{cr}", GATE), [("phase", "{cr}", "gate", GATE)]),
    "push": (("push", "{cr}"), [("phase", "{cr}", "pr")]),
    "ship": (("ship", "{cr}", PR), [("phase", "{cr}", "ci")]),
}
STEPS = ("gate", "push", "ship")  # they record more than the phase: only the phase is compared


@pytest.fixture
def stepped(world: World, monkeypatch: pytest.MonkeyPatch) -> World:  # noqa: F811
    """`test_push.world`, the clock frozen inside CR one's lease, a long gate and no forge."""
    repo = world[0]
    expires = record(repo)["crs"][0]["lease"]["expires"]
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(clock.after(-300, expires))
    name_gate(repo, GATE, "python -c pass")
    monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
    sh("git", "update-ref", "refs/remotes/origin/main", "main", cwd=repo)
    commit(Path(world[2][0]["worktree"]), "a.txt", "a\n", "A")
    return world


@pytest.mark.parametrize("fold", list(FOLDED))
def test_a_fold_records_what_its_standalone_calls_record(stepped: World, fold: str) -> None:
    repo, chantier, (one, _), _ = stepped
    folder = changes(repo) / "4-batch"
    kept = {p: p.read_bytes() for p in (folder / "batch.json", folder / "events.jsonl")}
    seen = len(events(repo))

    def facts(calls: list[tuple[str, ...]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        for path, data in kept.items():
            path.write_bytes(data)
        for call in calls:
            argv = [a.format(cr=one["id"]) for a in call]
            code, _, err = _bare(chantier)(*argv, "--lease", 1)
            assert code == 0, err
        cr = cr_of(repo, one["id"])
        found = [{k: v for k, v in e.items() if k != "t"} for e in events(repo)[seen:]]
        if fold in STEPS:
            return {k: cr.get(k) for k in PHASE_KEYS}, [e for e in found if e["kind"] == "phase"]
        return cr, found

    folded, standalone = FOLDED[fold]
    got = facts([folded])
    assert got == facts(standalone)
    assert got[0]["phase"] and got[1]


def test_a_queued_gate_and_a_refused_git_push_have_recorded_their_phase(
    stepped: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, chantier, (one, _), _ = stepped
    queued: list[tuple[str, str]] = []

    class Waiting:
        def __init__(self, *args: object) -> None: ...

        def __enter__(self) -> None:
            c = cr_of(repo, one["id"])
            queued.append((c["phase"], c["phase_detail"]))
            raise ChantierError("still waiting", EXIT_PRECONDITION)

        def __exit__(self, *args: object) -> None: ...

    monkeypatch.setattr(gate, "LongGateLock", Waiting)
    assert chantier("gate", one["id"], GATE, "--lease", 1)[0] == EXIT_PRECONDITION
    assert queued == [("gate", GATE)]
    sh("git", "remote", "set-url", "origin", str(tmp_path / "gone.git"), cwd=repo)
    assert chantier("push", one["id"])[0] == EXIT_EXTERNAL
    assert cr_of(repo, one["id"])["phase"] == "pr"


@pytest.mark.parametrize("fold", list(FOLDED))
def test_a_fold_with_a_stale_lease_is_lost_and_records_nothing(stepped: World, fold: str) -> None:
    repo, chantier, (one, _), _ = stepped
    before = record(repo), events(repo)
    argv = [a.format(cr=one["id"]) for a in FOLDED[fold][0]]
    code, _, err = _bare(chantier)(*argv, "--lease", 99)
    assert code == EXIT_CONFLICT and "claim lost" in err, err
    assert (record(repo), events(repo)) == before


@pytest.mark.parametrize("command", [("phase", "{cr}", "verifier"), ("ship", "{cr}", PR)])
@pytest.mark.parametrize(
    ("tail", "code", "text"),
    [
        (("--hold",), EXIT_PRECONDITION, "--hold needs --lease <n>"),
        (("--hold", "0", "--lease", "1"), EXIT_USAGE, "whole number from 1 to 90, not 0"),
        (("--hold", "91", "--lease", "1"), EXIT_USAGE, "whole number from 1 to 90, not 91"),
    ],
)
def test_a_hold_with_no_lease_or_out_of_range_records_nothing(
    leased: Led,  # noqa: F811
    command: tuple[str, ...],
    tail: tuple[str, ...],
    code: int,
    text: str,
) -> None:
    repo, chantier, (one, _) = leased
    before = record(repo), events(repo)
    got, _, err = chantier.bare(*[a.format(cr=one) for a in command], *tail)
    assert got == code and text in err, err
    assert (record(repo), events(repo)) == before


def test_phase_with_a_note_prints_the_context_line_and_a_late_one_is_logged(
    leased: Led,  # noqa: F811
) -> None:
    repo, chantier, (one, _) = leased
    at(11)  # not confirmed, not taken again: accepted
    code, out, err = chantier.bare("phase", one, "rebase", "--note", "late", "--lease", 1)
    assert code == 0, err
    assert out[0] == "ok" and out[1].startswith("context:"), out
    assert "lease-late" in [e["kind"] for e in events(repo)]
    assert chantier.bare("phase", one, "rebase", "--note", " ", "--lease", 1)[0] == EXIT_USAGE


def test_no_phase_for_another_units_push_a_handed_back_ship_or_a_gate_that_starts_nothing(
    stepped: World,
) -> None:
    repo, chantier, (one, two), _ = stepped
    run = _bare(chantier)
    commit(Path(two["worktree"]), "b.txt", "b\n", "B")
    assert chantier("take", "stack", "--epoch", 1)[0] == 0
    data = record(repo)
    lease = {"n": 1, "taken": clock.now(), "renewed": clock.now()}
    lease["expires"] = "2099-01-01T00:00:00Z"
    data["orders"] = [{"id": "O-1", "kind": "qa", "cr": two["id"], "lease": lease}]
    write_record(repo, data)

    def phases() -> list[tuple[Any, ...]]:
        return [tuple(c.get(k) for k in PHASE_KEYS) for c in record(repo)["crs"]]

    before = phases()
    assert chantier("push", two["id"], "--unit", "stack")[0] == 0
    code, _, err = run("push", two["id"], "--unit", "O-1", "--lease", 1)
    assert code == 0, err
    assert run("gate", one["id"], "--first", "--epoch", 1)[0] == 0
    assert run("gate", one["id"], "--stop", "--lease", 1)[0] == 0
    assert phases() == before
    code, _, err = chantier("handback", one["id"], "blocked", "why")
    assert code == 0, err
    before = phases()
    code, _, err = run("ship", one["id"], PR)
    assert code == 0, err
    assert phases() == before
    assert "phase" not in [e["kind"] for e in events(repo)]


def _card(name: str) -> str:
    return (SKILL / "references" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["cr-driver.md", "topics/cr-prompt.md", "topics/lease.md"])
def test_a_card_asks_for_no_phase_a_command_records_and_no_renewal_at_every_wake(
    name: str,
) -> None:
    text = _card(name)
    for line in text.splitlines():
        assert not re.search(r"phase(?: <cr>)? (?:gate|pr|ci)\b", line), line
        if "phase" in line:  # nor a list of the steps to record by `phase`
            assert not re.search(r"`(?:gate <name>|pr|ci)`", line), line
    for sentence in re.split(r"[.;\n]", text):
        if re.search(r"(?i)\brenew", sentence) and re.search(r"(?i)\b(each|every) wake", sentence):
            assert "QA driver" in sentence, sentence


@pytest.mark.parametrize("name", ["topics/cr-prompt.md", "topics/cr-ship.md"])
def test_every_gate_a_card_names_carries_the_lease(name: str) -> None:
    named = re.findall(r"gate <cr>[^`\n]*", _card(name))
    assert named
    assert all("--lease <n>" in x for x in named if "--stop" not in x), named
