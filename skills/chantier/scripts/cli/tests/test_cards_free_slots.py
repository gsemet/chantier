"""The cards say each rule of CR-645's part 7 (free slots filled at once)."""

from __future__ import annotations

import pytest
from conftest import SKILL

REFS = SKILL / "references"

PHRASES = [
    ("foreman.md", "fill every free slot at once, in the order `next` gives"),
    ("foreman.md", "the user's priority note on a CR goes first among the takeable ones"),
    ("foreman.md", "never your doubt, a rebase to avoid, a slot kept for a blocked CR"),
    ("foreman.md", "a doubt goes by `chain`; take the next CR meanwhile"),
    ("foreman.md", "the stack driver holds no slot: start it at once, even with every slot held"),
    ("foreman.md", 'A chat "hold CR-x" from the Chief of Staff: answer "record it"'),
    ("foreman.md", "until recorded the CR is takeable and taken"),
    ("foreman.md", "the Chief of Staff records `order slots --note 0`"),
    ("foreman.md", "the stack driver may still start"),
    ("chief-of-staff.md", "record it (`order after`, on your own for a real dependency;"),
    ("chief-of-staff.md", "`order hold` only on the user's word) before telling the Foreman"),
    ("chief-of-staff.md", "one said only in chat holds nothing back"),
    ("chief-of-staff.md", "`order slots --note 0` at once, the former number set again"),
    ("topics/chain.md", "take the next takeable CR meanwhile"),
    ("topics/chain.md", "When it is the only takeable one, do not start it"),
    ("topics/chain.md", "the idle slot alarm catches a forgotten one after 20 minutes"),
    ("topics/hold.md", "Never take a held CR"),
    ("topics/watcher-events.md", "`watch: slot idle since <HH:MM>: <crs> takeable;"),
    ("topics/watcher-events.md", "Foreman mode: tell the Foreman to take them now"),
    ("topics/watcher-events.md", "direct mode: take them yourself (`take <cr> --epoch <n>`)"),
    ("topics/watcher-events.md", "Once per episode and run; record nothing."),
    (
        "griller-skill.md",
        "never an `after` that rests on a shared file alone",
    ),
    (
        "griller.md",
        "every needed result its files state, never an `after` that rests",
    ),
    ("griller.md", 'remove or reword an "after" in those files that rests on one'),
]


@pytest.mark.parametrize(("card", "phrase"), PHRASES)
def test_the_card_says_the_rule(card: str, phrase: str) -> None:
    text = " ".join((REFS / card).read_text(encoding="utf-8").split())
    assert phrase in text
