"""`chantier brief retro-critic --points <file>`: the points numbered in the brief, and the
refusals, which write no brief."""

from __future__ import annotations

from pathlib import Path

import pytest
from batch_helpers import changes, host
from conftest import Chantier

from chantier.core.errors import EXIT_PRECONDITION
from chantier.host_rows import FILES

# a byte-order mark, CRLF, headings, comments, a blank line inside a point, a tab, trailing spaces
# and a line separator that is not a line end: every line of a point is kept as written; a `- `
# with no text takes no number
GIVEN = (
    "\ufeff## 2026-12-03, CR-101\r\n\r\n"
    "<!-- chantier:retro-draft -->\r\n"
    "- \r\n"
    "- [chantier] a red gate: fix it  \r\n"
    "  evidence: `work/gate.log`\r\n"
    "\r\n"
    "<!-- a note -->\r\n"
    "    count: 2\r\n"
    "- \t \r\n"
    "### A release's points\r\n"
    "- a second point\u2028on one line (release)\r\n"
    "\thome: tests/\r\n"
)
NUMBERED = (
    "1. [chantier] a red gate: fix it  \n"
    "  evidence: `work/gate.log`\n"
    "    count: 2\n"
    "2. a second point\u2028on one line (release)\n"
    "\thome: tests/"
)
NOT_A_POINT = 'is not a point: a point is a "- " item, its further lines indented'
NONE = "holds no point to judge; start no critic: help retro-critic"
# the file's bytes (None: no file at that path) and what the refusal says after the path
BAD: list[tuple[bytes | None, str]] = [
    (b"", NONE),
    (b"# Retro\n\n<!-- nothing -->\n", NONE),
    (b"- \n- \t \r\n\n- \n", NONE),
    (b"  evidence: x\n- a\n", f"line 1 {NOT_A_POINT}"),
    (b"- a\n# Next\n\n  evidence: x\n", f"line 4 {NOT_A_POINT}"),
    (b"- a\nand more\n", f"line 2 {NOT_A_POINT}"),
    (b"- a\n<!-- two\nlines -->\n", f"line 2 {NOT_A_POINT}"),
    (b"#552 broke\n- a\n", f"line 1 {NOT_A_POINT}"),
    (b"- caf\xe9\n", "not UTF-8"),
    (None, "cannot read"),
]


def _briefs(repo: Path) -> list[Path]:
    return list((repo / ".git" / "chantier").rglob("*.md"))


def _refused(chantier: Chantier, repo: Path, *words: str) -> str:
    code, out, err = chantier("brief", *words)
    assert (code, out) == (EXIT_PRECONDITION, []), (words, err)
    assert len(err.strip().splitlines()) == 1 and not _briefs(repo), (words, err)
    return err


@pytest.mark.parametrize("name", list(FILES))
def test_the_retro_critics_brief_numbers_the_points_of_its_file_or_refuses(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    host(monkeypatch, name)
    missing = "brief: retro-critic: no point to judge (no --points <file>); start no critic: "
    assert missing + "help retro-critic" in _refused(chantier, repo, "retro-critic")
    err = _refused(chantier, repo, "coder", "--points", "x.md")
    assert "brief: --points is for retro-critic only, not coder" in err
    for number, (content, said) in enumerate(BAD):
        path = tmp_path / f"bad-{number}.md"
        if content is not None:
            path.write_bytes(content)
        err = _refused(chantier, repo, "retro-critic", "--points", str(path))
        assert path.as_posix() in err and said in err, (content, err)

    # a relative path: the planning folder's file first, else the working folder's
    planning = changes(repo)
    (planning / "4-batch").mkdir(parents=True)
    (planning / "4-batch" / "retro-points.md").write_bytes(GIVEN.encode("utf-8"))
    (repo / "4-batch").mkdir()
    (repo / "4-batch" / "retro-points.md").write_bytes(b"- the working folder's\n")
    (repo / "mine.md").write_bytes(b"- mine\n")
    for given, numbered in (("4-batch/retro-points.md", NUMBERED), ("mine.md", "1. mine")):
        code, out, err = chantier("brief", "retro-critic", "--points", given)
        assert code == 0, err
        path = Path(out[-1].removeprefix("Read ").removesuffix(" whole, first."))
        assert path.name == "none-retro-critic.md"
        text = path.read_bytes().decode("utf-8")
        assert f"\n\n=== points\n{numbered}\n\n=== host rows: {name}\n" in text
        facts = text.split("\n\n=== facts\n")[1].split("\n\n=== points\n")[0]
        assert f"planning folder: {planning.resolve().as_posix()}" in facts.split("\n")
