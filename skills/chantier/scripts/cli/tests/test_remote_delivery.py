"""`verdict`, `ship`, `handback ready` and `note --draft` for a CR held on another machine: the
files carried with them, the head on the remote and the main clone's one fetch, and what is
refused, recording nothing."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, events, name_gate, record, write_record
from conftest import Chantier, sh
from remote_world import COMMIT, Machine, Remote, stacked_on

from chantier.board.api.times import MAX_FRAME
from chantier.clients import remote
from chantier.commands import delivery

USAGE, PRECONDITION, CONFLICT, EXTERNAL = 1, 2, 3, 4
PR = "https://gitlab.example.com/acme/demo/-/merge_requests/1"
ORIGIN = "git@gitlab.example.com:acme/demo.git"


@pytest.fixture
def world(
    repo: Path, tmp_path: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> Remote:
    return Remote(repo, tmp_path, chantier, monkeypatch)


@pytest.fixture
def mac(world: Remote) -> Machine:
    """CR-101 taken for a Mac with one commit there, not pushed. `hub.git` stands for the remote:
    the Mac pushes to it, the main clone fetches from it."""
    name_gate(world.repo, "ok", "python -c pass")
    sh("git", "update-ref", "refs/remotes/origin/main", "HEAD", cwd=world.repo)
    machine = Machine(world, "Mac")
    assert machine.login()[0] == 0
    code, _, err = world.take("--environment", "Mac")
    assert code == 0, err
    hub = world.tmp / "hub.git"
    sh("git", "init", "--quiet", "--bare", str(hub))
    sh("git", "config", f"url.{hub.as_posix()}.insteadOf", ORIGIN, cwd=world.repo)
    sh("git", "remote", "set-url", "--push", "origin", str(hub), cwd=machine.clone)
    machine.commit("a.txt")
    return machine


def _lease(world: Remote) -> int:
    return int(world.entry()["lease"]["n"])


def _head(machine: Machine) -> str:
    return sh("git", "rev-parse", "HEAD", cwd=machine.worktree())


def _push(machine: Machine) -> None:
    sh("git", "push", "--quiet", "--force", "origin", "HEAD", cwd=machine.worktree())


def _files(machine: Machine) -> Path:
    """The CR's files folder on the machine."""
    worktree = machine.worktree()
    folder = worktree.with_name(f"{worktree.name}-files")
    for sub in ("work", "evidence"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    return folder


def _write(machine: Machine, rel: str, text: str) -> Path:
    path = _files(machine) / rel
    path.write_text(text, encoding="utf-8")
    return path


def _cr_folder(world: Remote) -> Path:
    return changes(world.repo) / str(world.entry()["path"])


def _of(world: Remote, kind: str) -> list[dict[str, Any]]:
    return [e for e in events(world.repo) if e["kind"] == kind and e.get("cr") == "CR-101"]


def _tracked(world: Remote) -> list[str]:
    out = sh("git", "for-each-ref", "--format=%(refname) %(objectname)", cwd=world.repo)
    return [ln for ln in out.splitlines() if ln.startswith("refs/remotes/")]


def test_verdict_ship_and_handback_from_the_machine(world: Remote, mac: Machine) -> None:
    world.monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
    lease, head, branch = _lease(world), _head(mac), world.entry()["branch"]
    _write(mac, "work/verify.md", f"Head: {head}\n")
    _write(mac, "work/pr-body.md", "# PR\n\n## Known gaps\n\nNone\n")
    _write(mac, "evidence/run.txt", "ok\n")
    (_files(mac) / "evidence" / "video.bin").write_bytes(b"x" * MAX_FRAME)
    verdict = ("verdict", "CR-101", "VERIFIED", "--lease", lease)
    code, _, err = mac.run(*verdict)
    assert code == PRECONDITION and f"head {head[:7]} is not on origin: push it" in err, err
    _push(mac)
    before = _tracked(world)
    code, _, err = mac.run(*verdict)
    assert code == 0, err
    assert "more than the Board takes in one request (4 MB): evidence/video.bin" in err
    assert set(_tracked(world)) - set(before) == {f"refs/remotes/origin/{branch} {head}"}
    kept = sorted(p.name for p in (_cr_folder(world) / "evidence").iterdir())
    assert kept == ["run.txt"] and (_cr_folder(world) / "work" / "verify.md").is_file()
    code, _, err = mac.run("ship", "CR-101", PR, "--lease", lease)
    assert code == 0, err
    assert mac.run("gate", "CR-101", "ok", "--lease", lease)[0] == 0
    code, _, err = mac.run("handback", "CR-101", "ready", PR, "--lease", lease)
    assert code == 0, err
    assert world.entry()["status"] == "ready" and len(_of(world, "handback")) == 1
    assert "Known gaps" in (_cr_folder(world) / "work" / "pr-body.md").read_text("utf-8")


def test_the_base_is_the_one_the_machine_sits_on(world: Remote, mac: Machine) -> None:
    """The default branch moved, fetched on the Mac only: the verdict judges the head on it."""
    path = mac.worktree()
    sh(*COMMIT, "--allow-empty", "-m", "moved main", cwd=path)
    moved = sh("git", "rev-parse", "HEAD", cwd=path)
    sh("git", "update-ref", "refs/remotes/origin/main", moved, cwd=path)
    mac.commit("b.txt")
    _push(mac)
    _write(mac, "work/verify.md", f"Head: {_head(mac)}\n")
    code, _, err = mac.run("verdict", "CR-101", "VERIFIED", "--lease", _lease(world))
    assert code == 0, err
    assert [e["base"] for e in _of(world, "verdict")] == [moved]


def test_a_failed_fetch_records_and_saves_nothing(world: Remote, mac: Machine) -> None:
    _push(mac)
    _write(mac, "work/verify.md", f"Head: {_head(mac)}\n")
    sh(
        "git",
        "config",
        "--remove-section",
        f"url.{(world.tmp / 'hub.git').as_posix()}",
        cwd=world.repo,
    )
    gone = (world.tmp / "gone.git").as_posix()
    sh("git", "config", f"url.{gone}.insteadOf", ORIGIN, cwd=world.repo)
    before = _tracked(world)
    code, _, err = mac.run("verdict", "CR-101", "VERIFIED", "--lease", _lease(world))
    assert code == EXTERNAL and "gone.git" in err and "nothing recorded" in err, err
    assert _of(world, "verdict") == [] and _tracked(world) == before
    assert not (_cr_folder(world) / "work" / "verify.md").exists()


def _forged(*names: str) -> Callable[[Remote], None]:
    """A client that sends files under names no machine sends."""

    def change(world: Remote) -> None:
        answer = remote.post

        def post(url: str, key: str, op: str, body: dict[str, Any], timeout: float) -> remote.Reply:
            body["caller"]["files"] = {"work/verify.md": "eA==", **dict.fromkeys(names, "eA==")}
            return answer(url, key, op, body, timeout)

        world.monkeypatch.setattr(remote, "post", post)

    return change


@pytest.mark.parametrize(
    ("name", "change"),
    [
        ("work/state.json", _forged("work/state.json")),
        ("evidence/../../x", _forged("evidence/../../x")),
        ("/x", _forged("/x")),
        ("evidence\\\\x", _forged("evidence\\x")),
        ("third machine", None),
        ("old lease", None),
        ("main machine", None),
        ("uncommitted work", None),
        ("another branch", None),
    ],
)
def test_what_is_not_taken_records_nothing(
    world: Remote, mac: Machine, name: str, change: Callable[[Remote], None] | None
) -> None:
    _push(mac)
    _write(mac, "work/verify.md", f"Head: {_head(mac)}\n")
    run, lease = mac.run, _lease(world)
    code, said = PRECONDITION, "is not a file a command carries"
    if change:
        change(world)
    elif name == "third machine":
        other = Machine(world, "PC")
        assert other.login()[0] == 0
        run, code, said = other.run, CONFLICT, "with a Driver on Mac"
    elif name == "uncommitted work":
        (mac.worktree() / "b.txt").write_text("x\n", encoding="utf-8")
        said = "a verdict binds to a head"
    elif name == "another branch":
        sh("git", "checkout", "--quiet", "--detach", cwd=mac.worktree())
        said = "check out chantier/"
    elif name == "old lease":
        lease, code, said = lease + 1, CONFLICT, "claim lost"
    else:
        run, said = world.chantier, "held on Mac: run it there"
    got, _, err = run("verdict", "CR-101", "VERIFIED", "--lease", lease)
    assert (got, said in err) == (code, True), err
    assert _of(world, "verdict") == []
    # the command's own checks come after the files are saved, where a local Driver writes them
    saved = name == "uncommitted work"
    assert (_cr_folder(world) / "work" / "verify.md").exists() == saved


def test_a_link_is_not_sent(world: Remote, mac: Machine) -> None:
    _push(mac)
    outside = world.tmp / "secret.txt"
    outside.write_text("x\n", encoding="utf-8")
    try:
        (_files(mac) / "evidence" / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("this machine creates no symbolic link")
    code, _, err = mac.run("verdict", "CR-101", "NOT VERIFIED", "--lease", _lease(world))
    assert code == PRECONDITION and "a link is not carried" in err, err
    assert _of(world, "verdict") == []


def test_a_note_draft_is_carried(world: Remote, mac: Machine) -> None:
    draft = _write(mac, "work/question.md", "Which one?\n")
    code, _, err = mac.run("note", "CR-101", "--draft", draft, "--lease", _lease(world))
    assert code == 0, err
    saved = _cr_folder(world) / "work" / "question.md"
    assert saved.read_text("utf-8") == "Which one?\n"
    assert record(world.repo)["crs"][0]["drafts"] == [saved.resolve().as_posix()]


def test_a_pass_at_a_head_never_pushed_does_not_carry(world: Remote, mac: Machine) -> None:
    world.monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
    lease, first = _lease(world), _head(mac)
    assert mac.run("gate", "CR-101", "ok", "--lease", lease)[0] == 0
    sh(*COMMIT, "--amend", "-m", "again", cwd=mac.worktree())
    _push(mac)
    _write(mac, "work/verify.md", f"Head: {_head(mac)}\n")
    assert mac.run("ship", "CR-101", PR, "--lease", lease)[0] == 0
    assert mac.run("verdict", "CR-101", "VERIFIED", "--lease", lease)[0] == 0
    code, _, err = mac.run("handback", "CR-101", "ready", PR, "--lease", lease)
    assert code == PRECONDITION and f"{first[:7]} cannot be read" in err, err
    assert _of(world, "handback") == []


def test_a_note_at_another_head_or_lacking_a_point_is_no_pass(world: Remote, mac: Machine) -> None:
    _push(mac)
    spec = _cr_folder(world) / "03-change-spec.md"
    spec.write_text("## Evidence\n\n- **C1**: a\n- **C2**: b\n", encoding="utf-8")
    lease, head = _lease(world), _head(mac)
    for note, said in (
        (f"Head: {'1' * 40}\nC1: ok\nC2: ok\n", "1111111"),
        (f"Head: {head}\nC1: ok\n", "none for C2"),
    ):
        _write(mac, "work/verify.md", note)
        code, _, err = mac.run("verdict", "CR-101", "VERIFIED", "--lease", lease)
        assert code == PRECONDITION and said in err, err
    assert _of(world, "verdict") == []


def test_ship_refuses_a_head_off_the_chain_or_with_a_merge_commit(
    world: Remote, mac: Machine
) -> None:
    world.monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
    lease, there = _lease(world), mac.worktree()
    ship = ("ship", "CR-101", PR, "--lease", lease)
    sh(*COMMIT, "--allow-empty", "-m", "below", cwd=world.repo)
    d = stacked_on(world, sh("git", "rev-parse", "HEAD", cwd=world.repo))
    unstacked = record(world.repo)
    write_record(world.repo, d.to_data())
    _push(mac)
    code, _, err = mac.run(*ship)
    assert code == PRECONDITION and "branch not based on CR-100's head" in err, err

    write_record(world.repo, unstacked)
    branch = world.entry()["branch"]
    sh("git", "checkout", "--quiet", "-b", "side", "HEAD~1", cwd=there)
    mac.commit("side.txt")
    sh("git", "checkout", "--quiet", branch, cwd=there)
    sh(*COMMIT[:5], "merge", "--quiet", "--no-ff", "-m", "merge", "side", cwd=there)
    _push(mac)
    code, _, err = mac.run(*ship)
    assert code == PRECONDITION and "holds a merge commit" in err, err
    assert _of(world, "ship") == []
