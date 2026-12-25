"""A worker's start in one command: the `workers:` line a Driver copies, `brief <role> --lease`
recording the worker's step, and the host rows an accepted `handback` prints."""

# ruff: noqa: F811 - the `stack` fixture of test_carry_ship, imported by its name
from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, events, open_batch, record, write_record
from conftest import Chantier, sh
from test_brief_once import verify_note
from test_carry_moves import _context_move, _ship_lines
from test_carry_ship import PR, remote, stack  # noqa: F401
from test_cr_path import REFERENCES
from test_driver_prompt import brief_path, prompt_of
from test_gate_carry import commit
from test_no_pr import no_pr_back

from chantier.commands import delivery
from chantier.commands.brief_start import MARK
from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, EXIT_USAGE
from chantier.host_rows import FILES
from chantier.plugin_files import TRANSCRIPT_VARS

STEPS = ("coder", "conflict-resolver", "debugger", "inspector", "investigator", "verifier")
LINE = "workers: $CHANTIER brief <role> CR-101 --batch batch-01 --lease 1 --hold"
UNTOLD = " --provider <provider> --offered <provider>/<model>"
SONNET, OPUS = "claudeAgent/claude-sonnet-5-6", "claudeAgent/claude-opus-5-6"
TERRA, SOL = "codex/gpt-6.1-terra", "codex/gpt-6.1-sol"


def _taken(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, on: str) -> list[str]:
    """CR-101 taken by a Driver (lease 1), CR-102 queued, on the host `on`; `take`'s lines."""
    open_batch(repo, chantier, monkeypatch, "One", "Two", on=on)
    return _ok(chantier, "take", "CR-101", "--note", "why", "--epoch", "1")


def _ok(chantier: Chantier, *words: str) -> list[str]:
    code, out, err = chantier(*words)
    assert code == 0, err
    return out


def _line(lines: list[str]) -> str:
    (found,) = [ln for ln in lines if ln.startswith("workers: ")]
    return found


def _driver_line(chantier: Chantier, *told: str) -> str:
    out = _ok(chantier, "brief", "cr-driver", "CR-101", "--lease", "1", *told)
    return _line(brief_path(out).read_text("utf-8").splitlines())


def _offered(*pairs: str) -> list[str]:
    return [word for pair in pairs for word in ("--offered", pair)]


def _cr(repo: Path) -> dict[str, Any]:
    return dict(record(repo)["crs"][0])


def _steps(repo: Path) -> list[str]:
    return [e["phase"] for e in events(repo) if e["kind"] == "phase"]


@pytest.mark.parametrize("on", list(FILES))
def test_the_workers_line_carries_the_lease_and_what_is_known_where_it_is_printed(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, on: str
) -> None:
    took = _taken(repo, chantier, monkeypatch, on)
    t3 = on == "t3code"
    lines = [
        _line(took),
        _line(_ok(chantier, "round", "CR-101")),
        _line(_ok(chantier, "handoff", "CR-101")),
        _driver_line(chantier),
    ]
    for line in lines:
        assert line.startswith(f"{LINE}{UNTOLD if t3 else ''} (roles: "), line
        assert ("--provider" in line, "--offered" in line, "host models" in line) == (t3, t3, t3)
    if t3:  # the pairs no worker's list can start on are left out
        pairs = _offered(SONNET, OPUS, "claudeAgent/claude-haiku-4-5")
        line = _driver_line(chantier, "--provider", "claudeAgent", *pairs)
        said = f"{LINE} --provider claudeAgent {' '.join(_offered(SONNET, OPUS))} (roles: "
        assert line.startswith(said) and "host models" not in line, line


NAMED = "      coder:\n        model: [codex/gpt-6.1-sol, claude-sonnet-5-6]\n"
INHERIT = "      cr-driver:\n        model: inherit\n"


@pytest.mark.parametrize(
    ("config", "parent", "provider"),
    [
        ("", "codex", "claudeAgent"),  # the Driver's model is on another provider
        (INHERIT + NAMED, "codex", "codex"),
        (INHERIT, None, None),
    ],
)
def test_the_drivers_line_starts_each_worker_as_the_parents_whole_list_would(  # noqa: PLR0913, PLR0917
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    config: str,
    parent: str | None,
    provider: str | None,
) -> None:
    _taken(repo, chantier, monkeypatch, "t3code")
    if config:
        text = f"hosts:\n  t3code:\n    roles:\n{config}"
        (repo / "chantier.yaml").write_text(text, encoding="utf-8")
    full = _offered(TERRA, SONNET, OPUS, SOL, "codex/unlisted")
    line = _driver_line(chantier, *(["--provider", parent] if parent else []), *full)
    words = shlex.split(line.removeprefix("workers: $CHANTIER ").split(" (roles:")[0])
    said = words[words.index("--provider") + 1] if "--provider" in words else None
    assert said == provider and "codex/unlisted" not in words
    for role in STEPS:
        out = _ok(chantier, *[role if w == "<role>" else w for w in words])
        own = ["--provider", provider] if provider else []
        whole = _ok(chantier, "brief", role, "CR-101", "--lease", "1", *own, *full)
        assert out[out.index(MARK) : -1] == whole[whole.index(MARK) : -1], role


