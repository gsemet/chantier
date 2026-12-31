"""`brief` for a CR whose Driver runs on another machine: the command the main machine prints,
the brief that machine gets (its own paths only), the CR's files it keeps, the inspector's and
the verifier's own lines, the version warning, and `rules` there."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import FROM_AGENTS_MD, changes, host
from conftest import Chantier, Surface, sh
from remote_world import Machine, Remote
from test_watch_events import arrived_line

from chantier import __version__, plugin_files
from chantier.clients import remote
from chantier.commands import holder, login
from chantier.core.records import CrEntry
from chantier.core.repo import Repo
from chantier.forge import journal, state
from chantier.forge.arrival_mark import ARRIVALS_SHOWN, told_mark

ROLES = ("investigator", "coder", "inspector", "verifier", "conflict-resolver", "debugger")


@pytest.fixture
def world(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Remote:
    return Remote(repo, tmp_path, chantier, monkeypatch)


@pytest.fixture
def held(world: Remote) -> Machine:
    """CR-101 taken for the Mac."""
    mac = Machine(world, "Mac")
    assert mac.login()[0] == 0
    code, _, err = world.take("--environment", "Mac")
    assert code == 0, err
    return mac


def _files(mac: Machine) -> Path:
    return Path(mac.world.entry()["places"]["Mac"]["files"])


def _lease(world: Remote) -> int:
    return int(world.entry()["lease"]["n"])


def _read_path(out: list[str]) -> Path:
    found = next(x for x in out if x.startswith("Read ") and x.endswith(" whole, first."))
    return Path(found.removeprefix("Read ").removesuffix(" whole, first."))


def _brief(mac: Machine, *args: object) -> tuple[list[str], str, str]:
    """A brief asked on the Mac: what it printed, the brief's text and stderr."""
    code, out, err = mac.run("brief", *args)
    assert code == 0, err
    return out, _read_path(out).read_text("utf-8"), err


def test_the_main_machine_prints_the_command_the_driver_runs(world: Remote, held: Machine) -> None:
    n = _lease(world)
    code, out, err = world.chantier("brief", "cr-driver", "101", "--lease", n)
    assert code == 0, err
    last = next(x for x in out if x.startswith("Run this first, then read whole the file"))
    assert re.search(rf" brief cr-driver CR-101 --lease {n} --batch \S+$", last), last
    said = "\n".join(out)
    assert _files(held).as_posix() in said and f"{world.repo.as_posix()}/" not in said


def test_every_path_of_a_brief_is_the_machine_s(world: Remote, held: Machine) -> None:
    held.worktree()
    briefs = [("cr-driver", "101", "--lease", _lease(world)), *((r, "101") for r in ROLES)]
    mains = (world.repo.as_posix(), str(world.repo))  # the main machine's clone and its worktrees
    theirs = [f"{main}{after}" for main in mains for after in ("/", "\\", ".worktrees")]
    for args in briefs:
        out, text, _ = _brief(held, *args)
        shown = "\n".join([*out, text])
        assert not [path for path in theirs if path in shown], args
        assert _read_path(out).is_relative_to(held.clone / ".git"), args
        assert _files(held).as_posix() in text, args
    assert (_files(held) / "work").is_dir()
    code, out, err = held.run("rules")
    assert code == 0, err
    named = [Path(x.rsplit(" (", 1)[0]) for x in out if x.endswith(" lines)")]
    assert named and all(x.is_relative_to(held.clone) and x.is_file() for x in named), out


class InSurface(Remote):
    """The same batch of one CR, planned in an external surface: the main machine's clone, its
    worktrees and the planning folder are all apart."""

    def __init__(
        self, surface: Surface, tmp: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.repo, self.source = surface.project, surface.clone
        self.tmp, self.chantier, self.monkeypatch = tmp, chantier, monkeypatch
        monkeypatch.chdir(surface.project)
        host(monkeypatch, "claude")
        (surface.root / "AGENTS.md").write_text("Rules of the surface.\n", encoding="utf-8")
        _, out, _ = chantier("file", "Widget")
        folder = surface.root / out[0].removeprefix("filed ").split(";")[0]
        (folder / "03-change-spec.md").write_text("# Widget\n\nDo it.\n", encoding="utf-8")
        code, _, err = chantier("open", folder, *FROM_AGENTS_MD)
        assert code == 0, err
        monkeypatch.setenv("CHANTIER_BATCH", self.batch()["id"])
        assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
        self.serve()

    def batch(self) -> dict[str, Any]:
        path = self.repo / "changes" / "4-batch" / "batch.json"
        return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]

    def entry(self, cr: str = "") -> dict[str, Any]:
        return next(c for c in self.batch()["crs"] if c["id"] == cr or not cr)


