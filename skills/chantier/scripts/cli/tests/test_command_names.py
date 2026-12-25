"""No living text names a removed name of the Chantier Board: `chantier serve`, `chantier webui`,
the `board` group's actions (`board serve|webui|watch|live|login|logout`), `help writer`, the
`writer:` line, the pane's old command `/chantier-board`, and the phrases "surface server",
"forge hub", "web board", "webUI", "TUI", "CR board" and "CR pane". Their new names are
`chantier board`, `chantier web`, `help planning-sync`, the `planning sync:` line,
`/chantier-pane`, "Chantier Board", "forge reader", "Chantier Web", "Chantier Live" and
"Chantier Pane". `chantier-board.svg` and the `chantier-board-griller` agent keep their names.
A line that quotes an old rule P10 replaces says `renamed commands` or `the old form`, and is
admitted."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
ACTIONS = "serve|webui|live|login|logout|watch"
OLD = re.compile(
    r"(?:\$CHANTIER|chantier|\{cli\}) (?:serve|webui)\b"
    r"|(?<![\w-])serve --\w"
    r"|`(?:serve|webui)`"
    rf"|(?:chantier|\$CHANTIER) board (?:{ACTIONS})\b"
    r"|help writer\b|`writer:`|`writer: "
    r"|/chantier-board(?![\w.-])|'chantier-board'"
    r"|surface server|forge hub|web board|CR board|CR pane",
    re.IGNORECASE,
)
CASED = re.compile(r"\bTUI\b|webUI")
ADMITTED = ("renamed commands", "the old form")
SAID = {
    "serve": "run `$CHANTIER serve --seat <id>` now",
    "bare": "chantier serve now",
    "flag": "restart it with serve --restart",
    "webui": "run `chantier webui` now",
    "backticked": "start it with `serve` first",
    "group": "run `chantier board watch --once` now",
    "help": "read `help writer` first",
    "line": "read the `writer:` line first",
    "pane": "`/chantier-board` shows the pane",
    "phrase": "the surface server and the forge hub",
    "board": "the web board and the CR pane",
}
NEW = (
    "run `chantier board --seat <id>` now",
    "run `$CHANTIER web` and `chantier watch --once`",
    "read `help planning-sync`, the `planning sync:` line",
    "`/chantier-pane` and chantier-board.svg and chantier-board-griller",
    "Chantier Web, Chantier Live, Chantier Pane, the forge reader",
)


def _hit(line: str) -> bool:
    return not any(a in line for a in ADMITTED) and bool(OLD.search(line) or CASED.search(line))


def _texts() -> list[Path]:
    root = ROOT / "skills/chantier"
    where = [
        *root.glob("references/**/*.md"),
        root / "SKILL.md",
        root / "roles.yaml",
        *ROOT.glob("agents/**/*.md"),
        *ROOT.glob("com.github.copilot/agents/**/*.md"),
        *[
            ROOT / n
            for n in (
                "AGENTS.md",
                "CONSTITUTION.md",
                "CONTRIBUTING.md",
                "README.md",
                "evals/README.md",
            )
        ],
        ROOT / "scenario" / "README.md",
        ROOT / "config" / "chantier.defaults.yml",
        *(p for p in ROOT.glob("docs/**/*.md") if "release-notes" not in p.parts),
        *ROOT.glob("docs/*.svg"),
        *root.glob("scripts/cli/src/chantier/clients/web/js/**/*.js"),
    ]
    return sorted({p for p in where if p.is_file()})


@pytest.mark.parametrize("form", sorted(SAID))
def test_the_check_finds_each_removed_form(form: str) -> None:
    assert _hit(SAID[form])


@pytest.mark.parametrize("said", NEW)
def test_the_check_lets_the_new_spellings_pass(said: str) -> None:
    assert not _hit(said)


def test_the_check_admits_a_line_that_quotes_the_old_rules() -> None:
    assert not _hit("a `renamed commands` part names `chantier serve` and `chantier webui`")


def test_the_tree_names_a_removed_name_nowhere() -> None:
    assert _texts()
    found = [
        f"{p.relative_to(ROOT)}:{n}"
        for p in _texts()
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if _hit(line)
    ]
    assert not found, found


def test_the_blocked_sync_steps_name_the_board_holder_and_its_stop() -> None:
    refs = ROOT / "skills/chantier/references"
    text = (refs / "sync-checkout.md").read_text(encoding="utf-8")
    pending = next(s for s in text.splitlines() if s.startswith("- `sync pending: held by"))
    assert "PID <n> board <project> (started by web)" in pending
    assert "taskkill /PID <n> /T /F" in text and "kill <n>" in text
