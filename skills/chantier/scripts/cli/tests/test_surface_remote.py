"""The remote of `init` in a planning surface (CR-679): where it is read from, what of it is
printed, the branch `project.md` names and the bounded read of the network."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from conftest import Chantier, sh
from test_surface_init import bare, bare_template, init, root, starting, tree  # noqa: F401

from chantier.commands import surface_remote
from chantier.core.errors import EXIT_USAGE
from chantier.core.origin import has_credentials
from chantier.core.repo import Repo

REMOTE_HEAD = surface_remote.remote_head  # the real read: `conftest.py` stubs it for each test
HANG_S, ENDED_S = 2, 20  # the read's bound in the hang's test, and when the test calls it late


@pytest.mark.parametrize(
    "case",
    [
        ("widget", "widget", None),
        ("gadget", "gadget", None),
        ("gadget", "widget", "https://github.com/acme/widget"),
    ],
    ids=["as-the-repository", "as-the-project", "as-project-md-s-repository"],
)
def test_a_clone_beside_the_surface_gives_the_remote_on_the_first_run(
    root: Path,  # noqa: F811
    chantier: Chantier,
    bare: str,  # noqa: F811
    case: tuple[str, str, str | None],
) -> None:
    name, beside, named = case  # the project, the clone's folder, `project.md`'s remote
    sh("git", "clone", "--quiet", bare, str(root.parent / beside))
    project = root / "projects" / name
    if named:  # the clone's `origin` comes before `project.md`'s line
        project.mkdir(parents=True)
        (project / "project.md").write_text(f"# x\n\n- Remote: {named}\n", encoding="utf-8")
    first = init(chantier, root, name=name)
    assert (project / "checkout.yml").read_text(encoding="utf-8") == (
        f"repo: ../../../{beside}/\nworktrees: ../../../{beside}.worktrees/\n"
    )
    assert not [x for x in first if x.startswith(("left: no remote", "left: clone missing"))]
    again = init(chantier, root, name=name)
    wanted = [f"- Remote: [remotes/widget]({bare})"] if named else []
    for out in (first, again):
        assert [x.split("; put: ")[1] for x in starting(out, "differs ")] == wanted
    if not named:
        said = (project / "project.md").read_text(encoding="utf-8")
        assert f"]({bare})\n- Default branch: `trunk`." in said


@pytest.mark.parametrize(
    ("line", "shown"),
    [
        (
            "[acme/other](https://user:s3cret@github.com/acme/other)",
            "[acme/other](https://github.com/acme/other)",
        ),
        (
            "[https://s3cret@github.com/acme/other](https://u:s3(cret)@github.com/acme/other)",
            "[https://github.com/acme/other](https://github.com/acme/other)",
        ),
        ("https://user:s3cret@github.com/acme/other.", "https://github.com/acme/other."),
        (
            "[x](ssh://git:s3cret@github.com/acme/other) (GitHub)",
            "[x](ssh://git@github.com/acme/other) (GitHub)",
        ),
        ("git:s3cret@github.com:acme/other.git", "git@github.com:acme/other.git"),
        ("https://u:pa#s3cret@github.com/acme/other", "https://github.com/acme/other"),
        ("[x](https://u:pa/s3cret@github.com/acme/other)", "[x](https://github.com/acme/other)"),
        ("ssh://git:pa?s3cret@github.com/acme/other", "ssh://git@github.com/acme/other"),
        ("git:pa/s3cret@github.com:acme/other.git", "git@github.com:acme/other.git"),
        ("[x](https://u:pa s3cret@github.com/acme/other)", "[x](https://github.com/acme/other)"),
        ("https://x.org:8 see https://github.com and mail me@x.org",) * 2,
    ],
    ids=[
        "link",
        "link-and-label",
        "bare",
        "ssh-link",
        "no-scheme",
        "raw-hash",
        "raw-slash-link",
        "raw-question-mark-ssh",
        "raw-slash-no-scheme",
        "space",
        "prose-kept",
    ],
)
def test_no_output_carries_a_credential_of_a_remote_line(
    root: Path,  # noqa: F811
    chantier: Chantier,
    bare: str,  # noqa: F811
    line: str,
    shown: str,
) -> None:
    project = root / "projects" / "widget"
    project.mkdir(parents=True)
    (project / "project.md").write_text(
        f"# widget\n\n- Remote: {line}\n- Default branch: `main` of https://u:s3cret@x.org/y\n",
        encoding="utf-8",
    )
    out = init(chantier, root, "--remote", bare)
    remote, branch = starting(out, "differs ")
    assert f" says Remote: {shown}; put: " in remote and "of https://x.org/y; put: " in branch
    (project / "checkout.yml").write_text("repo: .repo\n", encoding="utf-8")
    missing = Repo.find(project=str(project), readonly=True).missing_clone()
    assert missing is not None and "s3" not in "\n".join([*out, missing])


@pytest.mark.parametrize("password", ["pa#s3cret", "pa?s3cret", "pa/s3cret", "pa s3cret"])
def test_a_password_with_a_raw_url_mark_is_refused_and_never_repeated(
    root: Path,  # noqa: F811
    chantier: Chantier,
    bare: str,  # noqa: F811
    password: str,
) -> None:
    url = f"https://u:{password}@github.com/acme/widget"
    project = root / "projects" / "widget"
    project.mkdir(parents=True)
    (project / "project.md").write_text(f"# widget\n\n- Remote: [a/w]({url})\n", encoding="utf-8")

    def refused(*args: str) -> None:
        before = tree(root)
        code, out, err = chantier("--project", project, "init", *args)
        assert (code, out) == (EXIT_USAGE, []) and "holds a user name or a password" in err
        assert "s3cret" not in err and tree(root) == before

    refused()  # `project.md`'s line
    refused("--remote", url)
    (project / "checkout.yml").write_text("repo: .repo\n", encoding="utf-8")
    sh("git", "init", "--quiet", str(project / ".repo"))
    sh("git", "remote", "add", "origin", url, cwd=project / ".repo")
    refused()  # the clone's `origin`
    out = init(chantier, root, "--remote", bare)
    assert starting(out, "differs ") and "s3cret" not in "\n".join(out)
    for accepted in ("git@github.com:a/w.git", "ssh://git@github.com/a/w", "C:/x/a@b"):
        assert not has_credentials(accepted)


@pytest.mark.parametrize(
    ("line", "said"),
    [
        ("is `trunk`.", None),
        ("is `main`.", "is `main`."),
        ("is main", None),
        ("is\n  `main`", None),
        (": main (see the forge)", None),
        (": main.", "main."),
    ],
    ids=["is-the-head", "is-another", "is-a-bare-word", "wrapped", "words", "one-word"],
)
def test_a_hand_written_branch_line_is_read_only_when_sure(
    root: Path,  # noqa: F811
    chantier: Chantier,
    bare: str,  # noqa: F811
    line: str,
    said: str | None,
) -> None:
    project = root / "projects" / "widget"
    project.mkdir(parents=True)
    gap = "" if line.startswith(":") else " "
    (project / "project.md").write_text(
        f"# widget\n\n- Remote: {bare}\n- Default branch{gap}{line}\n", encoding="utf-8"
    )
    out = starting(init(chantier, root), "differs ")
    assert [x.split(" says Default branch: ")[1].split("; put: ")[0] for x in out] == (
        [said] if said else []
    )


def test_a_remote_that_does_not_answer_ends_in_time_and_nothing_prompts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = tmp_path / "ssh-env"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("GIT_SSH", "GIT_SSH_COMMAND"):
        monkeypatch.delenv(name, raising=False)
    assert surface_remote._git_env()["GIT_SSH_COMMAND"] == "ssh -oBatchMode=yes"
    # an ssh that notes what git gave it, then hangs: nothing leaves this machine
    monkeypatch.setenv("GIT_SSH_COMMAND", f'env > "{seen.as_posix()}"; sleep 40 #')
    monkeypatch.setenv("GIT_SSH_VARIANT", "simple")
    monkeypatch.setattr(surface_remote, "TIMEOUT_S", HANG_S)
    started = time.monotonic()
    assert REMOTE_HEAD("ssh://git@host.invalid/acme/widget.git") == (
        None,
        f"no answer in {HANG_S} s",
    )
    assert time.monotonic() - started < ENDED_S
    lines = seen.read_text("utf-8", "replace").splitlines()
    given = dict(x.split("=", 1) for x in lines if "=" in x)
    assert (given["GIT_TERMINAL_PROMPT"], given["GCM_INTERACTIVE"]) == ("0", "never")
    assert (given.get("GIT_ASKPASS", ""), given["SSH_ASKPASS_REQUIRE"]) == ("", "never")
