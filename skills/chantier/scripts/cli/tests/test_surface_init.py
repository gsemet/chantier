"""`init` in a planning surface (CR-679): the files it completes, what it prints and what it
refuses, on temporary surfaces; a local bare repository stands for the remote."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from conftest import Chantier, live_writer, sh

from chantier.commands import surface_init
from chantier.commands.declared_surface import declaration
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE
from chantier.core.repo import Repo
from chantier.forge import state as forge_state
from chantier.plansync import lines as sync_lines

GIT = ("git", "-c", "user.name=t", "-c", "user.email=t@example.com")
ORIGIN = "https://github.com/acme/plan.git"
GATE = "long_gate:\n  commands:\n    scenario: just scenario\n"
STAGES = 8


@pytest.fixture(scope="session")
def bare_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`widget.git`, whose default branch is `trunk`."""
    at = tmp_path_factory.mktemp("remote")
    sh("git", "init", "--quiet", "-b", "trunk", str(at / "src"))
    (at / "src" / "AGENTS.md").write_text("# Widget\n", encoding="utf-8")
    sh("git", "add", ".", cwd=at / "src")
    sh(*GIT, "commit", "-qm", "init", cwd=at / "src")
    sh("git", "clone", "--quiet", "--bare", "src", "widget.git", cwd=at)
    return at / "widget.git"


@pytest.fixture
def bare(bare_template: Path, tmp_path: Path) -> str:
    shutil.copytree(bare_template, tmp_path / "remotes" / "widget.git")
    return (tmp_path / "remotes" / "widget.git").resolve().as_posix()


