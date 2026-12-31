"""`brief chief-of-staff`, the role of a whole surface: where it prints its card, where it stops
with one line, and what its role data lets it do."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import SKILL, Chantier, Surface
from test_declared_surface import clone, declare
from test_driver_prompt import brief_path

from chantier.commands.help import load_topics
from chantier.core.errors import EXIT_PRECONDITION
from chantier.roles_data import load_roles

ROLE = "chief-of-staff"
REFS = SKILL / "references"
RULE_LINES = 2  # the two lines `talk-to-user` quotes


@pytest.fixture(autouse=True)
def _session(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """After `repo`, which clears the host's variables."""
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "chief-1")
    monkeypatch.setenv("CHANTIER_HOST", "claude")


@pytest.mark.parametrize(
    ("folder", "project"),
    [(".", None), ("projects/demo", None), (".", "projects/demo")],
    ids=["root", "project-folder", "--project"],
)
def test_in_a_surface_it_prints_the_card_for_the_whole_surface(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    folder: str,
    project: str | None,
) -> None:
    (surface.root / "projects" / "other" / "changes").mkdir(parents=True)
    monkeypatch.chdir(surface.root / folder)
    flags = ["--project", str(surface.root / project)] if project else []
    code, out, err = chantier(*flags, "brief", ROLE)
    assert code == 0, err
    assert out[0].startswith("session title: [")
    assert out[0].endswith("] 💬 All projects · CoS")
    text = brief_path(out[1:]).read_text(encoding="utf-8")
    assert text.startswith("# Chief of Staff")
    assert "`help talk-to-user`" in text and "projects: demo (" in text and "other (" in text
    cli = next(line for line in text.splitlines() if line.startswith("CLI ($CHANTIER): "))
    assert "--project" not in cli


def test_another_role_at_the_root_keeps_the_refusal(surface: Surface, chantier: Chantier) -> None:
    (surface.root / "projects" / "other" / "changes").mkdir(parents=True)
    code, out, err = chantier("brief", "griller")
    assert code == EXIT_PRECONDITION and not out
    assert "pass --project <name>" in err


@pytest.mark.parametrize(
    ("declared", "said"),
    [(True, "start /chantier:chief-of-staff in"), (False, "/chantier:site-manager")],
    ids=["declaring-checkout", "no-surface"],
)
def test_outside_a_surface_it_stops_with_one_line(
    repo: Path,
    surface_template: Path,
    chantier: Chantier,
    declared: bool,
    said: str,
) -> None:
    folder = ""
    if declared:
        declare(repo)
        folder = clone(surface_template, repo.parent, "clone").parents[1].as_posix()
    code, out, err = chantier("brief", ROLE)
    assert code == EXIT_PRECONDITION and not out
    assert len(err.strip().splitlines()) == 1 and said in err and folder in err, err


def test_a_session_that_holds_a_seat_stays_its_site_manager(
    surface: Surface, chantier: Chantier
) -> None:
    assert chantier("--project", str(surface.project), "seat", "take", "chief-1")[0] == 0
    code, out, err = chantier("brief", ROLE)
    assert code == EXIT_PRECONDITION and not out
    assert "holds demo's seat, so it stays its Site Manager" in err
    assert "a session of its own at the surface's root" in err


def test_its_role_data_lets_it_change_nothing() -> None:
    roles = {r.name: r for r in load_roles()}
    mine = roles[ROLE]
    assert mine.surface and mine.kind == "steering" and mine.writes == "none"
    assert set(mine.commands) == {"brief", "surface", "watch", "seat", "help", "host"}
    assert mine.started_by == ("user",)
    assert not [r.name for r in roles.values() if ROLE in r.started_by]
    assert not [r.name for r in roles.values() if r.surface and r.name != ROLE]


# the workers that talk to the user; every steering role and every driver does
TALKING = ("board-griller", "demo-driver")


def test_every_card_that_talks_to_the_user_leads_to_the_shared_link_rule() -> None:
    """One rule for links and asks, cited by each card and copied into none (CR-708)."""
    roles = [r for r in load_roles() if r.kind in ("steering", "driver") or r.name in TALKING]
    assert set(load_topics()["talk-to-user"].roles) == {r.name for r in roles}
    topics = [REFS / "topics" / name for name in ("ask-lines.md", "stack-asks.md")]
    cards = [REFS / r.card for r in roles] + topics
    texts = {card.name: card.read_text(encoding="utf-8") for card in cards}
    assert [name for name, text in texts.items() if "`help talk-to-user`" not in text] == []
    rule = (REFS / "topics" / "talk-to-user.md").read_text(encoding="utf-8")
    quoted = [line for line in rule.splitlines() if line.startswith("> ")]
    assert len(quoted) == RULE_LINES
    assert not [n for n, t in texts.items() if any(line[2:] in t for line in quoted)]