def test_a_workers_brief_records_its_step_and_a_second_one_records_nothing_more(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _taken(repo, chantier, monkeypatch, "claude")
    for role in STEPS:
        plain = _ok(chantier, "brief", role, "CR-101")
        out = _ok(chantier, "brief", role, "CR-101", "--lease", "1")
        assert prompt_of(out) == prompt_of(plain)  # the step lines are below `=== start` only
        assert out[-1] == f"step: {role} recorded" and out.index(MARK) < len(out) - 1
        assert _cr(repo)["phase"] == role
        (status,) = (changes(repo) / "4-batch" / "2-actives").glob("*101*/STATUS.json")
        word = role.replace("-", " ")
        assert json.loads(status.read_text("utf-8"))["phase"].startswith(word)
        assert any(word in ln for ln in _ok(chantier, "status", "CR-101"))
    assert _steps(repo) == list(STEPS)
    crs = record(repo)["crs"]
    write_record(repo, {**record(repo), "crs": [{**crs[0], "phase_at": "2020-01-01"}, crs[1]]})
    out = _ok(chantier, "brief", "verifier", "CR-101", "--lease", "1", "--pass", "matrix")
    assert out[-1] == "step: verifier, already recorded"
    assert _cr(repo)["phase_at"] == "2020-01-01" and _steps(repo) == list(STEPS)
    for words, said in [
        (("round", "CR-101"), None),
        (("coder",), "step: coder, already recorded"),
        (("inspector",), "step: inspector recorded"),
        (("inspector",), "step: inspector, already recorded"),
        (("round", "CR-101"), None),
        (("inspector",), "step: inspector recorded"),
    ]:
        if said is None:
            _ok(chantier, *words)
        else:
            assert _ok(chantier, "brief", *words, "CR-101", "--lease", "1")[-1] == said
    assert _steps(repo)[len(STEPS) :] == ["inspector", "inspector"]
    _ok(chantier, "brief", "verifier", "CR-101", "--lease", "1", "--pass", "matrix")
    assert events(repo)[-1]["note"] == "matrix probe"


def test_hold_and_note_on_a_workers_brief_leave_what_phase_leaves(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _taken(repo, chantier, monkeypatch, "claude")

    def left(*words: str) -> tuple[list[tuple[str, Any, Any]], list[str], list[str]]:
        before = len(events(repo))
        out = _ok(chantier, *words, "--lease", "1", "--hold", "80", "--note", "found it")
        new = [(e["kind"], e.get("minutes"), e.get("note")) for e in events(repo)[before:]]
        return new, _cr(repo)["notes"][-1:], out

    by_phase, note, _ = left("phase", "CR-101", "coder")
    _ok(chantier, "round", "CR-101")
    _ok(chantier, "phase", "CR-101", "rebase")
    by_brief, same, out = left("brief", "coder", "CR-101")
    assert (by_brief, same) == (by_phase, note) and out[-1].startswith("context: ")
    assert by_brief == [("note", None, "found it"), ("phase", None, None), ("lease", 80, None)]
    again, _, out = left("brief", "coder", "CR-101")  # already recorded: hold and note still apply
    assert again == [by_brief[0], by_brief[2]] and "step: coder, already recorded" in out


@pytest.mark.parametrize(
    ("words", "code", "text"),
    [
        (("coder", "CR-101", "--lease", "9"), EXIT_CONFLICT, "claim lost: "),
        (("coder", "CR-102", "--lease", "1"), EXIT_PRECONDITION, "no Driver to record a step"),
        (("coder", "CR-101", "--lease", "1", "--hold", "91"), EXIT_USAGE, "from 1 to 90"),
        (("coder", "CR-101", "--lease", "1", "--note", " "), EXIT_USAGE, "--note <text>"),
        (("coder", "CR-101", "--hold"), EXIT_PRECONDITION, "--hold needs --lease <n>"),
        (("coder", "CR-101", "--note", "x"), EXIT_PRECONDITION, "--note needs --lease <n>"),
        (("coder", "--lease", "1"), EXIT_PRECONDITION, "--lease needs the coder's unit"),
        (("cr-driver", "CR-101", "--lease", "1", "--hold"), EXIT_PRECONDITION, "--hold is for a"),
        (("foreman", "--note", "x"), EXIT_PRECONDITION, "--note is for a worker"),
        (("spec-writer", "CR-101", "--lease", "1"), EXIT_PRECONDITION, "--lease is for a Driver"),
        (
            ("coder", "CR-101", "--lease", "1", *_offered("codex/unlisted")),
            EXIT_PRECONDITION,
            "none of its models is available",
        ),
    ],
)
def test_a_refused_workers_brief_records_nothing_and_writes_no_brief(  # noqa: PLR0913, PLR0917
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    words: tuple[str, ...],
    code: int,
    text: str,
) -> None:
    _taken(repo, chantier, monkeypatch, "t3code")
    before = {p: p.read_bytes() for p in changes(repo).rglob("*") if p.is_file()}
    got, out, err = chantier.bare(  # type: ignore[attr-defined]
        "brief", *words
    )
    assert (got, out) == (code, []) and text in err, err
    assert {p: p.read_bytes() for p in changes(repo).rglob("*") if p.is_file()} == before
    assert not list((repo / ".git" / "chantier").rglob("*-coder.md"))


def test_a_workers_step_after_phase_rebase_keeps_the_recorded_state_of_the_move(
    stack: tuple[Path, Chantier, list[dict[str, Any]]],
) -> None:
    repo, chantier, _ = stack

    def resolver(cr: dict[str, Any]) -> None:
        (lease,) = [c["lease"]["n"] for c in record(repo)["crs"] if c["id"] == cr["id"]]
        out = _ok(chantier, "brief", "conflict-resolver", cr["id"], "--lease", str(lease))
        assert "step: conflict-resolver recorded" in out

    _, _, b, _ = _context_move(stack, phase=True, between=resolver)
    assert any("no new inspector is owed (clean move)" in ln for ln in _ship_lines(chantier, b))


@pytest.mark.parametrize(
    ("on", "steering", "result"),
    [
        ("claude", "foreman", "blocked"),
        ("claude", "direct", "ready"),
        ("copilot", "foreman", "no-pr"),
        ("copilot", "direct", "released"),
        ("t3code", "foreman", "ready"),
        ("t3code", "direct", "blocked"),
    ],
)
def test_an_accepted_handback_prints_the_rows_that_send_it(  # noqa: PLR0913, PLR0917
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    on: str,
    steering: str,
    result: str,
) -> None:
    direct = steering == "direct"
    args: tuple[object, ...] = ("--direct",) if direct else ()
    args += ("--release", "1") if result == "released" else ()
    if direct:
        monkeypatch.setenv(TRANSCRIPT_VARS[on], "uuid-chief")
    (first,) = open_batch(repo, chantier, monkeypatch, "One", args=args, on=on, seat=not direct)
    assert (record(repo)["host"], record(repo)["steering"]) == (on, steering)
    _ok(chantier, "take", first, "--epoch", "0" if direct else "1")
    code, out, _ = chantier.bare(  # type: ignore[attr-defined]
        "handback", first, "blocked", "stuck", "--lease", "9"
    )
    assert code != 0 and out == []
    cr = _cr(repo)
    if result in ("ready", "no-pr"):  # both look at the CR's worktree
        sh("git", "worktree", "add", "-q", "-b", cr["branch"], cr["worktree"], "HEAD", cwd=repo)
    if result == "no-pr":
        code, out, err = no_pr_back(chantier, first)
        assert code == 0, err
    elif result == "ready":
        monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
        head = commit(Path(cr["worktree"]), "b.txt", "b\n", "B")
        remote(repo, cr["branch"], head)
        remote(repo, "main", sh("git", "rev-parse", "HEAD", cwd=repo))
        _ok(chantier, "ship", first, PR)
        verify_note(first, "verify.md", Path(cr["worktree"]))
        _ok(chantier, "verdict", first, "VERIFIED")
        out = _ok(chantier, "handback", first, "ready", PR, "--no-gate", "test rule")
    else:
        said = ("blocked", "stuck") if result == "blocked" else ("ready", "v1.0.0")
        out = _ok(chantier, "handback", first, *said)
    rows = _ok(chantier, "host", "driver-hand-back")[1:]
    if direct:
        rows += _ok(chantier, "host", "driver-messages-steering-direct")[1:]
    assert out[0].startswith(f"[driver {first}→foreman] hand-back ") and out[-len(rows) :] == rows
    # a release that ends the batch keeps the pause's `next:` line in the hand-back's place
    due = "the retro is offered" if result == "released" else "send the hand-back line above"
    assert out[-len(rows) - 1].startswith(f"next: {due}"), out


def test_no_card_asks_for_a_phase_before_a_worker_or_for_a_lookup_at_a_drivers_end() -> None:
    cards = {
        p.relative_to(REFERENCES).as_posix(): p.read_text("utf-8") for p in REFERENCES.rglob("*.md")
    }
    workers = "|".join(STEPS)
    assert [n for n, t in cards.items() if re.search(rf"phase <cr> (?:{workers})\b", t)] == []
    # the rows are named only where a message goes to the steering session before the end
    assert sorted(n for n, t in cards.items() if "host driver-hand-back" in t) == [
        "concepts.md",
        "topics/handback-refused.md",
        "topics/steering-messages.md",
    ]
