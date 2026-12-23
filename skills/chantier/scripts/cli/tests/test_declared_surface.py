"""A surface declared in the project's instructions and no `--project`: `open` refuses on an empty
planning folder, `preflight` and `brief` warn, each naming the local clone when there is one."""

from __future__ import annotations

import shlex
import shutil
from pathlib import Path

import pytest
from batch_helpers import FROM_AGENTS_MD, changes, host
from conftest import PLUGIN_ROOT, Chantier, live_writer, sh
from test_driver_prompt import brief_path

from chantier.commands.declared_surface import declared_surface
from chantier.core.errors import EXIT_PRECONDITION
from chantier.core.repo import Repo

URL = "https://github.com/acme/surface"
SSH = "git@github.com:acme/surface.git"
LINE = f"- planning: {URL}, projects/demo"
SAYS = f"this project plans in the surface {URL}, projects/demo (AGENTS.md)"


def declare(repo: Path, line: str = LINE) -> None:
    text = f"# Project instructions\n\n## chantier\n\n{line}\n"
    (repo / "AGENTS.md").write_text(text, encoding="utf-8")


def clone(template: Path, beside: Path, name: str, origin: str = SSH) -> Path:
    """A local clone of the surface, a folder beside the project: its project's folder."""
    root = beside / name
    shutil.copytree(template, root)
    sh("git", "remote", "add", "origin", origin, cwd=root)
    return (root / "projects" / "demo").resolve()


def tree(folder: Path) -> dict[str, bytes | None]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() if p.is_file() else None
        for p in folder.rglob("*")
    }


def put(repo: Path, *paths: str) -> None:
    """In the planning folder: each path a file, or a folder when it ends with `/`."""
    for path in paths:
        target = changes(repo) / path
        (target if path.endswith("/") else target.parent).mkdir(parents=True, exist_ok=True)
        if not path.endswith("/"):
            target.write_text("{}", encoding="utf-8")


LEFT_BY_THE_CLI = (
    *(".gitignore", "STATUS.md", "STATUS.json", "seat.json", ".lifecycle.lock", "journal.jsonl"),
    *("1-inbox/", "2-backlog/P1/", "3-ready/", "4-batch/1-pending/", "5-archives/batches/"),
    "6-trash/101-dropped/",
)


@pytest.mark.parametrize(
    "case",  # (the planning entry, what the planning folder holds, whether `open` refuses)
    [
        (LINE, (), True),
        (LINE, LEFT_BY_THE_CLI, True),
        (LINE, ("1-inbox/101-filed/",), False),
        (LINE, ("5-archives/101-old/",), False),
        (LINE, ("5-archives/batches/batch-01.md",), False),
        (LINE, (".batch-number:1",), False),
        ("- release: CONTRIBUTING.md", (), False),
        ("- planning: https://github.com/<you>/<surface>, projects/<name>", (), False),
    ],
)
def test_open_refuses_a_declared_surface_on_an_empty_planning_folder_only(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, tuple[str, ...], bool],
) -> None:
    line, holds, refused = case
    host(monkeypatch)
    declare(repo, line)
    for path in holds:
        name, _, text = path.partition(":")
        put(repo, name)
        if text:
            (changes(repo) / name).write_text(text, encoding="utf-8")
    before = tree(repo / ".agents")
    code, _, err = chantier("open", *FROM_AGENTS_MD)
    if not refused:
        assert code == 0, err
        assert (changes(repo) / "4-batch" / "batch.json").is_file()
        return
    assert code == EXIT_PRECONDITION
    assert f"open: {SAYS}, and its own .agents/changes/ is empty" in err
    assert tree(repo / ".agents") == before and (repo / ".agents").exists() == bool(holds)


@pytest.mark.parametrize("clones", [0, 1, 2])
def test_the_refusal_names_the_local_clones_of_the_declared_origin_only(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    surface_template: Path,
    clones: int,
) -> None:
    host(monkeypatch)
    declare(repo)
    other = clone(surface_template, repo.parent, "other", "https://github.com/acme/elsewhere")
    found = [clone(surface_template, repo.parent, f"surface-{n}") for n in range(clones)]
    code, _, err = chantier("open", *FROM_AGENTS_MD)
    assert code == EXIT_PRECONDITION and other.as_posix() not in err
    assert not (repo / ".agents").exists()
    if not found:
        assert f"no local clone beside {repo.resolve().as_posix()}" in err
        assert '--project "<its folder>/projects/demo"' in err
    elif len(found) > 1:
        options = ", ".join(f'--project "{f.as_posix()}"' for f in found)
        assert f"several local clones, choose one: {options}" in err
    else:  # the printed command, run as printed, opens the batch in the surface
        project = found[0]
        live_writer(project.parents[1] / ".git")
        head = "refs/remotes/origin/HEAD"
        sh("git", "symbolic-ref", head, "refs/remotes/origin/main", cwd=project / ".repo")
        words = shlex.split(err.split("; use: ", 1)[1])
        assert words[0] == "uvx" and words[-1] == "open"
        code, _, err = chantier(*words[words.index("chantier") + 1 :])
        assert code == 0, err
        assert (project / "changes" / "4-batch" / "batch.json").is_file()
        assert not (repo / ".agents").exists()


def test_preflight_warns_without_project_and_changes_no_result(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    surface_template: Path,
) -> None:
    host(monkeypatch, "copilot")  # no P10: preflight's slowest check, not under test
    plain_code, plain, _ = chantier("preflight")
    assert not [x for x in plain if x.startswith("P6 warn")]
    declare(repo)
    put(repo, "1-inbox/101-filed/")  # a warning, whatever the planning folder holds
    code, out, err = chantier("preflight")
    warned = [x for x in out if x.startswith("P6 warn")]
    assert code == plain_code and out[-1] == plain[-1], err
    assert len(warned) == 1 and warned[0].startswith(f"P6 warn {SAYS}, and no --project was given")
    at = out.index(warned[0])
    assert out[at - 1].startswith("P7 ") and out[at - 2].startswith("P6 ")
    project = clone(surface_template, repo.parent, "surface")
    live_writer(project.parents[1] / ".git")
    ending = f'--project "{project.as_posix()}" preflight'
    assert any(x.endswith(ending) for x in chantier("preflight")[1])
    assert not [x for x in chantier("--project", project, "preflight")[1] if "plans in" in x]


@pytest.mark.parametrize("role", ["chief-of-staff", "coder"])
def test_brief_warns_on_stderr_and_keeps_its_prompt_and_file(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    host(monkeypatch)
    code, out, err = chantier("brief", role)
    assert code == 0 and "warning:" not in err, err
    text = brief_path(out).read_bytes()
    declare(repo)
    code, again, err = chantier("brief", role)
    assert code == 0 and again == out and brief_path(again).read_bytes() == text
    assert err.startswith(f"warning: {SAYS}, and no --project was given; no local clone beside")


def test_the_reader_finds_the_surface_of_this_repositorys_own_instructions() -> None:
    found = declared_surface(Repo(PLUGIN_ROOT, PLUGIN_ROOT / ".git", {}))
    assert found is not None and found.instructions == "AGENTS.md"
    assert (found.url, found.name) == (
        "https://github.com/gsemet/gsemet-foss-planning-surface",
        "chantier",
    )
