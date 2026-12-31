"""The cards say CR-666's rule: a user's correction that would hold next time is offered once."""

from __future__ import annotations

import pytest
from conftest import SKILL

from chantier.commands.help import section

REFS = SKILL / "references"
# The two cards that ask share the rule's words; only a chantier correction's route differs.
ASKING = ("site-manager.md", "griller-skill.md")
RULE = (
    "A correction by the user that would hold next time (never a typo, a wrong name or a single "
    "value)",
    "ask once, in their words, whether to keep it as a project rule; a no is not asked again",
    "or with no question when they asked outright to keep it (say where in one line)",
    "one line of `AGENTS.md` on a branch and its PR or, with a batch open, an inbox CR "
    "(`$CHANTIER file`), the main checkout unedited",
    "a correction about chantier itself is not asked",
)

PHRASES = [
    *((card, phrase) for card in ASKING for phrase in RULE),
    (
        "site-manager.md",
        'goes to the retro instead (`$CHANTIER note <cr> "correction: <their words>"`)',
    ),
    (
        "griller-skill.md",
        "in a worktree, send the line to the Site Manager instead, as your other files: "
        "`help griller-worktree`",
    ),
    (
        "griller-skill.md",
        "goes to the Site Manager in one line (`$CHANTIER host message-site-manager`)",
    ),
    ("topics/retro.md", "a correction by the user (except one they declined to keep)"),
]


@pytest.mark.parametrize(("card", "phrase"), PHRASES)
def test_the_card_says_the_rule(card: str, phrase: str) -> None:
    text = " ".join((REFS / card).read_text(encoding="utf-8").split())
    assert phrase in text


def test_the_boards_griller_does_not_read_the_rule() -> None:
    """`griller.md` reads `## How you grill` by its path, and can neither file nor use git."""
    body = section(REFS / "griller-skill.md", "How you grill")
    assert body.strip() and "A correction by the user" not in body
