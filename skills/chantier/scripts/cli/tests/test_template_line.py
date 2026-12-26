"""Two lines of a CR's Driver that name a page where its case arises (CR-692): `template:`, the
project's own PR template among the files a forge reads, else the shipped one; and `elsewhere:`,
for a Driver on another machine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import host, record, write_record
from conftest import Chantier, Surface
from stack_world import Batch, stack_of
from test_cli_runs import FROM_AGENTS_MD, _prepared
from test_driver_prompt import brief_facts, brief_of

from chantier.core import environments, observation
from chantier.core.repo import Repo

SHIPPED = "template: shipped (help pr-template pr-template-body)"
GITHUB = ".github/PULL_REQUEST_TEMPLATE"
GITLAB = ".gitlab/merge_request_templates"
ONE = Batch("template-line", ("Template",), ("--mode", "parallel"), took=0, worktrees=False)


def template_lines(out: list[str]) -> list[str]:
    return [ln for ln in out if ln.startswith("template:")]


def write(root: Path, *files: str) -> None:
    for name in files:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("## Summary\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("files", "named"),
    [
        pytest.param((), None, id="no template"),
        pytest.param((f"{GITHUB}.md",), f"{GITHUB}.md", id="upper case"),
        pytest.param(
            (".github/pull_request_template.md",),
            ".github/pull_request_template.md",
            id="lower case",
        ),
        pytest.param(("pull_request_template.md",), "pull_request_template.md", id="root"),
        pytest.param(
            ("docs/pull_request_template.md",), "docs/pull_request_template.md", id="docs"
        ),
        pytest.param(
            ("docs/pull_request_template.md", "pull_request_template.md", f"{GITHUB}.md"),
            f"{GITHUB}.md",
            id=".github first",
        ),
        pytest.param((f"{GITHUB}/change.md",), f"{GITHUB}/change.md", id="folder of one"),
        pytest.param((f"{GITHUB}/change.md", f"{GITHUB}/fix.md"), GITHUB, id="folder of two"),
        pytest.param(
            (f"{GITLAB}/Bug.md", f"{GITLAB}/Default.md"), f"{GITLAB}/Default.md", id="Default.md"
        ),
        pytest.param((f"{GITLAB}/Bug.md", f"{GITLAB}/Feature.md"), GITLAB, id="no Default.md"),
    ],
)
def test_take_names_the_template_to_use(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    files: tuple[str, ...],
    named: str | None,
) -> None:
    cr = stack_of(ONE, repo, chantier, monkeypatch)[0]["id"]
    write(repo, *files)
    code, out, err = chantier("take", cr, "--epoch", 1)
    assert code == 0, err
    line = SHIPPED if named is None else f"template: {(repo.resolve() / named).as_posix()}"
    assert template_lines(out) == [line]
    assert out[out.index(line) + 1].startswith("workers: ")


def test_an_external_surface_names_the_template_of_the_projects_clone(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    write(surface.clone, f"{GITHUB}.md")
    write(surface.root, "pull_request_template.md")  # the surface's own: not the project's
    folder = _prepared(surface.root, chantier)
    code, _, err = chantier("open", str(folder), *FROM_AGENTS_MD)
    assert code == 0, err
    code, out, err = chantier("take", "CR-101", "--epoch", 0)
    assert code == 0, err
    assert template_lines(out) == [f"template: {(surface.clone / f'{GITHUB}.md').as_posix()}"]


def test_the_drivers_facts_say_the_same_line_and_a_workers_brief_none(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    cr = stack_of(ONE, repo, chantier, monkeypatch)[0]["id"]
    write(repo, f"{GITHUB}.md")
    _, took, _ = chantier("take", cr, "--epoch", 1)
    line = template_lines(took)
    _, driver = brief_of(chantier, took)
    code, rounded, err = chantier("round", cr, "--note", "one")
    assert code == 0, err
    _, shown, _ = chantier("handoff", cr)
    assert len(line) == 1
    assert [template_lines(x) for x in (driver, rounded, shown)] == [line] * 3
    code, short, err = chantier("brief", "coder", cr)
    assert code == 0, err
    assert not template_lines(brief_facts(short))


@pytest.mark.parametrize(
    ("fields", "printed"),
    [
        pytest.param({"kind": "fix", "fix_for": "CR-100"}, True, id="fix"),
        pytest.param({"kind": "pruning"}, True, id="pruning"),
        pytest.param({"kind": "release"}, False, id="release"),
        pytest.param({"kind": "study"}, False, id="study with no PR"),
        pytest.param({"status": "ready", "no_pr": {}}, False, id="handed back with no PR"),
    ],
)
def test_only_a_cr_that_opens_a_pr_has_the_line(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    fields: dict[str, Any],
    printed: bool,
) -> None:
    cr = stack_of(ONE, repo, chantier, monkeypatch)[0]["id"]
    assert chantier("take", cr, "--epoch", 1)[0] == 0
    data = record(repo)
    data["crs"][0].update(fields)
    write_record(repo, data)
    code, out, err = chantier("handoff", cr)
    assert code == 0, err
    assert template_lines(out) == ([SHIPPED] if printed else [])


def briefed(
    chantier: Chantier, monkeypatch: pytest.MonkeyPatch, environment: str | None, *args: object
) -> list[str]:
    """The lines of the brief that `brief *args` gives the machine that holds the CR: the main one
    reads the file it names, another one is sent the text."""
    sent: dict[str, Any] = {}
    with monkeypatch.context() as there:
        there.setattr(observation, "environment", lambda: environment)
        there.setattr(observation, "give", sent.__setitem__)
        code, short, err = chantier("brief", *args)
    assert code == 0, err
    return sent["brief"]["text"].split("\n") if environment else brief_facts(short)


@pytest.mark.parametrize("environment", [None, "Mac"], ids=["main machine", "elsewhere"])
def test_only_a_driver_on_another_machine_is_named_its_page(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, environment: str | None
) -> None:
    cr = stack_of(ONE, repo, chantier, monkeypatch)[0]["id"]
    paths = ("/m/demo", "/m/demo.worktrees", "uvx", "darwin", "0")
    environments.register(Repo.find(), environments.Environment("Mac", *paths))
    moved = ("--environment", environment) if environment else ()
    code, took, err = chantier("take", cr, "--epoch", 1, *moved)
    assert code == 0, err
    code, shown, err = chantier("handoff", cr)
    assert code == 0, err
    driver = briefed(chantier, monkeypatch, environment, "cr-driver", cr, "--lease", 1)
    named = [f"elsewhere: its Driver runs on {environment} (help remote-driver)"]
    for out in (took, shown, driver):
        assert [x for x in out if "help remote-driver" in x] == (named if environment else [])
    worker = briefed(chantier, monkeypatch, environment, "coder", cr)
    assert not any("help remote-driver" in x for x in worker)
