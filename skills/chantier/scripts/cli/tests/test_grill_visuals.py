"""The Griller's visual, recap, question-tool and closing rules (CR-652), read in the shipped
cards at the head under test."""

from __future__ import annotations

import re

from conftest import SKILL

REFS = SKILL / "references"


def _card(name: str) -> str:
    return " ".join((REFS / name).read_text(encoding="utf-8").split())


def _section(text: str, heading: str) -> str:
    return re.split(rf"\n## {re.escape(heading)}\n", "\n" + text, maxsplit=1)[1].split("\n## ")[0]


def test_the_cards_carry_the_grill_visual_rules() -> None:
    topic = _card("topics/grill-visuals.md")
    assert "host show-visual" in topic
    assert "Current look by default" in topic and "the one exception" in topic
    assert "before each round of questions" in topic and "the first included" in topic
    assert "follows, in the chat, the summary" in topic and "then the final mock" in topic
    assert "help grill-visuals" in _card("topics/grill-options.md")
    skill = _card("griller-skill.md")
    assert "help grill-visuals" in skill and "mandatory" in skill
    assert "`grill-visuals`" in _card("chief-of-staff.md")
    assert "topics/grill-visuals.md" in _card("griller.md")
    assert "cite its path" in _card("spec-writer.md")


def test_the_griller_asks_through_the_tool_and_ends_with_a_clear_message() -> None:
    raw = (REFS / "griller-skill.md").read_text(encoding="utf-8")
    grill = " ".join(_section(raw, "How you grill").split())
    assert "every question through the host's question tool" in grill
    assert "several ready at once go in one call" in grill
    assert 'Never a numbered list answered "1.A, 2.B"' in grill
    ending = " ".join(_section(raw, "Ending").split())
    assert "My work is done, you can close this session" in ending
    assert "Careful, before you close this session" in ending
    assert "the state reached" in ending
    options = _card("topics/grill-options.md")
    assert "Only on a host with no question tool, never by choice" in options
