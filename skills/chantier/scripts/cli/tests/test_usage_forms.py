"""Run 8's usage-error forms (CR-577, section D): a form with one meaning runs, a form with more
keeps its refusal, which prints the form to run and never the batch's current `--epoch`."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

import pytest
from batch_helpers import open_batch
from conftest import Chantier
from test_leases import Led, leased  # noqa: F401 - the fixture
from test_stack_chain import World, ready_stack, stack3  # noqa: F401 - the fixture

from chantier.cli import main
from chantier.core.errors import EXIT_CONFLICT, EXIT_PRECONDITION, EXIT_USAGE

REFERENCES = Path(__file__).resolve().parents[3] / "references"


def _stack_batch(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch) -> int:
    """A stack batch whose stack driver is taken: its lease number."""
    open_batch(repo, chantier, monkeypatch, "Form one", "Form two", args=("--mode", "stack"))
    code, out, err = chantier("take", "stack", "--epoch", 1)
    assert code == 0, err
    return int(re.search(r"lease (\d+)", "\n".join(out))[1])  # type: ignore[index]


def test_the_stack_drivers_card_form_of_next_runs_on_a_stack_batch(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    n = _stack_batch(repo, chantier, monkeypatch)
    card = (REFERENCES / "stack-driver.md").read_text(encoding="utf-8")
    form = re.search(r"`\$CHANTIER (next stack --lease <n>)`", card)
    assert form, "the stack driver's card gives `next stack --lease <n>`"
    argv = form[1].replace("<n>", str(n)).split()
    bare = cast(Any, chantier).bare
    code, out, err = bare(*argv)
    assert code == 0, err
    assert out[0].startswith("the stack of batch ") and out[-1].startswith("context: ")
    assert out == bare("stack")[1]  # what `stack` prints, after the lease check
    assert not any(x.startswith("next:") for x in out)  # a read: no step of its own
    code, out, err = bare("next", "stack", "--lease", n + 5)
    assert code == EXIT_CONFLICT and out == [] and "claim lost: stack was taken again" in err


def test_each_writing_form_of_stack_ends_with_its_one_next_line(stack3: World) -> None:  # noqa: F811
    w = stack3
    ids = [c["id"] for c in w.crs[:3]]
    ready_stack(w, False)

    def said(*args: str) -> str:
        code, out, err = w.chantier("stack", *args)
        assert code == 0, err
        assert [x for x in out if x.startswith("next: ")] == [out[-1]], out
        return out[-1]

    stacked = said(*ids)
    assert stacked.startswith("next: first pass on any `send to the steering session:` line above")
    assert "bring each moved CR with no live Driver onto the one below it" in stacked
    assert "`push <cr> --unit stack --lease " in stacked and "`help stack-restack`" in stacked
    out_of_draft_ = said("--out-of-draft", *ids)
    assert out_of_draft_ == "next: `forge-stack show`, then the hand-back; `help stack-gate`"
    drafted = said("--draft", *ids)
    assert drafted.startswith("next: restack, `push <cr> --unit stack --lease ")
    # no CR named: `--out-of-draft` refuses a held one and each case of `held_reason`
    assert "`stack --out-of-draft <cr>… --lease " in drafted
    assert not any(x in drafted for x in ids)
    for barred in (
        "carrying the changes of a dropped or abandoned CR, a release included",
        "one a running release does not wait for",
        "a release PR held for its grant",
    ):
        assert barred in drafted
    code, out, err = w.chantier("stack")
    assert code == 0, err
    assert not any(x.startswith("next:") for x in out)


def test_next_stack_on_a_batch_that_is_no_stack_prints_the_cr_form(leased: Led) -> None:  # noqa: F811
    _, chantier, _ = leased
    code, out, err = chantier.bare("next", "stack", "--lease", 1)
    assert code == EXIT_USAGE and out == []
    assert "is not a stack: next <cr> --lease <n> for a CR" in err


@pytest.mark.parametrize(
    ("argv", "code", "text"),
    [
        (("next", "--lease", 1), EXIT_PRECONDITION, "needs the CR: next <cr> --lease 1"),
        (("inbox",), EXIT_PRECONDITION, "inbox --epoch <n>: the steering session's command"),
        (
            ("msg", "steering", "note", "hello", "--cr", "{one}"),
            EXIT_PRECONDITION,
            "needs --lease <n> (the number take printed)",
        ),
    ],
)
def test_a_kept_refusal_prints_the_form_to_run_and_no_epoch(
    leased: Led,  # noqa: F811
    argv: tuple[Any, ...],
    code: int,
    text: str,
) -> None:
    _, chantier, (one, _) = leased
    got, out, err = chantier.bare(*[one if x == "{one}" else x for x in argv])
    assert got == code and out == [] and text in err, err
    assert "--epoch 1" not in err  # the current number is never told to a caller who lacks it


def test_claim_help_stays_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["claim", "--help"])
    assert stop.value.code != 0
    assert "invalid choice: 'claim'" in capsys.readouterr().err
