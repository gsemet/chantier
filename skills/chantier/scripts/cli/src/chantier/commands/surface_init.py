"""`init` in a planning surface: the project's files, what differs from them, what to write by
hand and what is still missing. It writes only inside `projects/<name>/`; no git write, no clone,
no forge write. The remote and the two reads of the network are `surface_remote`'s."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from chantier.commands.declared_surface import PROJECT_NAME, declaration
from chantier.commands.surface_remote import (
    clone_origin,
    find_remote,
    forge_status,
    project_text,
    remote_head,
    repository,
)
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.git import git
from chantier.core.origin import host_of, normalize_origin, public_url, remote_url, remote_value
from chantier.core.repo import CHANGES, Repo
from chantier.lifecycle.filing import make_stages, shown, stage_folders
from chantier.lifecycle.plan_survey import in_project, linked_structure, survey, traces
from chantier.plansync import lines as sync_lines
from chantier.playbook.long_gate import load_long_gate
from chantier.plugin_files import cli_command, project_instructions
from chantier.store.base import CONFIG_FILES

UNKNOWN = "to be filled in"  # a remote or a default branch `project.md` cannot name yet
CONFIG = """\
# The chantier configuration of this project: what a key set here changes for its batches.
# No key is set, so the shipped defaults apply. `/chantier:configure` fills this file.
"""


def init_project(repo: Repo, asked: str | None) -> list[str]:
    """Complete `projects/<name>/`, overwriting nothing; every refusal comes before any write."""
    _check_target(repo)
    url, read = find_remote(repo, asked)
    head, failure = remote_head(url) if url else (None, None)
    folder, root = repo.project_folder, repo.surface_root
    stages = stage_folders(repo)
    repo.store.take_init([repo.rel(f) for f in stages])
    repo.check_publish(stages)
    lines = []
    if not (root / "projects").is_dir():
        lines.append(f"created projects/ in {root.as_posix()}, taken as the planning surface")
    folder.mkdir(parents=True, exist_ok=True)
    lines += _files(repo, url, head, read)
    repo.changes.mkdir(exist_ok=True)
    repo.ensure_gitignore()
    lines += make_stages(repo, stages)
    found = Repo.find(project=str(folder), readonly=True)  # with `checkout.yml` as it now stands
    lines += _differs(found, url, head) + _proposals(found)
    left = _left(found, url, failure)
    return lines + ([f"left: {x}" for x in left] or ["left: nothing"])


# --- before any write ----------------------------------------------------------------------------


def _check_target(repo: Repo) -> None:
    folder, root = repo.project_folder, repo.surface_root

    def refuse(why: str, code: int = EXIT_PRECONDITION) -> None:
        raise ChantierError(f"init: {why}: nothing written", code)

    if folder.parent != root / "projects" or not re.fullmatch(PROJECT_NAME, folder.name):
        refuse(
            f"{folder.as_posix()} is not {root.as_posix()}/projects/<name> (a name of letters, "
            "digits, `_`, `.` and `-`, not starting with `.` or `-`)",
            EXIT_USAGE,
        )
    if repo.session_checkout(root).linked:
        refuse(f"{root.as_posix()} is a linked worktree: run init in the surface's main checkout")
    if (root / CHANGES).is_dir():
        refuse(
            f"{root.as_posix()} holds .agents/changes/: a repository that plans in its own folder "
            "is not made a planning surface"
        )
    for path in (root / "projects", folder, repo.changes):
        if path.exists() and not path.is_dir():
            refuse(f"{path.as_posix()} is not a folder")
    if linked := linked_structure(repo):
        refuse(
            f"{linked[0].as_posix()} is a link, which init does not write through (put what it "
            "points to in its place)"
        )


# --- the files -----------------------------------------------------------------------------------


def _label(url: str) -> str:
    """`<owner>/<repo>`: a hosted URL's path, a local path's last two names."""
    parts = (normalize_origin(url) or url).split("/")
    return "/".join(parts[1:] if host_of(url) else parts[-2:])


def _remote_line(url: str | None) -> str:
    return f"- Remote: [{_label(url)}]({url})" if url else f"- Remote: {UNKNOWN}"


def _branch_line(head: str | None) -> str:
    return f"- Default branch: `{head}`." if head else f"- Default branch: {UNKNOWN}."


def _project_md(name: str, url: str | None, head: str | None) -> str:
    return f"""\