@pytest.fixture
def root(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty planning surface with a running planning sync; the session runs in it."""
    at = tmp_path / "work" / "surface"
    sh("git", "init", "--quiet", "-b", "main", str(at))
    sh("git", "remote", "add", "origin", ORIGIN, cwd=at)
    monkeypatch.chdir(at)
    live_writer(at.resolve() / ".git")
    return at.resolve()


def init(chantier: Chantier, root: Path, *args: str, name: str = "widget") -> list[str]:
    code, out, err = chantier("--project", root / "projects" / name, "init", *args)
    assert code == 0, err
    return out


def starting(out: list[str], head: str) -> list[str]:
    return [line for line in out if line.startswith(head)]


def tree(folder: Path) -> dict[str, bytes | None]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() if p.is_file() else None
        for p in folder.rglob("*")
        if ".git" not in p.relative_to(folder).parts and not p.name.endswith(".lock")
    }


def clone(root: Path, remote: str) -> Path:
    at = root.parent / "widget"
    sh("git", "clone", "--quiet", remote, str(at))
    return at


def no_sync(git_dir: Path, how: str) -> None:
    def change(data: dict[str, object]) -> None:
        if how == "off":
            data.pop(forge_state.PLANSYNC, None)
        else:
            data[forge_state.PLANSYNC]["state"] = how  # type: ignore[index]

    forge_state.modify(git_dir, change)


def test_a_new_project_is_created_from_its_remote_and_completed_by_a_second_run(
    root: Path, chantier: Chantier, bare: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    out = init(chantier, root, "--remote", bare)
    project = root / "projects" / "widget"
    assert out[0] == f"created projects/ in {root.as_posix()}, taken as the planning surface"
    assert len(starting(out, "created projects/widget/")) == 3 + STAGES
    said = (project / "project.md").read_text(encoding="utf-8")
    assert f"- Remote: [remotes/widget]({bare})\n- Default branch: `trunk`.\n" in said
    assert "- Checkout: [checkout.yml](checkout.yml)\n- Archive in the PR: no\n" in said
    assert (project / "checkout.yml").read_text(encoding="utf-8") == (
        "repo: ../../../widget/\nworktrees: ../../../widget.worktrees/\n"
    )
    assert all(
        line.startswith("#")
        for line in (project / "chantier.yaml").read_text(encoding="utf-8").splitlines()
    )
    assert (project / "changes" / ".gitignore").is_file()
    found = Repo.find(project=str(project), readonly=True)
    assert (found.clone, found.worktrees, found.archive_in_pr) == (
        root.parent / "widget",
        root.parent / "widget.worktrees",
        False,
    )
    for command in ("validate", "playbook"):
        code, _, err = chantier("--project", project, command)
        assert code == 0, (command, err)

    before = tree(root)
    again = init(chantier, root)  # past ten lines: nothing is cut
    assert len(starting(again, "exists  projects/widget/")) == 3 + STAGES
    assert not starting(again, "created") and not starting(again, "differs")
    assert tree(root) == before and again[-1].startswith("left: ")


@pytest.mark.parametrize(
    ("held", "text"),
    [
        ("changes/1-inbox/idea/request.md", "an idea\n"),
        ("project.md", "# Widget\n\n- Remote: https://github.com/acme/widget\n"),
        ("chantier.yml", "batch:\n  slots: 2\n"),
    ],
    ids=["only-changes", "only-project-md", "a-yml-configuration"],
)
def test_a_half_initialised_project_is_completed_and_nothing_is_overwritten(
    root: Path, chantier: Chantier, held: str, text: str
) -> None:
    project = root / "projects" / "widget"
    (project / held).parent.mkdir(parents=True)
    (project / held).write_text(text, encoding="utf-8")
    init(chantier, root)
    assert (project / held).read_text(encoding="utf-8") == text
    assert (project / "project.md").is_file() and (project / "checkout.yml").is_file()
    assert (project / "chantier.yaml").exists() == (held != "chantier.yml")


@pytest.mark.parametrize(
    ("origin", "differs"),
    [
        ("git@github.com:acme/widget.git", False),
        ("ssh://git@github.com/acme/widget.git", False),
        ("git@github.com:acme/other.git", True),
    ],
    ids=["ssh-form-of-the-remote", "ssh-url-with-its-user", "another-repository"],
)
def test_what_differs_is_said_and_left_as_it_is(
    root: Path, chantier: Chantier, origin: str, differs: bool
) -> None:
    project = root / "projects" / "widget"
    project.mkdir(parents=True)
    (project / "project.md").write_text(
        f"# widget\n\n- Remote: [acme/x]({origin})\n", encoding="utf-8"
    )
    (project / "checkout.yml").write_text("repo: .repo\n", encoding="utf-8")
    sh("git", "init", "--quiet", str(project / ".repo"))
    sh("git", "remote", "add", "origin", origin, cwd=project / ".repo")
    before = tree(project)
    out = starting(
        init(chantier, root, "--remote", "https://github.com/acme/widget.git"), "differs "
    )
    assert [line.split()[1] for line in out] == (
        ["projects/widget/checkout.yml:", "projects/widget/project.md:"] if differs else []
    )
    assert {k: v for k, v in tree(project).items() if k in before} == before


def test_a_later_remote_prints_the_lines_to_put_in_project_md(
    root: Path, chantier: Chantier, bare: str
) -> None:
    first = init(chantier, root)
    path = root / "projects" / "widget" / "project.md"
    said = path.read_text(encoding="utf-8")
    assert "- Remote: to be filled in\n- Default branch: to be filled in.\n" in said
    assert "left: no remote: create one, then run init again with --remote <url>" in first
    assert starting(first, "left: nothing at ")[0].endswith(
        "edit repo: and worktrees: in projects/widget/checkout.yml"
    )
    out = init(chantier, root, "--remote", bare)
    assert path.read_text(encoding="utf-8") == said
    wanted = [f"- Remote: [remotes/widget]({bare})", "- Default branch: `trunk`."]
    assert [line.split("; put: ")[1] for line in starting(out, "differs ")] == wanted
    for old, new in zip(("- Remote: to", "- Default branch: to"), wanted, strict=True):
        said = "\n".join(new if x.startswith(old) else x for x in said.split("\n"))
    path.write_text(said, encoding="utf-8")
    assert not starting(init(chantier, root), "differs ")


@pytest.mark.parametrize(
    ("cloned", "written"),
    [(True, "repo: .repo/\nworktrees: .worktrees/\n"), (False, "repo: ../../../widget/\n")],
    ids=["a-clone-at-repo", "an-empty-folder-at-repo"],
)
def test_a_clone_already_at_repo_stays_the_project_s(
    root: Path, chantier: Chantier, bare: str, cloned: bool, written: str
) -> None:
    at = root / "projects" / "widget" / ".repo"
    at.mkdir(parents=True)
    if cloned:
        sh("git", "clone", "--quiet", bare, str(at))
    out = init(chantier, root, *([] if cloned else ["--remote", bare]))
    project = at.parent
    assert (project / "checkout.yml").read_text(encoding="utf-8").startswith(written)
    said = (project / "project.md").read_text(encoding="utf-8")
    assert bare in said and ORIGIN not in said and not starting(out, "differs ")


def test_the_missing_things_until_none_is_left(root: Path, chantier: Chantier, bare: str) -> None:
    at = (root.parent / "widget").as_posix()
    assert starting(init(chantier, root, "--remote", bare), "left: ") == [
        f'left: clone missing: on the user\'s yes, run git clone {bare} "{at}"'
    ]
    made = clone(root, bare)
    assert starting(init(chantier, root), "left: ") == [
        "left: no long gate command: the clone's root chantier.yaml has no long_gate.commands; "
        "see help init-checks"
    ]
    (made / "chantier.yaml").write_text(GATE, encoding="utf-8")
    assert starting(init(chantier, root), "left: ") == ["left: nothing"]


@pytest.mark.parametrize(
    "case",
    [
        ("https://github.com/acme/widget", "absent", "left: gh not found: install it, then run "),
        (
            "git@gitlab.com:acme/widget.git",
            "logged out",
            "left: glab is not logged in on gitlab.com: run glab auth login --hostname gitlab.com",
        ),
        ("https://git.example.com/acme/widget", "absent", ""),
        ("{missing}", None, "left: remote unreachable: "),  # git's words follow, in its language
    ],
    ids=["gh-absent", "glab-logged-out", "another-forge", "unreachable"],
)
def test_the_remote_s_missing_things(
    root: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str | None, str],
) -> None:
    remote, status, left = case
    monkeypatch.setattr(surface_init, "forge_status", lambda tool, host: status)
    out = init(chantier, root, "--remote", remote.format(missing=root.parent / "none.git"))
    lines = [x for x in starting(out, "left: ") if not x.startswith("left: clone missing")]
    assert [x.startswith(left) for x in lines] == ([True] if left else [])
    said = (root / "projects" / "widget" / "project.md").read_text(encoding="utf-8")
    assert "- Default branch: to be filled in." in said and (status or "none.git" in lines[0])


@pytest.mark.parametrize(
    ("origin", "declared"),
    [
        ("https://user:s3cret@github.com/acme/plan.git", "https://github.com/acme/plan.git"),
        ("git@github.com:acme/plan.git", "git@github.com:acme/plan.git"),
        ("forge:acme/plan.git", "ssh://forge/acme/plan.git"),
        ("", None),
        ("https://u:pa#s3cret@github.com/acme/plan.git", "https://github.com/acme/plan.git"),
    ],
    ids=["token", "scp", "host-alias", "no-origin", "raw-hash-password"],
)
def test_the_two_files_init_never_writes_are_proposed_until_they_hold_the_line(
    root: Path, chantier: Chantier, bare: str, origin: str, declared: str | None
) -> None:
    sh("git", "remote", "remove", "origin", cwd=root)
    if origin:
        sh("git", "remote", "add", "origin", origin, cwd=root)
    made = clone(root, bare)
    readme = root / "README.md"
    readme.write_text("# Plan\n\n| [other](projects/widget-2/project.md) | x |\n", "utf-8")
    before = (made / "AGENTS.md").read_bytes(), readme.read_bytes()
    out = init(chantier, root)
    plan, row = starting(out, "propose ")
    assert ((made / "AGENTS.md").read_bytes(), readme.read_bytes()) == before
    assert plan.startswith(f"propose {(made / 'AGENTS.md').as_posix()}: ")
    assert row == ("propose README.md: | [widget](projects/widget/project.md) | <description> |")
    assert "s3cret" not in "\n".join(out)
    if declared is None:
        assert "the surface has no origin" in plan
        return
    line = plan.split(": ", 1)[1]
    assert line == f"- planning: {declared}, projects/widget"
    (made / "AGENTS.md").write_text(f"# Widget\n\n## chantier\n\n{line}\n", encoding="utf-8")
    assert declaration(made / "AGENTS.md") is not None
    readme.write_text(f"{row.split(': ', 1)[1]}\n", encoding="utf-8")
    assert not starting(init(chantier, root), "propose ")


@pytest.mark.parametrize("how", ["off", "stopped"])
def test_with_no_planning_sync_init_writes_and_says_it_is_not_published(
    root: Path, chantier: Chantier, how: str
) -> None:
    init(chantier, root)
    shutil.rmtree(root / "projects" / "widget")
    code, _, err = chantier("--project", "widget", "file", "An idea", "--unpublished")
    assert code == EXIT_USAGE and "no project folder" in err  # `init` alone accepts it
    no_sync(root / ".git", how)
    out = init(chantier, root)
    assert (root / "projects" / "widget" / "project.md").is_file()
    assert "written on this machine, not published" in out[-1]
    assert starting(out, "left: planning sync not running")
    project = root / "projects" / "widget"
    assert chantier("--project", project, "file", "An idea", "--unpublished")[0] == 0
    item = next((project / "changes" / "1-inbox").iterdir())
    code, _, err = chantier("--project", project, "triage", item, "--ready")
    assert code == EXIT_PRECONDITION and "nothing written" in err
    line = sync_lines.state_line({"state": how})
    assert "and what `init` creates" in line


@pytest.mark.parametrize(
    "case",
    [
        ("{root}", [], EXIT_USAGE, "is not {root}/projects/<name>"),
        ("{root}/projects/a/b", [], EXIT_USAGE, "is not {root}/projects/<name>"),
        ("{root}/other/widget", [], EXIT_USAGE, "is not {root}/projects/<name>"),
        ("{root}/projects/-widget", [], EXIT_USAGE, "is not {root}/projects/<name>"),
        ("{worktree}/projects/widget", [], EXIT_PRECONDITION, "is a linked worktree"),
        ("{planned}/projects/widget", [], EXIT_PRECONDITION, "holds .agents/changes/"),
        (None, ["--remote", "x/y"], EXIT_USAGE, "--remote goes with a planning surface"),
        (
            "{root}/projects/widget",
            ["--remote", "https://user:s3cret@github.com/acme/widget"],
            EXIT_USAGE,
            "holds a user name or a password",
        ),
        ("{root}/projects/widget", ["--remote", ""], EXIT_USAGE, "no repository URL or path"),
        (
            "{root}/projects/widget",
            ["--remote", "ssh://user:s3cret@github.com/acme/widget"],
            EXIT_USAGE,
            "holds a user name or a password",
        ),
        (
            "{root}/projects/widget",
            ["--remote", "user:s3cret@github.com:acme/widget.git"],
            EXIT_USAGE,
            "holds a user name or a password",
        ),
    ],
    ids=[
        "the-root",
        "too-deep",
        "not-in-projects",
        "name",
        "linked-worktree",
        "planned-in-its-own-folder",
        "no-surface",
        "credentials",
        "empty-remote",
        "ssh-password",
        "password-with-no-scheme",
    ],
)
def test_init_refuses_before_any_write(
    repo: Path,
    root: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str | None, list[str], int, str],
) -> None:
    project, args, code, says = case
    tmp_path = root.parents[1]
    assert repo.resolve().is_relative_to(tmp_path)
    sh(*GIT, "commit", "-qm", "init", "--allow-empty", cwd=root)
    at = {"root": root.as_posix(), "worktree": (tmp_path / "wt").resolve().as_posix()}
    at["planned"] = repo.resolve().as_posix()
    sh("git", "worktree", "add", "--quiet", at["worktree"], "-b", "side", cwd=root)
    (repo / ".agents" / "changes").mkdir(parents=True)
    if project is None:
        monkeypatch.chdir(repo)
    before = tree(tmp_path)
    argv = ["--project", project.format(**at)] if project else []
    got, out, err = chantier(*argv, "init", *args)
    assert (got, out) == (code, []), err
    assert says.format(**at) in err and "s3cret" not in err
    assert tree(tmp_path) == before


@pytest.mark.parametrize(
    "line",
    [
        "- Remote: [acme/widget](https://github.com/acme/widget) (GitHub).",
        "- Remote: https://github.com/acme/widget",
    ],
    ids=["link", "bare"],
)
def test_the_missing_clone_line_gives_the_remote_s_url_alone(root: Path, line: str) -> None:
    project = root / "projects" / "widget"
    project.mkdir(parents=True)
    (project / "project.md").write_text(f"# widget\n\n{line}\n", encoding="utf-8")
    missing = Repo.find(project=str(project), readonly=True).missing_clone()
    assert missing is not None and "(remote https://github.com/acme/widget): clone" in missing
