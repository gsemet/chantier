"""A role's start reading is its brief: the card `roles.yaml` names for it first, and its bytes at
or below the figure measured on the swapped cards (CR-510), raised for the Drivers and the Foreman
by the rules CR-511 restored, and for the Site Manager and the Foreman by the `Monitor` expiry
rule of Claude Code's `run-watcher` row (CR-526), and for eleven briefs by the host rows and lines
that replaced the dead help pages and the longer help triggers (CR-517); CR-520 cut the seven
steering and Driver briefs, which name their host rows on one line instead of printing them (the
Site Manager's and the Foreman's at most 9,000 then), and for the Site Manager by its card's
mini-status line (CR-533), and for the Griller by its session title line, start steps and
`set-own-title` row (CR-536; the machine's code counts at most 6 characters), and for every brief
by floor 3's exception and for the Site Manager and the Foreman by the `fallback-start` row and
the own-session sentence (CR-538), and for the QA driver by its `qa blocked context` end past the
context maximum (CR-548), and for the Foreman and the Site Manager by the main checkout's step
after each merge and the eval's launch word (CR-550), and for every brief with a CR folder by
its `work:` line, for the workers by their work folder's source and for every starter by the
brief passed unchanged (CR-556), and for the stack driver by its line that reads a `ship` output
whole (CR-558), and for the retro critic by its `planning folder:` line and its `=== points`
section, here one short point (CR-567), and for the Site Manager by its eval line, which names
chantier's own main checkout and who is told (CR-569), on a card that also asks before
`close --unpriced`. CR-577 grew no brief and set each figure to its new measure, rounded up.
CR-576 raised the stack driver's and the Site
Manager's by the effort each passes at an agent's start and the `effort-at-start` row their briefs
name. CR-581 raised the Site Manager's by the rule that no start takes another model than the
configured one without the user's yes, and the Foreman's by its pointer to that yes.
CR-584 raised eleven by floor 3's list rule
and the start block's words that replaced the `fallback` list and `playbook`'s lines. CR-592 raised
the Foreman's by the `$CHANTIER rules` command its start step and its facts now give. CR-598 raised
the QA driver's and the demo driver's by the card line that points at the project's screenshot
guideline. CR-611 raised
the Site Manager's by its factory lines and the Foreman's by the factory batch's retro rule.
CR-614 raised the Inspector's and the Verifier's by the audit and description pages their cards
now hold, and the other cards' by the words of their `Shell:` line. CR-612 added the study
Driver's and the study reviewer's figures, and raised the Site Manager's, the Foreman's and both
Grillers' by the lines on a study.
CR-613 added the issue Griller's figure and raised the Site Manager's by its line for the issue
Griller's asks and the state comment's `/chantier` word.
CR-618 raised the Griller's by the card's lines on the Chantier Board an isolated Griller offers and
on its watcher.
CR-632 added the Pruning Driver's figure and raised the Verifier's by its sentence on a pruning
CR's raw report.
CR-623 raised the study Driver's, the Inspector's, the Site Manager's and both Grillers' by the
lines on a study that ends with a PR.
CR-640 raised the Verifier's by the line that names the checks that are not its own, their proof and
the way out.
CR-654 raised the Demo driver's by the card of its new work, and the Site Manager's and the
Griller's by the Demo driver's first line, which the lines of the agents a Site Manager starts now
list (the Site Manager's by the `stop-own-background-task` row its brief names too).
CR-652 raised the Griller's, the Board Griller's, the Site Manager's and the specification
writer's by the `grill-visuals` topic's pointers, the question tool rule and the closing message.
CR-663 raised the Release Driver's by the card's rule that a release command running the whole
suite never runs under a shell timeout that can cut it.
CR-664 raised the Site Manager's: its card's words on the retro offer, on top of CR-666's rule.
CR-665 raised the Site Manager's by its card's start step on the session title and its
`session title:` fact, and the Foreman's by its `session title:` fact (the machine's code counts at
most 6 characters).
CR-668 raised the specification writer's by the sentence on the ids of the points to prove.
CR-671 raised the Pruning Driver's by the line on its PR once a stack driver places its CR.
CR-676 replaced the study Driver's figure by the Researcher's, and raised the study reviewer's by
its hyper critical card.
CR-678 raised the CR Driver's and the Pruning Driver's by the line on `pause handover:` and the
`message-paused-driver` row their briefs name.
CR-683 raised the Foreman's by its bullet on described machines, and the Grillers' and the
specification writer's by the lines on a CR's machine need.
CR-692 lowered the CR Driver's by its card's shorter list of rare topics, and set the Site
Manager's to its new measure.
CR-699 raised the Coder's and the Conflict resolver's by their `Shell:` line's words on a command
over 4 minutes.
CR-708 raised the Pruning Driver's, both Grillers', the Demo driver's, the Researcher's and
the Foreman's by their line that leads to `help talk-to-user`, and the Site Manager's by that line
and the lines on a relayed message; it added the figure of the Chief of Staff, a role of a whole
surface.
The paths of the run are counted as one byte each, so the figures hold on
every machine."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, SKILL, Chantier, Surface
from test_brief import NAMES, REFS, ROLES, _run, _world
from test_driver_prompt import brief_path

FLOOR_BYTES = 1200

# role -> the brief's bytes on the claude host, rounded up to the next 100
BRIEF_BYTES: dict[str, int] = {
    "cr-driver": 7_700,
    "release-driver": 8_000,
    "stack-driver": 8_000,
    "qa-driver": 3_500,
    "pruning-driver": 11_400,
    "coder": 4_500,
    "conflict-resolver": 4_300,
    "debugger": 4_000,
    "inspector": 5_700,
    "investigator": 4_200,
    "verifier": 9_200,
    "spec-writer": 3_800,
    "spec-critic": 3_000,
    "board-griller": 3_800,
    "retro-critic": 3_000,
    "study-reviewer": 3_000,
    "demo-driver": 6_300,
    "issue-griller": 5_700,
    "chief-of-staff": 5_300,
    "site-manager": 13_800,
    "griller": 9_300,
    "researcher": 5_400,
    "foreman": 8_900,
}


@pytest.mark.parametrize("role", NAMES)
def test_each_roles_brief_starts_with_its_card_and_stays_within_its_figure(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    kind = "stack" if role == "stack-driver" else "parallel"
    unit, lease, _ = _world(repo, chantier, monkeypatch, "claude", kind)[role]
    out = _run(chantier, role, unit, lease)
    path = brief_path(out)
    text = path.read_text(encoding="utf-8")
    card = (SKILL / "references" / ROLES[role].card).read_text(encoding="utf-8")
    assert text.startswith(card.rstrip("\n") + "\n\n=== floor\n")
    _check_figure(role, text, repo.parent)


def _check_figure(role: str, text: str, folder: Path) -> None:
    """The brief's bytes, the paths of the run (`folder`'s and the plugin's) counted as one each."""
    runs = [f for p in (folder, PLUGIN_ROOT) for f in (p.resolve(), p)]
    for run_path in sorted((str(p) for p in runs), key=len, reverse=True):
        text = text.replace(Path(run_path).as_posix(), ".").replace(run_path, ".")
    total = len(text.encode("utf-8"))
    print(f"brief-bytes role={role} bytes={total}")
    figure = BRIEF_BYTES[role]
    assert total <= figure, (
        f"{role}'s brief is {total:,} bytes, past its figure {figure:,}: set "
        f'BRIEF_BYTES["{role}"] to {-(-total // 100) * 100:_} in test_brief_bytes.py in this PR, '
        "or remove as much text"
    )