# {name}

Replace this line with the project's description.

## Repository

{_remote_line(url)}
{_branch_line(head)}
- Checkout: [checkout.yml](checkout.yml)
- Archive in the PR: no

## Rules for changes

The project's own `AGENTS.md` rules every change.
"""


def _checkout_yml(folder: Path, url: str | None, read: Path | None) -> str:
    if (folder / ".repo" / ".git").exists():  # the clone in use does not change
        return "repo: .repo/\nworktrees: .worktrees/\n"
    name = read.name if read else repository(url, folder.name)  # the clone read stays
    return f"repo: ../../../{name}/\nworktrees: ../../../{name}.worktrees/\n"


def _create(path: Path, text: str) -> bool:
    """Write a file that does not exist, by an exclusive create."""
    if path.exists():
        return False
    try:
        with path.open("x", encoding="utf-8", newline="\n") as f:
            f.write(text)
    except FileExistsError:
        return False
    return True


def _files(repo: Repo, url: str | None, head: str | None, read: Path | None) -> list[str]:
    folder = repo.project_folder
    yaml, yml = (folder / n for n in CONFIG_FILES)
    files = (
        (folder / "project.md", _project_md(folder.name, url, head)),
        (folder / "checkout.yml", _checkout_yml(folder, url, read)),
        (yml if yml.is_file() and not yaml.exists() else yaml, CONFIG),
    )
    return [f"{'created' if _create(p, t) else 'exists '} {shown(repo, p)}" for p, t in files]


# --- what differs, what to write by hand, what is left -------------------------------------------


def _branch_named(said: str, colon: bool) -> str | None:
    """The branch a "Default branch" line names, None when unsure: a backticked name (after "is"
    or not), or a single word after a colon."""
    if quoted := re.match(r"(?:is[ \t]+)?`([^`]+)`", said):
        return quoted[1]
    words = said.split()
    return words[0].rstrip(".,;") if colon and len(words) == 1 else None


def _differs(repo: Repo, url: str | None, head: str | None) -> list[str]:
    """What `checkout.yml`'s clone and `project.md` say against what was found: the files are
    left as they are."""
    if url is None:
        return []
    out = []
    wanted = normalize_origin(url)
    origin = clone_origin(repo.clone)
    if origin and normalize_origin(origin) != wanted:
        out.append(
            f"differs {shown(repo, repo.project_folder / 'checkout.yml')}: the clone at "
            f"{repo.clone.as_posix()} has origin {public_url(origin)}, the remote is {url}"
        )
    path = repo.project_folder / "project.md"
    text = project_text(path)
    here = f"differs {shown(repo, path)}:"
    value = remote_value(text)
    named = remote_url(value)
    if value and (value.startswith(UNKNOWN) or (named and normalize_origin(named) != wanted)):
        out.append(f"{here} says Remote: {public_url(value)}; put: {_remote_line(url)}")
    found = re.search(r"^\W*default branch\b([ \t*_]*:)?[ \t*_]*(\S.*?)[ \t]*$", text, re.I | re.M)
    if head and found:
        colon, said = found[1], found[2]
        branch = _branch_named(said, bool(colon))
        if said.startswith(UNKNOWN) or (branch and branch != head):
            out.append(f"{here} says Default branch: {public_url(said)}; put: {_branch_line(head)}")
    return out


def _declarable(origin: str, root: Path) -> str:
    """The surface's `origin` as a `- planning:` line can name it, with no credentials: a URL or
    `user@host:path`, else its URL form."""
    url = public_url(origin)
    if re.match(r"[a-z][a-z0-9+.-]*://|[\w.-]+@[\w.-]+:", url, re.I):
        return url
    if host_of(url):
        host, path = url.split(":", 1)
        return f"ssh://{host}/{path.lstrip('/')}"
    return (root / url).resolve().as_uri()


def planning_proposal(repo: Repo) -> str | None:
    """The `- planning:` line to propose, until the project's instructions declare the surface."""
    root, name = repo.surface_root, repo.project_folder.name
    instructions = project_instructions(repo)
    origin = git("remote", "get-url", "origin", cwd=root, check=False)
    url = _declarable(origin, root) if origin else None
    said = declaration(instructions) if instructions else None
    declared = (
        said is not None
        and url is not None
        and said["name"] == name
        and normalize_origin(said["url"]) in (normalize_origin(url), normalize_origin(origin))
    )
    if declared:
        return None
    target = shown(repo, instructions or repo.clone / "AGENTS.md")
    line = (
        f"- planning: {url}, projects/{name}"
        if url
        else "the surface has no origin, which the `- planning:` line needs: add one, then "
        "run init again"
    )
    return f"propose {target}: {line}"


