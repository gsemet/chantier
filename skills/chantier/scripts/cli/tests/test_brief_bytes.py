"""A role's start reading is its brief: the card `roles.yaml` names for it first, and its bytes at
or below the figure measured on the swapped cards (CR-510), raised for the Drivers and the Foreman
by the rules CR-511 restored, and for the Chief of Staff and the Foreman by the `Monitor` expiry
rule of Claude Code's `run-watcher` row (CR-526), and for eleven briefs by the host rows and lines
that replaced the dead help pages and the longer help triggers (CR-517); CR-520 cut the seven
steering and Driver briefs, which name their host rows on one line instead of printing them (the
Chief of Staff's and the Foreman's at most 9,000 then), and for the Chief of Staff by its card's
mini-status line (CR-533), and for the Griller by its session title line, start steps and
`set-own-title` row (CR-536; the machine's code counts at most 6 characters), and for every brief
by floor 3's exception and for the Chief of Staff and the Foreman by the `fallback-start` row and
the own-session sentence (CR-538), and for the QA driver by its `qa blocked context` end past the
context maximum (CR-548), and for the Foreman and the Chief of Staff by the main checkout's step
after each merge and the eval's launch word (CR-550), and for every brief with a CR folder by
its `work:` line, for the workers by their work folder's source and for every starter by the
brief passed unchanged (CR-556), and for the stack driver by its line that reads a `ship` output
whole (CR-558), and for the retro critic by its `planning folder:` line and its `=== points`
section, here one short point (CR-567), and for the Chief of Staff by its eval line, which names
chantier's own main checkout and who is told (CR-569), on a card that also asks before
`close --unpriced`. CR-577 grew no brief and set each figure to its new measure, rounded up.
CR-576 raised the stack driver's and the Chief
of Staff's by the effort each passes at an agent's start and the `effort-at-start` row their briefs
name. CR-581 raised the Chief of Staff's by the rule that no start takes another model than the
configured one without the user's yes, and the Foreman's by its pointer to that yes.
The paths of the run are counted as one byte each, so the figures hold on
every machine."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, SKILL, Chantier
from test_brief import NAMES, ROLES, _run, _world

# role -> the brief's bytes on the claude host, rounded up to the next 100
BRIEF_BYTES: dict[str, int] = {
    "cr-driver": 8_300,
    "release-driver": 7_700,
    "stack-driver": 7_900,
    "qa-driver": 3_400,
    "coder": 4_200,
    "conflict-resolver": 4_100,
    "debugger": 3_800,
    "inspector": 4_500,
    "investigator": 4_000,
    "verifier": 6_400,
    "spec-writer": 3_100,
    "spec-critic": 2_900,
    "board-griller": 2_900,
    "retro-critic": 2_900,
    "demo-explorer": 2_900,
    "chief-of-staff": 10_100,
    "griller": 5_700,
    "foreman": 7_100,
}


@pytest.mark.parametrize("role", NAMES)
def test_each_roles_brief_starts_with_its_card_and_stays_within_its_figure(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    kind = "stack" if role == "stack-driver" else "parallel"
    unit, lease, _ = _world(repo, chantier, monkeypatch, "claude", kind)[role]
    out = _run(chantier, role, unit, lease)
    path = Path(out[-1].removeprefix("Read ").removesuffix(" whole, first."))
    text = path.read_text(encoding="utf-8")
    card = (SKILL / "references" / ROLES[role].card).read_text(encoding="utf-8")
    assert text.startswith(card.rstrip("\n") + "\n\n=== floor\n")
    runs = [f for p in (repo.parent, PLUGIN_ROOT) for f in (p.resolve(), p)]
    for run_path in sorted((str(p) for p in runs), key=len, reverse=True):
        text = text.replace(Path(run_path).as_posix(), ".").replace(run_path, ".")
    total = len(text.encode("utf-8"))
    print(f"brief-bytes role={role} bytes={total}")
    assert total <= BRIEF_BYTES[role], (role, total)


@pytest.mark.parametrize("role", ["cr-driver", "foreman"])
def test_a_fallback_list_adds_nothing_to_a_brief(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    """The user's `fallback` list is read live by `playbook`: no brief carries it (CR-538)."""
    unit, lease, _ = _world(repo, chantier, monkeypatch, "claude", "parallel")[role]

    def brief() -> bytes:
        out = _run(chantier, role, unit, lease)
        return Path(out[-1].removeprefix("Read ").removesuffix(" whole, first.")).read_bytes()

    before = brief()
    (repo / "chantier.yaml").write_text(
        "hosts:\n  claude:\n    fallback: [sonnet, haiku]\n", encoding="utf-8"
    )
    assert brief() == before
