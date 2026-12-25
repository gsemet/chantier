"""`help`'s names that are no topic: a command's name prints its `--help`, a name that is neither
is named on the last line, and a call with no known name is refused. The topics themselves are
`test_help_topics.py`'s."""

from __future__ import annotations

from pathlib import Path

import pytest

from chantier.cli import main
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE

UNKNOWN = "; help lists the topics, chantier --help the commands"


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, list[str], str]:
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out.splitlines(), out.err


@pytest.mark.parametrize(
    ("name", "near"),
    [
        ("leas", "lease"),
        ("heartbeat", "host-heartbeat"),
        ("summry", "summary"),  # a command that is no topic
    ],
)
def test_help_refuses_a_near_name_with_its_guess(
    capsys: pytest.CaptureFixture[str], name: str, near: str
) -> None:
    code, out, err = _run(capsys, "help", name)
    assert code == EXIT_PRECONDITION and out == []
    assert err == f"error: no topic or command: {name} (did you mean {near}?){UNKNOWN}\n"


def test_help_refuses_a_topic_with_for(capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = _run(capsys, "help", "lease", "--for", "cr-driver")
    assert code == EXIT_USAGE and "help takes topics or --for, not both" in err


def test_help_prints_what_it_knows_and_names_the_rest_on_the_last_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    lease = _run(capsys, "help", "lease")[1]  # a command too: its topic prints
    code, out, err = _run(capsys, "help", "lease", "nope", "leese")
    assert code == 0, err
    assert out == [*lease, f"no topic or command: nope, leese (did you mean lease?){UNKNOWN}"]
    code, out, err = _run(capsys, "help", "nope", "other")
    assert code == EXIT_PRECONDITION and out == []
    assert err == f"error: no topic or command: nope, other{UNKNOWN}\n"


@pytest.mark.parametrize(
    ("before", "command", "after"),
    [([], "summary", []), ([], "abandon", []), (["ci"], "host", ["end-turn-background"])],
)
def test_help_answers_a_command_name_with_its_help(  # noqa: PLR0913, PLR0917 - fixtures, the case
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    before: list[str],
    command: str,
    after: list[str],
) -> None:
    monkeypatch.chdir(tmp_path)  # no project
    monkeypatch.setenv("CHANTIER_HOST", "claude")  # `ci` has a reading per host; CI has none
    with pytest.raises(SystemExit):
        main([command, "--help"])
    own = capsys.readouterr().out.rstrip("\n").split("\n")
    topics = _run(capsys, "help", *before)[1] if before else []
    code, out, err = _run(capsys, "help", *before, command, *after)
    assert code == 0, err
    unknown = [f"no topic or command: {', '.join(after)}{UNKNOWN}"] if after else []
    header = f"command {command}: chantier {command} --help"
    assert out == [*topics, header, *own, *unknown]
    assert list(tmp_path.iterdir()) == []
