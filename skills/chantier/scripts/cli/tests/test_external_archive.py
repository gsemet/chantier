"""An external planning surface: the CLI's runs on it, and the archive in the PR, off unless the
project's `project.md` says `yes`."""

import json
import os
from pathlib import Path

import pytest
from conftest import Chantier, live_writer, sh
from test_cli_runs import FROM_AGENTS_MD, _prepared
from test_driver_prompt import brief_facts, brief_of

from chantier import plugin_files
from chantier.commands import delivery
from chantier.core.records import CrEntry
from chantier.core.repo import Repo


def _the_cr_drivers_writes(chantier: Chantier, out: list[str]) -> str:
    """The `writes:` line of the short prompt that `take`'s `brief:` line prints."""
    short, _ = brief_of(chantier, out)
    return next(ln for ln in short if ln.startswith("writes: ")).removeprefix("writes: ")


def _the_cr_drivers_writes_hold_the_folder_then_the_absolute_archive(
    chantier: Chantier, out: list[str]
) -> None:
    archive = next(ln for ln in out if ln.startswith("archive: in the PR at ")).split(" at ")[1]
    folder = next(ln for ln in out if ln.startswith("folder: ")).split(" (")[0][len("folder: ") :]
    writes = _the_cr_drivers_writes(chantier, out)
    assert writes.startswith(f"{folder}; ") and writes.endswith(archive)
    assert Path(writes.split("; ")[1]).is_absolute()


def _the_archive_rule_is_the_drivers_alone(
    chantier: Chantier, out: list[str], archived: bool
) -> None:
    """`take`, `handoff` and the Driver's brief say the archive rule on the line under the
    `archive:` fact, for both states; a worker's brief holds the fact alone (CR-577)."""
    rule = (
        "archive rule: before each `handback CR-101 ready`, commit at that path, with the change, "
        "`intake/`, `evidence/`, `01-intent.md`, `02-answers.md`, `03-change-spec.md`, "
        "`delivery.md` (what the PR delivers, from the body's summary, with the PR link once "
        "known) and `STATUS.md` as it stands; no `work/`, no log; current each round; a "
        "prototype: `help pr-extras`"
        if archived
        else "archive rule: no archive in the worktree, no `.agents/changes/` path in the diff, "
        "no `delivery.md`"
    )
    code, handoff, err = chantier("handoff", "CR-101")
    assert code == 0, err
    _, driver = brief_of(chantier, out)
    for lines in (out, handoff, driver):
        fact = next(i for i, ln in enumerate(lines) if ln.startswith("archive: "))
        assert lines[fact + 1] == rule, lines[fact : fact + 2]
    code, short, err = chantier("brief", "coder", "CR-101")
    assert code == 0, err
    worker = brief_facts(short)
    assert any(ln.startswith("archive: ") for ln in worker)
    assert not [ln for ln in worker if ln.startswith("archive rule:")], worker


def _surface(repo: Path, tmp_path: Path, project_md: str | None) -> tuple[Path, Path]:
    """A one-project surface (`demo`) over `repo`, with the given `project.md` (None: no file)."""
    surface = tmp_path / "surface"
    project = surface / "projects" / "demo"
    project.mkdir(parents=True)
    (project / "checkout.yml").write_text(
        f"# the clone\nrepo: {Path(os.path.relpath(repo, project)).as_posix()}\n"
        "worktrees: ../../../wt\n"
    )
    if project_md is not None:
        (project / "project.md").write_text(project_md, encoding="utf-8")
    sh("git", "init", "--quiet", "-b", "main", str(surface))
    live_writer(surface.resolve() / ".git")
    sh("git", "add", ".", cwd=surface)
    sh(
        "git",
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        "commit",
        "--quiet",
        "-m",
        "init",
        cwd=surface,
    )
    return surface, project


@pytest.mark.parametrize(
    ("project_md", "archived"),
    [
        (None, False),
        ("# demo\n\nNothing about the archive.\n", False),
        ("# demo\n\n- Archive in the PR: no\n", False),
        ("# demo\n\n- Archive in the PR: no (the CRs live on the surface)\n", False),
        ("# demo\n\n- Archive in the PR: yes\n", True),
        ("# demo\n\n- Archive in the PR: Yes\n", True),
    ],
)
def test_an_external_project_keeps_the_archive_out_of_its_pr_unless_it_says_yes(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    project_md: str | None,
    archived: bool,
) -> None:
    surface, _ = _surface(repo, tmp_path, project_md)
    monkeypatch.chdir(surface)
    found = Repo.find(project="demo")
    assert found.external and found.archive_in_pr is archived
    path = plugin_files.archive_path(found, CrEntry(id="CR-101", path="1-inbox/fix-login"))
    assert (path is None) is (not archived)


