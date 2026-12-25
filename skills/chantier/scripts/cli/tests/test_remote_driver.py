"""A CR whose Driver runs on another machine: the machine's login, `take --environment`, what the
main machine reads of a worktree it cannot see, the refusal of a command from the wrong machine,
what is left there at the end, and that nothing of the machine is published."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from api_client import call_op
from batch_helpers import batch_of, changes, events, record, write_record
from conftest import Chantier, sh
from remote_world import BOARD_URL, COMMIT, Machine, Remote, stacked_on

from chantier.board import key as keys
from chantier.board import routes
from chantier.board.context import Request
from chantier.clients import elsewhere
from chantier.clients import profiles as store
from chantier.commands import chain_check, place, tidy
from chantier.core import observation
from chantier.core.repo import Repo
from chantier.forge import journal
from chantier.history import cr_entry
from chantier.lifecycle.session import RenderedBatch
from chantier.status.advice import read_facts

USAGE, PRECONDITION, CONFLICT = 1, 2, 3


@pytest.fixture
def world(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Remote:
    return Remote(repo, tmp_path, chantier, monkeypatch)


@pytest.fixture
def mac(world: Remote) -> Machine:
    machine = Machine(world, "Mac")
    code, out, err = machine.login()
    assert code == 0, err
    assert "registered as Mac: take <cr> --environment Mac" in out
    return machine


@pytest.fixture
def held(world: Remote, mac: Machine) -> Machine:
    """CR-101 taken for the Mac."""
    code, _, err = world.take("--environment", "mac")
    assert code == 0, err
    return mac


def _registry(world: Remote) -> str:
    return (world.repo / ".git" / "chantier" / "environments.json").read_text("utf-8")


def test_a_login_under_a_name(world: Remote, mac: Machine) -> None:
    assert "Mac" in _registry(world) and world.board.key not in _registry(world)
    assert sh("git", "status", "--porcelain", cwd=mac.clone) == ""  # nothing written there
    assert not (mac.clone / ".agents").exists()
    code, out, err = mac.run("status")  # its folder has another name than the project
    assert code == 0 and any(x.startswith("CR-101 ") for x in out), err
    assert mac.run("logout")[0] == 0 and "Mac" not in _registry(world)


def test_a_login_in_a_clone_of_an_absent_surface(world: Remote) -> None:
    mac = Machine(world, "Mac")
    text = "## chantier\n\n- planning: https://github.com/nobody/absent, projects/demo\n"
    (mac.clone / "AGENTS.md").write_text(text, encoding="utf-8")
    before = sh("git", "status", "--porcelain", "--ignored", cwd=mac.clone)
    code, out, err = mac.login()
    assert code == 0 and "registered as Mac" in "\n".join(out), err
    assert sh("git", "status", "--porcelain", "--ignored", cwd=mac.clone) == before
    assert not (mac.clone / ".agents").exists() and not (mac.clone / ".gitignore").exists()


def test_a_login_again_without_a_name_unregisters(world: Remote, mac: Machine) -> None:
    link = f"{BOARD_URL}?k={world.board.key}"
    code, out, err = mac.run("login", link, "--project", world.repo.name)
    assert code == 0 and f"no longer registered as Mac for {world.repo.name}" in out, err
    assert "Mac" not in _registry(world)


def test_an_unread_worktree_is_said(
    world: Remote, held: Machine, monkeypatch: pytest.MonkeyPatch
) -> None:
    held.worktree()

    def broken(*_: object) -> None:
        raise OSError("disk gone")

    monkeypatch.setattr(elsewhere, "_observe", broken)
    _, _, err = held.run("next", "CR-101")
    assert "could not be read (disk gone): the Board answers from what it was told" in err


@pytest.mark.parametrize(
    ("read_only", "outside", "said"),
    [(True, False, "needs the private link"), (False, True, "no clone of the project here")],
)
def test_a_refused_login_stores_nothing(
    world: Remote, read_only: bool, outside: bool, said: str
) -> None:
    pc = Machine(world, "PC")
    if outside:
        pc.clone = world.tmp  # not a git repository
    code, _, err = pc.login(read_only=read_only)
    assert code == USAGE and said in err, err
    assert not (pc.config / "profiles.json").exists()
    assert not (world.repo / ".git" / "chantier" / "environments.json").exists()


def test_an_older_profile_still_loads(_config_home: Path) -> None:
    old = dict.fromkeys(("url", "key", "served", "version", "saved"), "x")
    profile = {**old, "access": "write", "projects": ["p"], "origin": None}
    stored = {"default": "a", "profiles": {"a": profile}}
    store.path().write_text(json.dumps(stored), encoding="utf-8")
    assert store.load().items["a"].environment == ""


def test_take_records_the_machine(world: Remote, held: Machine) -> None:
    entry = world.entry()
    assert entry["environment"] == "Mac"  # the registered spelling
    assert entry["places"]["Mac"]["worktree"].endswith("my-copy.worktrees/batch-01-CR-101")
    code, out, _ = world.chantier("next", "CR-101")
    assert code == 0 and out[0] == "CR-101 on Mac", out
    _, out, _ = world.chantier("handoff", "CR-101")
    line = next(x for x in out if x.startswith("worktree: "))
    assert line.endswith("on Mac; not seen yet on Mac"), line
    _, out, _ = world.chantier("status")
    assert any(x.startswith("CR-101 working on Mac, not heard yet ") for x in out), out


ONLY = "only a CR Driver goes elsewhere"


@pytest.mark.parametrize(
    ("kind", "argv", "said"),
    [
        (
            "change",
            ("take", "CR-101", "--environment", "PC"),
            "PC has not logged in for proj (logged in: Mac): on it, in its clone, run chantier "
            "login <link> --environment PC --project proj",
        ),
        ("release", ("take", "CR-101", "--environment", "Mac"), ONLY),
        ("pruning", ("take", "CR-101", "--environment", "Mac"), ONLY),
        ("study", ("take", "CR-101", "--environment", "Mac"), ONLY),
        ("change", ("take", "stack", "--environment", "Mac"), ONLY),
        ("change", ("order", "qa", "--note", "x", "--environment", "Mac"), ONLY),
    ],
)
def test_take_refuses_and_records_nothing(
    world: Remote, mac: Machine, kind: str, argv: tuple[str, ...], said: str
) -> None:
    data = record(world.repo)
    data["crs"][0]["kind"] = kind
    write_record(world.repo, data)
    epoch = ("--epoch", 1) if argv[0] == "take" else ()
    code, _, err = world.chantier(*argv, *epoch)
    assert code == PRECONDITION and said in err, err
    assert record(world.repo) == data


def _event(repo: Path, kind: str) -> dict[str, Any]:
    return next(e for e in reversed(events(repo)) if e["kind"] == kind)


def test_the_reads_come_from_what_the_machine_says(world: Remote, held: Machine) -> None:
    worktree = held.worktree()
    (worktree / "loose.txt").write_text("x\n", encoding="utf-8")
    code, _, err = held.run("round", "CR-101")
    assert code == 0, err
    head = sh("git", "rev-parse", "HEAD", cwd=worktree)
    assert _event(world.repo, "round")["wt_head"] == head
    assert world.entry()["places"]["Mac"]["seen"]["changed"] == 1
    lease = world.chantier.leases["CR-101"]  # type: ignore[attr-defined]
    ready = ("handback", "CR-101", "ready", "done", "--no-pr")
    code, _, err = held.run(*ready)
    assert code == PRECONDITION and "uncommitted changes" in err, err
    (worktree / "loose.txt").unlink()
    head = held.commit("work.txt")
    code, _, err = held.run("phase", "CR-101", "rebase", "--lease", lease)
    assert code == 0, err
    moved = _event(world.repo, "phase")
    base = sh("git", "rev-parse", "main", cwd=world.repo)
    assert (moved["head"], moved["base_sha"]) == (head, base)
    code, out, err = held.run(*ready)  # its commit is not in the main clone: said, not guessed
    assert code == 0, err
    assert any("own commits not counted" in x for x in out), out


def test_the_chain_and_the_step_wait_for_the_push(world: Remote, held: Machine) -> None:
    repo = Repo.find(readonly=True)
    sh(*COMMIT, "--allow-empty", "-m", "below", cwd=world.repo)
    below = sh("git", "rev-parse", "HEAD", cwd=world.repo)
    d = stacked_on(world, below)
    assert chain_check.off_chain_lines(repo, d, d.crs[1]) == ["off chain: not seen yet on Mac"]
    head = held.commit("work.txt")
    assert held.run("round", "CR-101")[0] == 0
    d = stacked_on(world, below)
    c = d.crs[1]
    assert read_facts(repo, c, d).head == head
    assert chain_check.off_chain_lines(repo, d, c) == [] and place.holding(repo, c, head) is None
    sh("git", "fetch", "--quiet", str(held.clone), c.branch, cwd=world.repo)  # as after its push
    (line,) = chain_check.off_chain_lines(repo, d, c)
    assert line.startswith(f"off chain: head {head[:7]} lacks CR-100's head {below[:7]}"), line
    assert place.holding(repo, c, head) == world.repo  # where a carried pass is read


def test_the_main_machine_uses_its_own_worktree_once_the_lease_has_ended(
    world: Remote, mac: Machine
) -> None:
    assert world.take()[0] == 0
    entry = world.entry()
    own = Path(entry["worktree"])
    sh("git", "worktree", "add", "--quiet", "-b", entry["branch"], str(own), cwd=world.repo)
    moved = world.take("--environment", "Mac", "--reclaim", "--note", "to the Mac")
    assert moved[0] == 0, moved[2]
    head = mac.commit("work.txt")
    assert mac.run("round", "CR-101")[0] == 0
    repo = Repo.find(readonly=True)

    def read() -> tuple[str, str]:
        observation.receive(None)  # as a process of the main machine
        d = batch_of(world.repo)
        return read_facts(repo, d.crs[0], d).head, place.round_print(d.crs[0])["wt_head"]

    handover = ("order", "handover", "CR-101")
    code, _, err = world.chantier(*handover)
    assert code == PRECONDITION and "is with a Driver on Mac" in err, err
    sh(*COMMIT, "--allow-empty", "-m", "restacked", cwd=own)
    restacked = sh("git", "rev-parse", "HEAD", cwd=own)
    assert read() == (head, head)  # the Driver's lease is live: the Mac's word
    sh("git", "reset", "--quiet", "--hard", "HEAD~1", cwd=own)
    assert mac.run("handback", "CR-101", "blocked", "restack")[0] == 0
    assert read() == (head, head)  # ended, but the worktree here is the one left at the move
    sh("git", "reset", "--quiet", "--hard", restacked, cwd=own)
    assert read() == (restacked, restacked)
    _, out, _ = world.chantier("handoff", "CR-101")
    line = next(x for x in out if x.startswith("worktree: "))
    assert line.startswith(f"worktree: {entry['worktree']} ") and " on Mac" not in line, line
    code, out, err = world.chantier(*handover)
    assert code == 0 and any(x.startswith(f"worktree: {own.as_posix()},") for x in out), err


@pytest.mark.parametrize("pushed", [True, False])  # merged and closed; dropped and closed
def test_what_is_left_on_the_machine(world: Remote, held: Machine, pushed: bool) -> None:
    head = held.commit("work.txt")
    lease = world.chantier.leases["CR-101"]  # type: ignore[attr-defined]
    if pushed:
        sh("git", "remote", "set-url", "--push", "origin", str(world.repo), cwd=held.clone)
        assert held.run("push", "CR-101", "--lease", lease)[0] == 0
    assert held.run("round", "CR-101")[0] == 0
    d = batch_of(world.repo)
    d.crs[0].status = "merged"
    d.crs[0].agent = None
    (line,), _ = tidy.clean_merged(Repo.find(readonly=True), d)
    worktree, branch = held.worktree().as_posix(), world.entry()["branch"]
    assert line.startswith(f"cleanup: CR-101 on Mac kept: {worktree} and "), line
    if pushed:
        assert f"worktree remove {worktree}, git -C " in line and f"branch -D {branch}, " in line
    else:
        assert f"holds work not pushed (head {head[:7]}, 0 files)" in line and "git -C" not in line
    assert held.run("handback", "CR-101", "ready", "done", "--no-pr")[0] == 0
    if pushed:
        assert world.chantier("order", "accept", "CR-101", "--note", "ok")[0] == 0
    else:  # the CR leaves the batch: its folder gets a `formerly.json`
        assert world.chantier("order", "drop", "CR-101", "--note", "ready")[0] == 0
        assert world.chantier("cancel", "CR-101", "--epoch", 1)[0] == 0
    code, out, err = world.chantier("close", "--unpriced")
    assert code == 0, err
    assert line.partition("; here ")[0] in out, out
    code, _, err = world.chantier("close", "--unpriced", "--yes")
    assert code == 0, err
    there = held.clone.parent.name + "/my-copy"
    names = {"STATUS.md", "STATUS.json", "batch-01.md", "batch-01.json", "formerly.json"}
    published = [p for p in changes(world.repo).rglob("*") if p.name in names]
    expected = {"batch-01.md", "batch-01.json"} | (set() if pushed else {"formerly.json"})
    assert expected <= {p.name for p in published}, published
    assert all(there not in p.read_text("utf-8") for p in published)


def test_a_hand_back_from_the_main_machine_appends_nothing(world: Remote) -> None:
    assert world.take()[0] == 0
    code, _, err = world.chantier("handback", "CR-101", "blocked", "here")
    assert code == 0, err
    repo = Repo.find(readonly=True)
    read = journal.read(repo.store, repo.changes)[0]
    assert [e for e in read if e.get("kind") == "handback"] == []


@pytest.mark.parametrize("result", ["ready", "blocked"])
def test_a_hand_back_from_elsewhere_wakes_the_watcher(
    world: Remote, held: Machine, result: str
) -> None:
    def lines() -> list[tuple[str, str, bool]]:
        repo = Repo.find(readonly=True)
        read = journal.read(repo.store, repo.changes)[0]
        return [(e["unit"], e["text"], e["wakes"]) for e in read if e.get("kind") == "handback"]

    held.commit("work.txt")
    extra = ("--no-pr",) if result == "ready" else ()
    code, out, err = held.run("handback", "CR-101", result, "why", *extra)
    assert code == 0, err
    assert lines() == [("CR-101", out[0], True)]


def test_a_carried_pass_is_read_in_the_main_clone(world: Remote, held: Machine) -> None:
    passed = held.commit("work.txt")
    worktree, branch = held.worktree(), world.entry()["branch"]
    fetch = ("git", "fetch", "--quiet", str(held.clone), f"+{branch}:refs/remotes/origin/{branch}")
    sh(*fetch, cwd=world.repo)
    base = sh("git", "rev-parse", "main", cwd=world.repo)
    with RenderedBatch(Repo.find(), "batch-01", actor="driver") as b:
        ran = {"head": passed, "base": base, "command": "true", "name": "t", "run": "1"}
        b.log("gate", "CR-101", result="pass", **ran)
    sh(*COMMIT, "--allow-empty", "-m", "main moved", cwd=world.repo)
    sh("git", "update-ref", "refs/remotes/origin/main", "main", cwd=world.repo)  # its fetch
    sh("git", "fetch", "--quiet", str(world.repo), "main", cwd=worktree)
    sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "rebase", "FETCH_HEAD", cwd=worktree)
    head = sh("git", "rev-parse", "HEAD", cwd=worktree)
    sh(*fetch, cwd=world.repo)
    data = record(world.repo)
    data["crs"][0]["head"] = head
    write_record(world.repo, data)
    code, out, err = world.chantier("handoff", "CR-101")
    assert code == 0, err
    said = f"  [x] long gate passed carried from {passed[:7]} (clean rebase onto main)"
    assert said in out, "\n".join(out)


def test_a_command_from_the_wrong_machine(world: Remote, held: Machine) -> None:
    lease = world.chantier.leases["CR-101"]  # type: ignore[attr-defined]
    pc = Machine(world, "PC")
    assert pc.login()[0] == 0
    before = record(world.repo)
    for run, here in ((pc.run, "PC"), (world.chantier, "the main machine")):
        code, _, err = run("round", "CR-101", "--lease", lease)
        assert code == CONFLICT, err
        assert f"CR-101 is with a Driver on Mac; this machine is {here}: stop" in err
    assert record(world.repo) == before

    held.commit("work.txt")
    assert held.run("round", "CR-101")[0] == 0
    code, out, err = world.take("--environment", "PC", "--reclaim", "--note", "Mac is off")
    assert code == 0, err
    said = next(x for x in out if x.startswith("moved from Mac: "))
    assert "holds work not pushed (head " in said and "0 files changed, seen " in said, said
    code, _, err = held.run("round", "CR-101", "--lease", lease)
    assert code == CONFLICT and "PC" in err, err  # the old lease


def test_nothing_of_the_machine_is_published(world: Remote, held: Machine) -> None:
    held.commit("work.txt")
    assert held.run("round", "CR-101")[0] == 0
    there = held.clone.parent.name + "/my-copy"
    (folder,) = [x.parent for x in changes(world.repo).glob("4-batch/*/*/STATUS.json")]
    for name in ("STATUS.md", "STATUS.json"):
        text = (folder / name).read_text("utf-8")
        assert "on Mac" in text and there not in text, name
    for op in ("project.state", "dashboard.get"):
        args = {"project": world.board.id}
        status, data = call_op(world.board.ctx, world.read_key, op, args)
        assert status == 200 and there not in json.dumps(data), op  # noqa: PLR2004
    entry = cr_entry(batch_of(world.repo).crs[0], {})
    assert there not in json.dumps(entry) and "places" not in entry
    assert world.chantier("order", "drop", "CR-101", "--note", "ready")[0] == 0
    code, out, err = world.chantier("cancel", "CR-101", "--epoch", 1)
    assert code == 0, err
    assert "CR-101 ran on Mac: nothing there was removed or stopped" in out
    (formerly,) = changes(world.repo).rglob("formerly.json")
    text = formerly.read_text("utf-8")
    assert "places" not in text and "environment" not in text and there not in text


def test_the_read_key_reads_no_path_of_the_machine(world: Remote, held: Machine) -> None:
    held.commit("work.txt")
    assert held.run("round", "CR-101")[0] == 0
    there = held.clone.parent.name + "/my-copy"
    ctx, args = world.board.ctx, {"project": world.board.id}
    status, tree = call_op(ctx, world.read_key, "project.tree", {**args, "path": "."})
    names = [f["path"] for f in tree["files"]]
    (batch,) = [x for x in names if x.startswith("4-batch/") and x.endswith("/batch.json")]
    private = call_op(ctx, world.board.key, "project.file", {**args, "path": batch})[1]["text"]
    assert there in private and '"places"' in private, status
    head = {"host": "board", keys.HEADER: world.read_key}
    route = f"/api/v1/projects/{world.board.id}/file"
    for name in [*names, batch.upper()]:
        got = call_op(ctx, world.read_key, "project.file", {**args, "path": name})[1]
        reply = routes.handle(ctx, Request("GET", route, {"path": name}, head))
        for seen in (got.get("text", ""), reply.body.decode("utf-8", "replace")):
            assert there not in seen and '"places"' not in seen, name
