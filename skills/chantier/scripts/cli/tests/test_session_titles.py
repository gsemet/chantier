"""The session titles `seat take` and `brief foreman` print (`references/topics/titles.md`)."""

from __future__ import annotations

import base64
import json
import shlex
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from batch_helpers import host, open_batch, record, write_record
from conftest import SKILL, Chantier
from test_brief import _norm
from test_driver_prompt import brief_path, prompt_of


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(("t3code", "t3code.json", []), id="t3code"),
        pytest.param(("claude", "claude-code.json", []), id="claude"),
        pytest.param(("copilot", "copilot.json", ["--title", ""]), id="copilot-empty-title"),
    ],
)
def test_seat_take_with_no_title_prints_it_the_rename_and_the_take_with_it(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, list[str]],
) -> None:
    host_name, rows, untitled = case
    monkeypatch.setenv("CHANTIER_HOST", host_name)
    monkeypatch.setattr(socket, "gethostname", lambda: "BattleStation")
    link = "[A thread](t3-thread://v2/env/abc)"
    path = repo / ".agents" / "changes" / "seat.json"
    code, out, err = chantier("seat", "take", "mcp:s-1", "--env", "Mac", "--link", link, *untitled)
    assert code == 0, err
    title = f"[Battle] 💬 {repo.name[:1].upper()}{repo.name[1:]} · CoS"
    shipped = json.loads((SKILL / "references" / "hosts" / rows).read_text(encoding="utf-8"))
    (row,) = [r for r in shipped["rows"] if r["capability"] == "set-own-title"]
    assert out[:3] == [
        "seat mcp:s-1",
        f'title: none given; this session\'s title is "{title}"',
        "rename it now ($CHANTIER host set-own-title): "
        + row["means"][0].replace("<title>", title),
    ]
    assert json.loads(path.read_text(encoding="utf-8"))["title"] is None
    assert out[3].startswith("then: $CHANTIER seat take ")
    code, again, err = chantier(*shlex.split(out[3].split("$CHANTIER ", 1)[1]))
    assert code == 0, err
    assert not any(ln.startswith(("title:", "rename it now", "then:")) for ln in again)
    seat = json.loads(path.read_text(encoding="utf-8"))
    assert [seat[k] for k in ("session", "env", "title", "link")] == ["mcp:s-1", "Mac", title, link]


@pytest.mark.parametrize(
    ("batch", "named"),
    [
        pytest.param(None, (None, "Mac", ""), id="no-batch"),
        pytest.param(("foreman", "running"), (None, "Mac", ""), id="foreman-batch"),
        pytest.param(("direct", "running"), (None, "Mac", " (Batch 01)"), id="direct-open"),
        pytest.param(("direct", "paused"), (None, "Mac", " (Batch 01)"), id="direct-paused"),
        pytest.param(None, ("Remote", "Remote", ""), id="remote"),
    ],
)
def test_the_chief_of_staffs_title_names_the_batch_it_steers_itself(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    batch: tuple[str, str] | None,
    named: tuple[str | None, str, str],
) -> None:
    env, code, suffix = named
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    monkeypatch.setattr(socket, "gethostname", lambda: "mac.local")
    if batch:
        open_batch(repo, chantier, monkeypatch, "One")
        write_record(repo, record(repo) | {"steering": batch[0], "status": batch[1]})
    status, out, err = chantier("seat", "take", "s-1", *(["--env", env] if env else []))
    assert status == 0, err
    title = f"[{code}] 💬 {repo.name[:1].upper()}{repo.name[1:]} · CoS{suffix}"
    assert f'title: none given; this session\'s title is "{title}"' in out
    given = f" --env {env}" if env else ""  # no --env or --link the call did not give
    (then,) = [ln for ln in out if ln.startswith("then: ")]
    assert then == f'then: $CHANTIER seat take s-1{given} --title "{title}"'


def _spaced(argv: list[str]) -> list[str]:
    """`--link=v` read as `--link v`."""
    return [p for a in argv for p in (a.split("=", 1) if a.startswith("--") else [a])]


