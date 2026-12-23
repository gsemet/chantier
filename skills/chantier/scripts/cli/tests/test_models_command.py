"""`chantier models`: the read of each role's lists with their layers, and `models set`, which
writes one role's whole list on one host in the surface's project file, or with no surface in the
code repository's root file, checked as the board's save is."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import Chantier, Surface
from test_model_lists import BIG, ESCALATED, T3

from chantier.commands.models import TO_COMMIT
from chantier.core.errors import EXIT_PRECONDITION
from chantier.forge import journal as forge_journal
from chantier.forge import state as forge_state
from chantier.plugin_files import HOSTS, _by_host

HEAD = "hosts:\n  {host}:\n    roles:\n      coder:\n"
KEPT = "# mine\nboard:\n  port: 8123 # kept\n"
CLAUDE = HEAD.format(host="claude")
PAIR = "        model:\n          - opus\n          - sonnet\n"
APPLIES = "applies at the next start"
BOM = b"\xef\xbb\xbf"


def _tree(folder: Path, planning: bool = True) -> dict[str, bytes]:
    """The files of the folder but git's (and, `planning` false, the planning folder's, where the
    store's lock may write)."""
    skip = {".git"} if planning else {".git", ".agents"}
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file() and not skip & set(p.relative_to(folder).parts)
    }


def test_models_reads_each_role_s_lists_one_role_every_host_and_writes_nothing(
    repo: Path, chantier: Chantier
) -> None:
    before = _tree(repo)
    code, out, err = chantier("models", "--host", "t3code")
    assert code == 0, err
    assert out[0] == "models (t3code)"
    shown = dict(line.split(": ", 1) for line in out[1:])
    want = {r: f"{', '.join(T3[r])} (defaults)" for r in _by_host()["t3code"]}
    want |= {f"{r} escalation": f"{', '.join(BIG)} (defaults)" for r in ESCALATED}
    # no list of its own: it takes the board Griller's
    want["issue-griller"] = f"{', '.join(T3['board-griller'])} (board-griller's list)"
    assert shown == want
    code, out, _ = chantier("models", "coder", "--host", "t3code")
    pair = [f"coder: {want['coder']}", f"coder escalation: {want['coder escalation']}"]
    assert out == ["models (t3code)", *pair]
    code, out, _ = chantier("models", "coder")  # no host detected: every host, nothing refused
    assert code == 0 and [x for x in out if x.startswith("models (")] == [
        f"models ({h})" for h in HOSTS
    ]
    code, _, err = chantier("models", "nosuch")
    assert code == 1 and "no role `nosuch` on any host" in err
    assert _tree(repo) == before
    (repo / "chantier.yaml").write_text(CLAUDE + "        model: nope-model\n", encoding="utf-8")
    before = _tree(repo)
    code, out, _ = chantier("models", "--host", "claude")
    assert code == EXIT_PRECONDITION and out[0].startswith(
        "models: the configuration (chantier.yaml) is not valid"
    )
    assert any('"nope-model"' in x for x in out[1:])
    assert _tree(repo) == before


SETS = [
    ("created", None, ["opus", "sonnet"], CLAUDE + PAIR),
    ("kept", KEPT, ["opus", "sonnet"], KEPT + CLAUDE + PAIR),
    ("bom", "﻿" + KEPT, ["opus", "sonnet"], "﻿" + KEPT + CLAUDE + PAIR),
    ("yml", KEPT, ["sonnet"], KEPT + CLAUDE + "        model: sonnet\n"),
    ("escalation", None, ["sonnet", "--escalation"], CLAUDE + "        escalation: sonnet\n"),
    ("inherit", None, ["inherit", "--host", "t3code"], HEAD.format(host="t3code") + "        model: inherit\n"),  # noqa: E501
    ("reset", KEPT + CLAUDE + "        model: [opus] # mine\n", ["--reset"], KEPT),
]  # fmt: skip


