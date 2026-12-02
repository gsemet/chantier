"""The pages a reader opens name only the commands the CLI registers and the skills it ships."""

import argparse
import re
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT

import chantier.cli

# The pages a reader opens: the README and docs/*.md (release notes and the demo surface sit in
# sub-folders, outside the glob; the diagrams' `*-texts.md` are checked too, they name commands).
DOC_PAGES = [PLUGIN_ROOT / "README.md", *sorted((PLUGIN_ROOT / "docs").glob("*.md"))]
ROOT_OPTIONS = {"--project", "--profile", "--skill"}  # the root options that take a value
PLACEHOLDERS = ("<", "[", "…", "...")  # `chantier <command>`, `$CHANTIER …`: no command named
# a command line in backticks: it starts with chantier, or with a launcher (uvx, uv, python) of it
COMMAND_LINE = re.compile(r"(?:(?:uvx|uv|python)\s.*?\s)?(?:chantier|\$CHANTIER)((?:\s+\S+)*)$")
SLASH_SKILL = re.compile(r"/chantier:([a-z][a-z-]*)")


@pytest.mark.parametrize("page", DOC_PAGES, ids=lambda p: p.name)
def test_doc_pages_name_only_registered_commands_and_shipped_skills(page: Path) -> None:
    """Each `chantier <command>` or `$CHANTIER <command>` in backticks is a command the CLI's own
    parser registers, and each `/chantier:<name>` a skill shipped under `skills/`."""
    parser = chantier.cli._parser()
    (sub,) = (a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    skills = {p.parent.name for p in (PLUGIN_ROOT / "skills").glob("*/SKILL.md")}
    text = page.read_text(encoding="utf-8")
    bad = []
    for span in re.findall(r"`([^`\n]+)`", text):
        found = COMMAND_LINE.match(re.sub(r'"[^"]*"', "VALUE", span))  # a quoted value: one word
        words = found.group(1).split() if found else []
        while words and words[0].startswith("-"):
            words = words[2:] if words[0] in ROOT_OPTIONS else words[1:]
        if words and not words[0].startswith(PLACEHOLDERS) and words[0] not in sub.choices:
            bad.append(f"`{span}`")
    bad += [f"/chantier:{n}" for n in SLASH_SKILL.findall(text) if n not in skills]
    assert not bad, f"{page.name}: " + ", ".join(bad)