def _ship_once(
    repo: Path, project: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, archived: bool
) -> None:
    cr = json.loads(next(project.glob("changes/4-batch/batch.json")).read_text(encoding="utf-8"))[
        "crs"
    ][0]
    sh("git", "worktree", "add", "-q", "-b", cr["branch"], cr["worktree"], "HEAD", cwd=repo)
    sh("git", "update-ref", "refs/remotes/origin/main", "HEAD", cwd=repo)  # the base `ship` reads
    (Path(cr["worktree"]) / "f.txt").write_text("f\n")
    sh("git", "add", "f.txt", cwd=Path(cr["worktree"]))
    sh(
        "git",
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        "commit",
        "--quiet",
        "-m",
        "work",
        cwd=Path(cr["worktree"]),
    )
    monkeypatch.setattr(delivery, "read_state", lambda link: ("main", False, ""))
    code, out, err = chantier("ship", "CR-101", "https://github.com/acme/demo/pull/7")
    assert code == 0, err
    missing = [ln for ln in out if "archive missing" in ln]
    if archived:
        assert (
            len(missing) == 1
            and "archive missing from the PR at .agents/changes/5-archives/" in missing[0]
        )
        # what to do, said on the line: commit it there, by the `archive rule:` of `handoff`;
        # an ignored `.agents/changes/` is noted, never forced in (CR-577)
        assert missing[0].endswith(
            ": commit it there (`archive rule:` of `handoff CR-101`); a project that ignores "
            "`.agents/changes/`: `note` it, no `git add -f`"
        ), missing[0]
    else:
        assert not missing, out


@pytest.mark.parametrize("archived", [False, True])
def test_an_external_surface_gets_the_planning_folder_and_the_project_stays_clean(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    archived: bool,
) -> None:
    surface, project = _surface(
        repo, tmp_path, "# demo\n\n- Archive in the PR: yes\n" if archived else None
    )
    monkeypatch.chdir(surface)
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "claude-desktop")
    assert chantier("preflight")[0] == 0
    folder = _prepared(surface, chantier)  # one project: taken without --project
    assert folder.relative_to(surface).as_posix().startswith("projects/demo/changes/1-inbox/")
    code, _, err = chantier("open", str(folder), *FROM_AGENTS_MD)
    assert code == 0, err
    code, out, _ = chantier("take", "CR-101", "--epoch", 0)
    assert code == 0, out
    assert any(
        ln.startswith("cli: ") and f'--project "{project.resolve().as_posix()}"' in ln for ln in out
    )
    assert any(ln.startswith("clone: ") and repo.name in ln for ln in out)
    assert any(
        ln.startswith("worktree: ") and "/wt/batch-01-CR-101" in ln.replace("\\", "/") for ln in out
    )
    if archived:
        assert any(ln.startswith("archive: in the PR at .agents/changes/5-archives/") for ln in out)
        _the_cr_drivers_writes_hold_the_folder_then_the_absolute_archive(chantier, out)
    else:
        assert "archive: not in the PR" in out
        assert "; " not in _the_cr_drivers_writes(chantier, out)
    _the_archive_rule_is_the_drivers_alone(chantier, out, archived)
    shown = sh("git", "status", "--porcelain", "-uall", cwd=surface).splitlines()
    assert shown and all(ln.startswith("?? projects/demo/changes/") for ln in shown)
    local = ("batch.json", "events.jsonl", "STATUS", ".lock", ".batch-number", "seat.json")
    assert not [ln for ln in shown if any(name in ln for name in local)], shown
    assert sh("git", "status", "--porcelain", "-uall", cwd=repo) == ""
    _ship_once(repo, project, chantier, monkeypatch, archived)


def test_a_released_crs_delivery_names_the_release_pr_its_merge_recorded(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    surface, project = _surface(repo, tmp_path, None)
    monkeypatch.chdir(surface)
    monkeypatch.setenv("CHANTIER_HOST", "claude")
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "claude-desktop")
    assert chantier("preflight")[0] == 0
    folder = _prepared(surface, chantier)
    assert chantier("open", str(folder), *FROM_AGENTS_MD)[0] == 0
    assert chantier("take", "CR-101", "--epoch", 0)[0] == 0
    path = project / "changes" / "4-batch" / "batch.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["crs"][0].update(kind="release", status="ready", pr="https://example.com/pr/1")
    path.write_text(json.dumps(data), encoding="utf-8")
    assert chantier("order", "merged", "CR-101", "--epoch", 0)[0] == 0
    data = json.loads(path.read_text(encoding="utf-8"))
    data["crs"][0]["status"] = "working"  # the release procedure goes on after the merge
    path.write_text(json.dumps(data), encoding="utf-8")
    code, _, err = chantier("handback", "CR-101", "ready", "v1.0.0")
    assert code == 0, err
    (delivery_md,) = project.glob("changes/4-batch/3-done/*/delivery.md")
    assert "- PR: https://example.com/pr/1\n" in delivery_md.read_text(encoding="utf-8")