@pytest.mark.parametrize("case", SETS, ids=[s[0] for s in SETS])
def test_models_set_writes_the_repository_s_root_file_with_no_surface(
    repo: Path, chantier: Chantier, case: tuple[str, str | None, list[str], str]
) -> None:
    name, start, words, end = case
    path = repo / ("chantier.yml" if name == "yml" else "chantier.yaml")
    if start is not None:
        path.write_bytes(start.encode("utf-8").replace(b"\n", b"\r\n"))
    host = [] if "--host" in words else ["--host", "claude"]
    code, out, err = chantier("models", "set", "coder", *words, *host)
    assert code == 0, err
    assert path.read_bytes() == end.encode("utf-8")
    assert sorted(p.name for p in repo.glob("chantier.y*ml")) == [path.name]
    assert out[0] == f"wrote {path.name}" and out[-2:] == [
        TO_COMMIT.format(file=path.name),
        APPLIES,
    ]
    layer = "(defaults)" if name == "reset" else "(repository)"
    assert out[1].startswith("coder") and out[1].endswith(layer)
    if name == "reset":  # the file holds the key no more: nothing written
        code, out, _ = chantier("models", "set", "coder", "--reset", "--host", "claude")
        assert out[0] == f"nothing written: {path.name} holds no hosts.claude.roles.coder.model"
        assert path.read_bytes() == end.encode("utf-8")


def test_models_set_resets_nothing_and_creates_no_file_when_none_is_there(
    repo: Path, chantier: Chantier
) -> None:
    code, out, _ = chantier("models", "set", "coder", "--reset", "--host", "claude")
    assert code == 0 and not (repo / "chantier.yaml").exists()
    assert out == [
        "nothing written: chantier.yaml does not exist, so it holds no "
        "hosts.claude.roles.coder.model",
        "coder: claude-sonnet-5-6 (defaults)",
    ]


REFUSALS = [
    ("no host", ["coder", "opus"], "needs --host"),
    ("unknown role", ["nosuch", "opus", "--host", "claude"], "nosuch"),
    ("unknown model", ["coder", "nope-model", "--host", "claude"], '"nope-model" is unknown'),
    ("twice", ["coder", "opus", "opus", "--host", "claude"], "twice"),
    ("inherit in a list", ["coder", "inherit", "opus", "--host", "t3code"], "stands alone"),
    ("inherit on claude", ["coder", "inherit", "--host", "claude"], "inherit"),
    ("escalation", ["inspector", "opus", "--host", "claude", "--escalation"], "set only on a role"),
    ("default", ["coder", "default", "--host", "claude"], "`models set coder --reset --host claude`"),  # noqa: E501
    ("models and reset", ["coder", "opus", "--reset", "--host", "claude"], "models and --reset"),
    ("neither", ["coder", "--host", "claude"], "neither models nor --reset"),
    ("both files", ["coder", "opus", "--host", "claude"], "are both present: keep one"),
]  # fmt: skip


@pytest.mark.parametrize(("name", "words", "said"), REFUSALS, ids=[r[0] for r in REFUSALS])
def test_a_refused_models_set_leaves_the_file_s_bytes_unchanged(
    repo: Path, chantier: Chantier, name: str, words: list[str], said: str
) -> None:
    path = repo / "chantier.yaml"
    path.write_bytes(BOM + (KEPT + CLAUDE + "        model: haiku # mine\n").encode("utf-8"))
    if name == "both files":
        (repo / "chantier.yml").write_text(KEPT, encoding="utf-8")
    before = _tree(repo, planning=False)
    code, _, err = chantier("models", "set", *words)
    assert code != 0 and said in err, err
    assert _tree(repo, planning=False) == before


def test_models_set_in_a_surface_writes_its_project_file_says_the_override_and_no_journal(
    surface: Surface, chantier: Chantier
) -> None:
    (surface.clone / "chantier.yaml").write_text(CLAUDE + "        model: haiku\n", "utf-8")
    code, out, err = chantier("models", "set", "coder", "opus", "sonnet", "--host", "claude")
    assert code == 0, err
    path = surface.project / "chantier.yaml"
    assert path.read_text(encoding="utf-8") == CLAUDE + PAIR
    assert out[:3] == [
        "wrote projects/demo/chantier.yaml",
        "coder: claude-haiku-5-5 (repository)",
        "overridden by projects/demo/.repo/chantier.yaml",
    ]
    assert out[3] == APPLIES and not any("yours to commit" in x for x in out)
    journal = surface.project / "changes" / forge_journal.FILE
    assert not journal.is_file() or "config@1" not in journal.read_text(encoding="utf-8")
    forge_state.modify(surface.root / ".git", lambda data: data.pop(forge_state.PLANSYNC, None))
    before = path.read_bytes()
    code, _, err = chantier("models", "set", "coder", "opus", "--host", "claude")
    assert code == EXIT_PRECONDITION and "models set" in err, err
    assert path.read_bytes() == before
