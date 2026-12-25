"""`help cr-path`, the one page of a CR Driver's path (CR-616): it keeps each rule of the seven
pages it replaced, and stays under its ceiling."""

from __future__ import annotations

import pytest
from conftest import SKILL

from chantier.cli import main
from chantier.commands.help import load_topics

REFERENCES = SKILL / "references"
# The seven pages of a CR Driver's path that `cr-path` and `commits` replaced (CR-616).
ONE_PAGE = ["cr-workers", "cr-rounds", "cr-review-step", "cr-ship", "cr-handback"]
ONE_PAGE += ["closing", "cr-prompt"]
PATH_CEILING = 11_000  # `help cr-path` printed, every rule kept: the user's ceiling (CR-616)
# One phrase for each rule those pages held that no command or card says: (page, phrase).
PATH_RULES = [
    ("cr-path", "`log <cr>` say where the CR stands"),
    ("cr-path", "before each Coder only"),
    ("cr-path", "`blocked rounds: <what is still wrong>`; budget spent"),
    ("cr-path", "start the worker with the agent, model and effort of its `=== start` block"),
    ("cr-path", "(and `take`'s archive path), nothing else"),
    ("cr-path", "then you write or update `pr-body.md`"),
    (
        "cr-path",
        "the rebase, the checks before the first push, the long gate (`gate <cr> <name> "
        "--lease <n>`; a failure is a round), push, the PR",
    ),
    ("cr-path", "one command per call"),
    ("cr-path", "passed unchanged, follow-ups too"),
    ("cr-path", "worktree add -b <branch> <path> <base>"),
    ("cr-path", "a stack or QA driver records none"),
    ("cr-path", "`note <cr> --draft <path>`"),
    ("cr-path", "work/scratch/artifacts-<run id>/"),
    ("cr-path", "`verdict` exactly `APPROVE` or `FIX-REQUIRED`"),
    ("cr-path", "the whole matrix in every Inspector prompt"),
    ("cr-path", "marks `open` or leaves unmarked"),
    ("cr-path", "scratch-folder rule"),
    ("cr-path", "`FIX-REQUIRED` is the next round: a `coder`, then a new review"),
    ("cr-path", "`r<n> inspector approved at <head>`, `r<n> <review step> approved at <head>`"),
    ("cr-path", "`at <head7> (carried from <sha7>)`"),
    ("cr-path", "`git rebase --abort` is allowed"),
    ("cr-path", "your prompt is all it knows"),
    ("cr-path", "Read <skill>/references/review-step.md;"),
    ("cr-path", "No `writes:` line"),
    ("cr-path", "committed as <sha>"),
    ("commits", "never a rewrite for a message alone"),
    ("cr-path", "`brief verifier <cr> --pass matrix --lease <n> --hold`"),
    ("cr-path", "a `chain base:` it prints replaces"),
    ("cr-path", "`gate <cr> <name> --lease <n>`"),
    ("cr-path", "`before first push at <sha7>: <command>: pass`"),
    ("cr-path", "Before each post, read `pr-body.md` once"),
    ("cr-path", "a change of base or draft state on the forge is followed by `ship`"),
    ("cr-path", "A clean move (`ship` says so) owes no new inspector and no new verifier"),
    ("cr-path", "a fresh Driver resumes at the first step with no note"),
    ("cr-path", "`closing: description pass VERIFIED at <sha7>`"),
    ("cr-path", "`closing: VERIFIED at <sha7>; PR <link>"),
    ("cr-path", "`context: closing: <last step done>; next: <what is left>`"),
    ("cr-path", "No move and no later edit starts the check again"),
    ("cr-path", "with no new `ship`, gate or `verifier`"),
    (
        "cr-path",
        "replaces the long gate check only, never the head, clean, pushed and verdict checks",
    ),
    ("cr-path", "draft on <base>: waits for <what>"),
    ("cr-path", "none added, none missing"),
    ("cr-path", "read its first 15 lines, then only the range the next step needs"),
    ("cr-path", '`note <cr> "<file> has no head block"`, go on, no restart'),
    ("cr-path", "`status <cr>` its row and neighbours (never plain `status`)"),
    ("cr-path", "Never `git branch -a`, `git worktree list`"),
]


# The five worker cards each hold the head block's rule (CR-651): (card, phrase).
BLOCK_RULES = [
    ("coder.md", "a checklist item marked `open` or left unmarked"),
    ("verifier.md", "written last and before `verdict`"),
    ("verifier.md", "the `Head: <full SHA>` line at a line start"),
    ("investigator.md", "head block (15 lines at most, title included)"),
    ("debugger.md", "head block (15 lines at most, title included)"),
    ("conflict-resolver.md", "head block (15 lines at most, title included)"),
    ("coder.md", "`open: none`"),
    ("topics/restart.md", "head block"),
    ("topics/conflicts.md", "its head block first"),
]


def test_each_worker_card_holds_the_head_block_rule() -> None:
    texts = {c: (REFERENCES / c).read_text(encoding="utf-8") for c, _ in BLOCK_RULES}
    assert [(c, p) for c, p in BLOCK_RULES if p not in texts[c]] == []


def test_the_driver_path_page_keeps_each_rule() -> None:
    pages = {
        n: (REFERENCES / "topics" / f"{n}.md").read_text(encoding="utf-8") for n, _ in PATH_RULES
    }
    assert [(n, words) for n, words in PATH_RULES if words not in pages[n]] == []
    readings = load_topics()["cr-path"].readings
    assert readings == ["topics/cr-path.md", "topics/commits.md"]


def test_the_driver_path_is_one_page_under_its_ceiling(capsys: pytest.CaptureFixture[str]) -> None:
    topics = load_topics()
    for name in ONE_PAGE:
        assert name not in topics, name
        assert not (REFERENCES / "topics" / f"{name}.md").exists(), name
    assert main(["help", "cr-path", "--host", "claude"]) == 0
    assert len(capsys.readouterr().out.encode("utf-8")) < PATH_CEILING