def test_the_brief_of_a_whole_surfaces_role_stays_within_its_figure(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "chief-1")
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    code, out, err = chantier("brief", "chief-of-staff")
    assert code == 0, err
    text = brief_path(out[1:]).read_text(encoding="utf-8")
    _check_figure("chief-of-staff", text, surface.root)


@pytest.mark.parametrize("role", ["cr-driver", "foreman"])
def test_a_roles_list_of_models_adds_nothing_to_a_brief(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    """A role's list is read live and printed in the start block: no brief file carries it."""
    unit, lease, _ = _world(repo, chantier, monkeypatch, "claude", "parallel")[role]

    def brief() -> bytes:
        out = _run(chantier, role, unit, lease)
        return brief_path(out).read_bytes()

    before = brief()
    (repo / "chantier.yaml").write_text(
        f"hosts:\n  claude:\n    roles:\n      {role}:\n        model: [sonnet, haiku]\n",
        encoding="utf-8",
    )
    assert brief() == before


def test_the_floor_is_short_lf_only_and_holds_the_ten_rules() -> None:
    raw = (REFS / "floor.md").read_bytes()
    assert len(raw) <= FLOOR_BYTES and b"\r" not in raw
    lines = raw.decode("utf-8").splitlines()
    assert lines[0] == "# The floor"
    assert [ln.split(".")[0] for ln in lines if re.match(r"\d+\. ", ln)] == [
        str(i) for i in range(1, 11)
    ]