def _blocked_board(surface: Surface) -> tuple[str, str]:
    """Record a running Board whose planning sync git stopped: the start of `status`'s `server:`
    line, and the file of the main machine that git's error names."""
    git_dir = Repo.find().git_dir
    state.write_board(git_dir, "127.0.0.1", 8765, __version__, "x")
    lock = f"{surface.root.as_posix()}/.git/index.lock"
    said = {"state": "blocked", "reason": "git-error", "text": f"Unable to create '{lock}'"}
    state.modify(git_dir, lambda data: data[state.PLANSYNC].update(said))
    return f"server: running, PID {os.getpid()}, chantier {__version__}, ", lock


MAC_CLI = 'uvx --from "/mac/plugin" chantier --skill "/mac/plugin/skills/chantier"'


def _own_plugin_mac(world: Remote) -> Machine:
    """The Mac, logged in with its own plugin copy, not the one these tests run."""
    mac = Machine(world, "Mac")
    for client in (login, remote):
        world.monkeypatch.setattr(client, "cli_command", lambda _repo: MAC_CLI)
    assert mac.login()[0] == 0
    return mac


def test_a_logged_in_machine_is_told_no_path_of_the_main_one(
    surface: Surface, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = InSurface(surface, tmp_path, chantier, monkeypatch)
    mac = _own_plugin_mac(world)
    cr = world.entry()["id"]
    code, _, err = chantier("take", cr, "--epoch", 1, "--environment", "Mac")
    assert code == 0, err
    mac.worktree(cr)
    plugin = plugin_files.skill_dir().parents[1]
    mains = [surface.root, surface.clone, tmp_path / "wt", plugin]
    forbidden = [said for p in mains for said in (p.as_posix(), str(p))]
    asked = [
        ("status",),
        ("status", cr),
        ("brief", "cr-driver", cr, "--lease", world.entry()["lease"]["n"]),
        *(("brief", role, cr) for role in ROLES),
        ("rules",),
    ]
    server, lock = _blocked_board(surface)
    found = []
    for args in asked:
        code, out, err = mac.run(*args)
        assert code == 0, (args, err)
        shown = "\n".join(out)
        if args == ("status",):
            assert f"{server}read-only: http://127.0.0.1:8765/?k=" in shown, shown
            assert "Unable to create '<main machine>/.git/index.lock'" in shown, shown
        if args[0] == "brief":
            shown += _read_path(out).read_text("utf-8")
        found += [(args, x) for x in shown.splitlines() if any(f in x for f in forbidden)]
    assert not found, found
    code, out, err = chantier("status")
    floor = plugin_files.skill_dir().as_posix() + "/references/floor.md"
    assert f"; floor: {floor} (after a compaction, run your brief again)" in out[1], err
    assert any(x.startswith(f"{server}{state.build_source()}, read-only: ") for x in out), out
    assert any(lock in x for x in out), out


@pytest.mark.parametrize("dev", [False, True], ids=["plugin", "dev"])
def test_a_command_status_quotes_is_the_logged_in_machine_s(
    surface: Surface,
    tmp_path: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    dev: bool,
) -> None:
    mac = _own_plugin_mac(InSurface(surface, tmp_path, chantier, monkeypatch))
    monkeypatch.setattr(plugin_files, "is_dev_mode", lambda _repo=None: dev)
    main = Repo.find()
    before = told_mark(main)
    journal.append(main, [arrived_line(n) for n in range(ARRIVALS_SHOWN + 1)], "plansync")
    code, out, err = mac.run("status")
    assert code == 0, err
    quoted = [x.split(" more arrivals: ")[1] for x in out if " more arrivals: " in x]
    assert quoted == [f"{MAC_CLI} watch --once --after {before + ARRIVALS_SHOWN}"]


def test_the_files_arrive_and_keep_what_was_changed_there(world: Remote, held: Machine) -> None:
    folder = changes(world.repo) / world.entry()["path"]
    (folder / "evidence").mkdir(exist_ok=True)
    (folder / "work").mkdir(exist_ok=True)
    (folder / "evidence" / "shot.txt").write_text("one\n", encoding="utf-8")
    (folder / "work" / "verify.md").write_text("Head: 1111111\n", encoding="utf-8")
    spec = folder / "03-change-spec.md"
    spec.write_text("old words\n", encoding="utf-8")
    _, _, err = _brief(held, "coder", "101")
    assert "specification changed" not in err
    files = _files(held)
    assert (files / "STATUS.md").is_file() and (files / spec.name).is_file()
    assert (files / "evidence" / "shot.txt").read_text("utf-8") == "one\n"
    assert (files / "work" / "verify.md").read_text("utf-8") == "Head: 1111111\n"

    spec.write_text("new words\n", encoding="utf-8")
    (files / "evidence" / "shot.txt").write_text("mine\n", encoding="utf-8")
    (folder / "evidence" / "shot.txt").write_text("two\n", encoding="utf-8")
    (folder / "work" / "verify.md").write_text("Head: 2222222\n", encoding="utf-8")
    _, _, err = _brief(held, "coder", "101")
    assert "specification changed since your last copy (" in err and "read it again" in err
    assert (files / spec.name).read_text("utf-8") == "new words\n"
    assert (files / "evidence" / "shot.txt").read_text("utf-8") == "mine\n"
    assert (files / "work" / "verify.md").read_text("utf-8") == "Head: 1111111\n"

    spec.write_text("newer words\n", encoding="utf-8")
    code, out, err = held.run("round", "101", "--lease", _lease(world), "--note", "again")
    assert code == 0, err
    assert any(x.startswith("specification changed since your last copy (") for x in out), out


def test_the_review_lines_are_made_there_and_a_version_is_said(
    world: Remote, held: Machine
) -> None:
    wt = held.worktree()
    (wt / "new.txt").write_text("x\n", encoding="utf-8")
    files = _files(held)
    world.board.ctx.version = "0.0.1"
    _, text, err = _brief(held, "inspector", "101")
    assert "the Board 0.0.1: update the older one" in err
    copy = files / "work" / "scratch" / "inspector-diff-1.patch"
    assert f"diff under review saved: {copy.as_posix()}" in text
    assert "+x" in copy.read_text("utf-8")
    note = files / "work" / "verify.md"
    note.write_text(f"Head: {sh('git', 'rev-parse', 'HEAD', cwd=wt)}\n", encoding="utf-8")
    _, text, _ = _brief(held, "verifier", "101")
    assert f"previous findings: {note.as_posix()}" in text
    assert "{review lines}" not in text


def test_a_machine_that_does_not_hold_the_cr_gets_no_brief(world: Remote, held: Machine) -> None:
    pc = Machine(world, "PC")
    assert pc.login()[0] == 0
    briefs = [("cr-driver", "101", "--lease", _lease(world)), ("coder", "101")]
    for args in briefs:
        code, _out, err = pc.run("brief", *args)
        assert code == 3 and "CR-101 is with a Driver on Mac; this machine is PC: stop" in err, err  # noqa: PLR2004
    for clone in (world.repo, pc.clone):
        assert not list((clone / ".git" / "chantier").glob("briefs/**/*.md")), clone
    assert not _files(held).exists()


def test_the_surface_s_rules_go_with_the_files_they_link(surface: Surface) -> None:
    (surface.root / "docs").mkdir(exist_ok=True)
    (surface.root / "docs" / "sync.md").write_text("how\n", encoding="utf-8")
    (surface.root / "AGENTS.md").write_text("See [sync](docs/sync.md).\n", encoding="utf-8")
    cr = CrEntry(id="CR-101", path="1-inbox/absent")
    carried = holder._files(Repo.find(project="demo"), cr)  # what a brief carries
    assert {"surface/AGENTS.md", "surface/docs/sync.md"} <= set(carried)