def _proposals(repo: Repo) -> list[str]:
    """The lines of the two files `init` never writes, until they are there."""
    out = [said] if (said := planning_proposal(repo)) else []
    root, name = repo.surface_root, repo.project_folder.name
    readme = root / "README.md"
    link = rf"\](?:\(|:)\s*<?(?:\./)?projects/{re.escape(name)}(?![\w.-])"
    if not re.search(link, project_text(readme)):
        out.append(
            f"propose {shown(repo, readme)}: | [{name}](projects/{name}/project.md) | "
            "<description> |"
        )
    return out


def _forge_left(url: str) -> list[str]:
    host = host_of(url) or ""
    tool = "gh" if "github" in host else "glab" if "gitlab" in host else None
    if tool is None or (state := forge_status(tool, host)) is None:
        return []
    login = f"{tool} auth login --hostname {host}"
    if state == "absent":
        return [f"{tool} not found: install it, then run {login}"]
    return [f"{tool} is not logged in on {host}: run {login}"]


def _creation(repo: Repo) -> list[str]:
    """What creates the project's repository, clones it and tells `init` of it. Printed only: the
    CLI runs none of them."""
    name, at = repo.project_folder.name, repo.clone.as_posix()
    return [
        f"to create it, on the user's yes: gh repo create {name} --private --add-readme",
        f"(on GitLab instead: glab repo create {name} --private --readme --skipGitInit)",
        f'then clone it: git clone <the URL it printed> "{at}"',
        f"then run: {cli_command(repo)} init --remote <the URL it printed>",
    ]


def _unmigrated(repo: Repo) -> list[str]:
    """The `left:` line of a clone that still plans in its own folder while the surface's project
    holds no plan, which `migrate` would move."""
    try:
        source = in_project(repo.clone)
        linked, found = linked_structure(source), survey(source)
        if not (linked or found.crs or found.records) or traces(repo, survey(repo)):
            return []
    except (OSError, ChantierError):
        return []  # a clone or a folder that cannot be read: migrate says why
    if linked:
        return [
            f"{linked[0].as_posix()} is a link, which migrate does not follow: put what it points "
            f"to in its place, then run migrate: {cli_command(repo)} migrate"
        ]
    n = len(found.crs)
    what = f"{n} CR{'s' if n > 1 else ''}" if n else "batch records"
    where = source.changes.as_posix()
    return [f"{what} still in {where}/: run migrate: {cli_command(repo)} migrate"]


def _left(repo: Repo, url: str | None, failure: str | None) -> list[str]:
    """One line per missing thing, each with what to do."""
    left = []
    clone = repo.clone
    cloned = (clone / ".git").exists()
    if url is None:
        left.append("no remote: create one, then run init again with --remote <url>")
        if not clone.exists():
            yml = shown(repo, repo.project_folder / "checkout.yml")
            left.append(f"nothing at {clone.as_posix()}: edit repo: and worktrees: in {yml}")
            left += _creation(repo)
    else:
        if failure:
            left.append(f"remote unreachable: {failure}")
        if not cloned:
            arg = url if re.fullmatch(r"[\w@:/.~+=%-]+", url) else shlex.quote(url)
            left.append(
                f'clone missing: on the user\'s yes, run git clone {arg} "{clone.as_posix()}"'
            )
    if cloned:
        left += _unmigrated(repo)
    if cloned and not load_long_gate(repo).commands:
        left.append(
            "no long gate command: the clone's root chantier.yaml has no long_gate.commands; "
            "see help init-checks"
        )
    if sync_lines.refused(repo.git_dir):
        left.append(
            "planning sync not running: what was written is not published until a Chantier "
            "Board starts"
        )
    return left + (_forge_left(url) if url else [])
