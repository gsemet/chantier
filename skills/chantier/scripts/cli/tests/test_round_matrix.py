"""The model of the rounds above `max_rounds` (CR-707, M1 to M7): per host and list, what `round`
prints and the `=== start` block of `brief coder`, by the real commands. `-s` prints both, the
folders of the run replaced by names."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from batch_helpers import open_batch, record, write_record
from conftest import PLUGIN_ROOT, Chantier

from chantier.commands.brief_start import MARK
from chantier.core.errors import EXIT_BUDGET

BIG = ["claude-opus-5-6", "gemini-4-neon", "gpt-6.2-astra"]  # the shipped T3 Code escalation list
OPUS = "escalation: opus (claude-opus-5-6, Claude Opus 5.6)"
ESCALATE = "escalate: this round's Coder starts on the escalation: line of its brief"


def offered(*models: str) -> tuple[str, ...]:
    return tuple(word for model in models for word in ("--offered", f"p/{model}"))


@dataclass(frozen=True)
class Cell:
    name: str
    host: str
    escalation: str | None  # the `escalation:` line of the start block, None when it has none
    yaml: str = ""  # the user's line under the coder of the host
    told: tuple[str, ...] = ()  # the words after `brief coder <cr>`
    max_rounds: int = 3
    model: str = ""  # the `model:` line, checked where the rounds run on it
    stops: bool = False  # no usable model: the CR stops at its first round above `max_rounds`


CELLS = [
    Cell("M1-claude", "claude", OPUS),
    Cell(
        "M2-copilot",
        "copilot",
        "escalation: claude-opus-5.6 (claude-opus-5.6, Claude Opus 5.6) (generic)",
    ),
    Cell(
        "M3-t3code",
        "t3code",
        f"escalation: p/{BIG[0]} next=p/{BIG[1]}, p/{BIG[2]}",
        told=offered("claude-sonnet-5-6", *BIG),
    ),
    Cell(
        "M4-chantier-yaml",
        "t3code",
        f"escalation: p/{BIG[2]} skipped={BIG[1]} (not offered)",
        yaml=f"escalation: [{BIG[1]}, {BIG[2]}]",
        told=offered("claude-sonnet-5-6", BIG[2]),
    ),
    Cell("M5-no-escalation", "copilot", None, yaml="agent: mine", model="model: (its file's)"),
    Cell(
        "M6-no-usable-model",
        "t3code",
        f"escalation: none of its models is available: {', '.join(BIG)}",
        told=offered("claude-sonnet-5-6"),
        stops=True,
    ),
    Cell("M7-max-rounds-2", "claude", OPUS, max_rounds=2),
]


@pytest.mark.parametrize("cell", CELLS, ids=[c.name for c in CELLS])
def test_the_rounds_above_max_rounds_start_on_the_escalation_line(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cell: Cell
) -> None:
    if cell.yaml:
        head = f"hosts:\n  {cell.host}:\n    roles:\n      coder:\n        "
        (repo / "chantier.yaml").write_text(head + cell.yaml + "\n", encoding="utf-8")
    (one,) = open_batch(repo, chantier, monkeypatch, "Matrix", on=cell.host)
    data = record(repo)
    data["settings"]["max_rounds"] = cell.max_rounds
    write_record(repo, data)
    assert chantier("take", one, "--epoch", 1)[0] == 0
    seen = [f"## {cell.name}: host {cell.host}, max_rounds {cell.max_rounds} {cell.yaml}".rstrip()]

    def run(*args: object) -> tuple[int, list[str], str]:
        code, out, err = chantier(*args)
        shown = out[out.index(MARK) :] if args[0] == "brief" and MARK in out else out
        seen.extend([f"$ chantier {' '.join(map(str, args))}  (exit {code})", *shown])
        seen.extend(err.strip().splitlines() if code else [])
        return code, out, err

    limit = cell.max_rounds + 2
    for n in range(1, limit + 1):
        chantier("note", one, f"before round {n}")  # a round on which nothing happened is refused
        code, out, err = run("round", one)
        assert code == 0, err
        assert out[0] == f"round {n} of {limit} for {one}"
        assert (ESCALATE in out) == (n > cell.max_rounds), n
        if n <= cell.max_rounds:
            continue
        code, out, err = run("brief", "coder", one, *cell.told)
        assert code == 0, err
        block = out[out.index(MARK) + 1 :]
        lines = [x for x in block if x.startswith("escalation: ")]
        assert lines == ([cell.escalation] if cell.escalation else []), block
        assert not cell.model or cell.model in block, block
        if cell.stops:  # the Driver's existing question; no other model is taken
            why = f"coder escalation: no model can start: {', '.join(BIG)}: not offered"
            code, _, err = run("handback", one, "blocked", f"question: {why}")
            assert code == 0, err
            assert record(repo)["crs"][0]["status"] == "blocked"
            break
    else:
        code, _, err = run("round", one)
        assert code == EXIT_BUDGET and f"round limit {limit} reached" in err, err
    text = "\n".join(seen) + "\n\n"
    for root, name in ((tmp_path, "<tmp>"), (PLUGIN_ROOT, "<plugin>")):
        for spelled in (str(root), root.as_posix()):
            text = text.replace(spelled, name)
    sys.stdout.write(text)  # kept by `capsys`, shown with `-s`