def _argv(shell: str, lines: list[str]) -> list[list[str]]:
    """What a program receives when `shell` runs the lines as its arguments: one program for all
    of them (a shell and a program each cost a second on Windows), a `NEXT` between two."""
    echo = "import json,sys;print(json.dumps(sys.argv[1:]))"
    python = Path(sys.executable).as_posix()
    posix = Path(shell).stem.lower() == "sh"
    script = f"{'' if posix else '& '}'{python}' -I -S -c '{echo}' {' NEXT '.join(lines)}\n"
    if posix:
        cmd, stdin = [shell], script.encode("utf-8")
    else:
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        cmd, stdin = [shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded], b""
    done = subprocess.run(cmd, input=stdin, capture_output=True, timeout=60, check=True)
    received: list[list[str]] = [[]]
    for arg in json.loads(done.stdout.decode("ascii")):
        if arg == "NEXT":
            received.append([])
        else:
            received[-1].append(arg)
    return received


def test_the_then_line_runs_as_printed_in_a_posix_shell_and_powershell(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    monkeypatch.setattr(socket, "gethostname", lambda: "BattleStation")
    title = f"[Battle] 💬 {repo.name[:1].upper()}{repo.name[1:]} · CoS"
    links = [
        "[L'état](t3-thread://v2/env/x)",
        "[L\u2019état $HOME `id` $(id)](t3-thread://v2/env/x)",
        "[a `b` $c \\d!](t3-thread://v2/env/x)",
        """[it's "done", ''$x''](t3-thread://v2/env/x)""",
    ]
    lines, wanted = [], []
    for link in links:
        code, out, err = chantier("seat", "take", "s-1", "--env", "My Mac's", "--link", link)
        assert code == 0, err
        (then,) = [ln for ln in out if ln.startswith("then: ")]
        lines.append(then.split("$CHANTIER ", 1)[1])
        kept = link.replace('"', "&quot;")
        take = ["seat", "take", "s-1", "--env", "My Mac's", "--title", title, "--link", kept]
        wanted.append(take)
    assert [_spaced(shlex.split(ln)) for ln in lines] == wanted
    # Windows PowerShell before pwsh: it is the one that drops a `"`
    powershell = shutil.which("powershell") or shutil.which("pwsh")
    shells = [found for found in (shutil.which("sh"), powershell) if found]
    assert shells
    for shell in shells:
        assert [_spaced(a) for a in _argv(shell, lines)] == wanted, shell


@pytest.mark.parametrize("steering", ["foreman", "direct", None])
def test_the_foremans_brief_states_the_titles_its_reader_needs(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, steering: str | None
) -> None:
    host(monkeypatch, "claude")
    monkeypatch.setattr(socket, "gethostname", lambda: "BattleStation")
    if steering:
        open_batch(repo, chantier, monkeypatch, "One")
        write_record(repo, record(repo) | {"steering": steering})
    project = f"{repo.name[:1].upper()}{repo.name[1:]}"
    foreman = f"[Battle] ⚙️ {project} · Foreman (Batch 01)"
    wanted = {
        None: [],
        "foreman": [f"session title: {foreman}"],
        "direct": [
            f"session title (the Chief of Staff, steering): [Battle] 💬 {project} · CoS (Batch 01)",
            f"session title (a Foreman you start): {foreman}",
        ],
    }[steering]
    code, out, err = chantier("brief", "foreman", *(["--epoch", "1"] if steering else []))
    assert code == 0, err
    prompt = prompt_of(out)
    # in either mode the prompt is for the Foreman one starts: its title alone, unlabelled
    started = [f"session title: {foreman}"] if steering else []
    assert [ln for ln in prompt if ln.startswith("session title")] == started
    assert prompt[-1].startswith("Read ") and prompt[:-1][-len(started) or None :] == started
    lines = _norm(brief_path(out)).split("\n")
    assert [ln for ln in lines if ln.startswith("session title")] == wanted
