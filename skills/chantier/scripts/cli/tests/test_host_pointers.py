"""The cards' and the CLI's pointers to the host rows (CR-520): every `$CHANTIER host <id>` names
a row on every host, and no card or help page sends the reader to a row without naming the command
that prints it, but for the Known gaps (rows no host has yet)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import SKILL

from chantier.host_rows import FILES, load_rows

REFS = SKILL / "references"


def _norm(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


# A pointer to a host row: `$CHANTIER host <id>` (or `chantier host <id>`), then the bare ids that
# follow it in the same comma-separated list; `<capability>` is the placeholder of the names line.
POINTER = re.compile(
    r"(?:\$CHANTIER|chantier) host (<capability>|[a-z0-9-]+)"
    r"(`(?:,\s*(?:in direct mode\s+)?`[a-z0-9-]+`)*)?"
)
BARE = re.compile(r"host rows?\b|host's (?:means|row|stop|reference)", re.I)
# The Known gaps (CR-520's spec, 4c): a pointer with no row on any host; each must still match a
# line, so the list shrinks once a gap is fixed.
NO_ROW = (
    ("chief-of-staff.md", "host row `ending`"),
    ("topics/trials.md", 'host row "Trial before the go"'),
    ("topics/ticket-summary.md", "host's means to send one"),
)


def _shipped() -> list[tuple[str, str]]:
    """Every line of the cards and help pages (not `hosts/`) and of the CLI's source, by path."""
    pages = [p for p in REFS.rglob("*.md") if "hosts" not in p.relative_to(REFS).parts]
    src = SKILL / "scripts" / "cli" / "src" / "chantier"
    out = []
    for path in sorted(pages) + sorted(src.rglob("*.py")):
        rel = path.relative_to(REFS if path.suffix == ".md" else src).as_posix()
        out += [(rel, ln) for ln in _norm(path).split("\n")]
    return out


@pytest.mark.parametrize("check", [*FILES, "bare"])
def test_every_host_pointer_names_a_row_and_no_line_points_at_a_row_without_one(
    check: str,
) -> None:
    lines = _shipped()
    if check != "bare":
        known = {r.capability for r in load_rows(check)}
        for rel, ln in lines:
            for m in POINTER.finditer(ln):
                ids = [m[1], *re.findall(r"`([a-z0-9-]+)`", m[2] or "")]
                wrong = [i for i in ids if i != "<capability>" and i not in known]
                assert not wrong, (check, rel, wrong, ln[:120])
        return
    bare = [
        (rel, ln)
        for rel, ln in lines
        if rel.endswith(".md") and BARE.search(ln) and "$CHANTIER host" not in ln
    ]
    for rel, ln in bare:
        assert any(rel == f and phrase in ln for f, phrase in NO_ROW), (rel, ln[:160])
    for f, phrase in NO_ROW:
        assert any(rel == f and phrase in ln for rel, ln in bare), (f, phrase)
