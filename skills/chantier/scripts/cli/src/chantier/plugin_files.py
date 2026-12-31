"""The plugin's own files: the skill, the host, the agents, the project's instructions."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chantier import __version__
from chantier.core.clock import stamp
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.repo import Repo
from chantier.launch import (
    dev_launch,
    is_chantier_project,
    plugin_launch,
    sync_check_line,
    sync_line,
)
from chantier.playbook import events, gone_warn, issues, layers, limits, newest_warn, timing
from chantier.playbook.lists import Starts
from chantier.skill_roles import chief_lines, role_descriptions, role_names, with_sessions

if TYPE_CHECKING:
    from chantier.core.records import CrEntry

HOSTS = ("claude", "copilot", "t3code")
TRANSCRIPT_VARS = {
    "claude": "CLAUDE_CODE_SESSION_ID",
    "copilot": "COPILOT_AGENT_SESSION_ID",
    "t3code": "T3CODE_THREAD_ID",
}
AGENT_VERSION = re.compile(r"^# chantier-agent: (\S+)$", re.M)
INSTRUCTIONS = ("AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md")
CHANTIER_SECTION = re.compile(r"^## chantier[ \t]*$(.*?)(?=^##? |\Z)", re.M | re.S)
SECTION_ENTRY = re.compile(r"^[-*] +`?([\w.-]+)`?[ \t]*:(.*)$")
SECTION_POINTERS = ("planning", "release", "demo")
SKILL: str | None = None  # `--skill`, set by the CLI before the command runs


def skill_dir() -> Path:
    """The skill folder, in order: `--skill`, `CHANTIER_SKILL_DIR`, else the nearest parent of
    this file with SKILL.md (chantier's own checkout, where the package is installed in place)."""
    given = SKILL or os.environ.get("CHANTIER_SKILL_DIR")
    if given:
        return Path(given).resolve()
    for p in Path(__file__).resolve().parents:
        if (p / "SKILL.md").exists():
            return p
    raise ChantierError(
        "cannot find the chantier skill folder: pass --skill <the skill's folder>",
        EXIT_PRECONDITION,
    )


def plugin_root() -> Path | None:
    """The plugin this skill ships in, or None for a skill installed on its own.

    `CHANTIER_PLUGIN_ROOT` wins (empty: no plugin); else the folder two levels above the skill,
    when it holds a plugin manifest.
    """
    env = os.environ.get("CHANTIER_PLUGIN_ROOT")
    if env is not None:
        return Path(env).resolve() if env else None
    root = skill_dir().parents[1]
    return (
        root
        if (root / ".claude-plugin" / "plugin.json").exists()
        or (root / ".github" / "plugin" / "plugin.json").exists()
        else None
    )


def is_dev_checkout() -> bool:
    """Whether the plugin root holds `.git` (a folder or a worktree's file): chantier's own
    checkout, as opposed to a host's plugin copy."""
    return (skill_dir().parents[1] / ".git").exists()


def is_dev_mode(repo: Repo | None) -> bool:
    """The dev mode: chantier's own checkout (`is_dev_checkout()`) and the session's project is
    chantier (`is_chantier_project(repo)`); the plugin mode in every other case."""
    return is_dev_checkout() and is_chantier_project(repo)


def cli_command(repo: Repo | None = None, surface: bool = False) -> str:
    """How every agent runs this CLI, by the mode. The dev mode, when the plugin root holds `.git`
    (a folder or a file: chantier's own checkout) and the session's project `repo` is chantier,
    runs the local code, `uv run --no-sync --project "<plugin root>" chantier` (the environment is
    synced at named moments by the steering session, with `sync_command(repo)`, never by a
    command). The plugin mode, in every other case (a host's plugin copy, or another project even
    when the plugin is loaded from chantier's checkout), runs the plugin's own folder,
    `uvx --from "<plugin root>" chantier --skill "<skill folder>"`.
    A planning surface adds `--project "<folder>"` after `chantier`, except with `surface`, a
    command of the whole surface."""
    skill = skill_dir()
    root = skill.parents[1]
    option = ""
    if repo and repo.external and not surface:
        option = f' --project "{repo.project_folder.as_posix()}"'
    if is_dev_mode(repo):
        return f"{dev_launch(root)}{option}"
    return f"{plugin_launch(root, skill)}{option}"


def sync_command(repo: Repo | None = None) -> str | None:
    """The dev mode's sync line, `uv sync --locked --project "<plugin root>"`, run by the steering
    session at named moments; None in the plugin mode (see `cli_command`)."""
    return sync_line(skill_dir().parents[1]) if is_dev_mode(repo) else None


def sync_check_command(repo: Repo | None = None) -> str | None:
    """The dev mode's check line, `uv sync --locked --check --project "<plugin root>"`, run by the
    steering session before a sync; None in the plugin mode (see `cli_command`)."""
    return sync_check_line(skill_dir().parents[1]) if is_dev_mode(repo) else None


def own_transcript(host: str) -> str | None:
    """This session's transcript id, from the host's environment; None when unknown."""
    var = TRANSCRIPT_VARS.get(host, "CLAUDE_CODE_SESSION_ID")
    return os.environ.get(var) or None


def detect_host(explicit: str | None = None) -> str:
    """The host: `CHANTIER_HOST`, then the host's own environment."""
    host = explicit or os.environ.get("CHANTIER_HOST")
    if host:
        if host not in HOSTS:
            raise ChantierError(f"unknown host `{host}`: one of {', '.join(HOSTS)}", EXIT_USAGE)
        return host
    if os.environ.get("T3CODE_THREAD_ID"):
        return "t3code"
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT"):
        return "claude"
    if (
        os.environ.get("COPILOT_CLI")
        or os.environ.get("COPILOT_AGENT_SESSION_ID")
        or os.environ.get("AI_AGENT", "").startswith("github_copilot")
    ):
        return "copilot"
    raise ChantierError(
        "cannot tell the host (Claude, Copilot or T3 Code): set CHANTIER_HOST", EXIT_USAGE
    )


def project_instructions(repo: Repo) -> Path | None:
    return next((repo.root / name for name in INSTRUCTIONS if (repo.root / name).is_file()), None)


def section_entries(instructions: Path) -> list[tuple[str, str]]:
    """The `- name: …` entries of the `## chantier` section of an instructions file, in their
    order, each as `(name, text)`, wrapped lines joined."""
    text = instructions.read_text(encoding="utf-8-sig", errors="replace")
    section = CHANTIER_SECTION.search(text)
    if section is None:
        return []
    entries: list[tuple[str, str]] = []
    open_entry = False
    for line in section[1].splitlines():
        if m := SECTION_ENTRY.match(line):
            entries.append((m[1], m[2].strip()))
            open_entry = True
        elif open_entry and line[:1].isspace() and line.strip():
            name, said = entries[-1]
            entries[-1] = (name, f"{said} {line.strip()}".strip())
        elif line.strip():
            open_entry = False
    return entries


def review_steps(repo: Repo, host: str) -> list[str]:
    """The extra review steps of the `chantier` section of the project's instructions, in their
    order, each as `<name>: <what the section says>`, wrapped lines joined: every `- name: …`
    entry there but `planning:`, `release:`, `demo:` and one named like a role of the plugin."""
    found = project_instructions(repo)
    if found is None:
        return []
    others = {*SECTION_POINTERS, *plugin_roles(host)}
    return [f"{name}: {text}" for name, text in section_entries(found) if name not in others]


def surface_instructions(repo: Repo) -> Path | None:
    """The surface's own rules (its sync, among others); none in-project."""
    if not repo.external:
        return None
    return next(
        (repo.surface_root / n for n in INSTRUCTIONS if (repo.surface_root / n).is_file()), None
    )


def archive_path(repo: Repo, c: CrEntry) -> str | None:
    """Where the CR's cleaned archive goes in its PR, in the project's repository; None when the
    mode is in-project or the project does not set `- Archive in the PR: yes`."""
    from chantier.core.no_pr import opens_pr  # noqa: PLC0415 - at start-up it loads the records

    if not (repo.external and repo.archive_in_pr) or c.no_pr is not None or not opens_pr(c):
        return None  # a CR with no PR gets no archive copy in the code repository
    name = Path(c.path).name if c.path else c.id
    return f".agents/changes/5-archives/{c.archive_stamp or stamp()}-{name}/"


def skill_version() -> str | None:
    m = re.search(
        r"^chantier-version: (\S+)$", (skill_dir() / "SKILL.md").read_text(encoding="utf-8"), re.M
    )
    return m.group(1) if m else None


def _agent_files(host: str) -> tuple[Path | None, list[Path]]:
    """The plugin's folder for this host and the agent files it installs."""
    root = plugin_root()
    if not root or host == "t3code":
        return (root if host == "t3code" else None), []
    folder = root / "agents" if host == "claude" else root / "com.github.copilot" / "agents"
    return folder, sorted(folder.glob("*.md")) if folder.is_dir() else []


def plugin_roles(host: str) -> list[str]:
    """The roles of the plugin's agents for this host, in their order."""
    if host == "t3code":
        return role_names(skill_dir(), plugin_root())
    return [
        p.name.removesuffix(".md").removesuffix(".agent").removeprefix("chantier-")
        if host == "copilot"
        else p.name.removesuffix(".md")
        for p in _agent_files(host)[1]
    ]


def plugin_role_descriptions(host: str) -> dict[str, str]:
    """Each role of the plugin's agents for this host mapped to its description."""
    if host == "t3code":
        return role_descriptions(skill_dir(), plugin_root())
    from ruamel.yaml import YAML
    from ruamel.yaml.error import YAMLError

    found: dict[str, str] = {}
    for role, path in zip(plugin_roles(host), _agent_files(host)[1], strict=True):
        m = FRONTMATTER.match(path.read_text(encoding="utf-8"))
        if not m:
            continue
        try:
            data = YAML(typ="safe", pure=True).load(m[0][4:-4])
        except YAMLError:
            continue
        value = data.get("description") if isinstance(data, dict) else None
        text = value.split("Prompt starts with:")[0].strip() if isinstance(value, str) else ""
        if text:
            found[role] = text
    return found


CHIEF_SUBAGENT_LINE = re.compile(
    r"Prompt starts with: `(chantier ([a-z-]+) for the Site Manager, in the project <root>\.)`"
)
FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.S)


def _generic(starts: Starts | None, role: str) -> bool:
    """Whether a start of `role` on one of the entries of its lists is a generic agent."""
    if starts is None:
        return False
    return any(
        entry.get("mode") == "generic"
        for held in (starts.models, starts.escalation)
        for entry in held.get(role, {}).get("list", [])
    )


def contract_lines(role: str, text: str, starts: Starts | None) -> list[str]:
    """For a role that any model of its lists (`starts`: its models or its escalation) starts as a
    generic agent, on a host that cannot start a named agent with a model: the plugin agent's file
    body, so the generic agent gets the whole contract in its prompt, rebuilt here and written
    nowhere: a heading, then the body after the frontmatter, each line indented by two spaces;
    printed once per role."""
    if not _generic(starts, role):
        return []
    body = FRONTMATTER.sub("", text, count=1).strip("\n")
    return [
        f"{role} contract (a generic agent: copy it unchanged, without the two leading spaces, "
        "after the opening lines):",
        *(f"  {line}" for line in body.splitlines()),
    ]


def chief_prompt_lines(
    host: str, root: str, started_by: str | None = None, starts: Starts | None = None
) -> list[str]:
    """The first line of each agent the Site Manager starts with a `<root>` and no batch, read
    from the agent files' descriptions (`<role> prompt, first line: …`), `<root>` filled in;
    with `started_by`, only the agents whose description says that parent starts them. A role
    that `starts` can start generic gets its contract lines after its first line."""
    if host == "t3code":
        return chief_lines(skill_dir(), root, started_by)
    lines = []
    for p in _agent_files(host)[1]:
        text = p.read_text(encoding="utf-8")
        m = CHIEF_SUBAGENT_LINE.search(text)
        if m and (started_by is None or f"Started by the {started_by}" in text):
            lines.append(f"{m[2]} prompt, first line: {m[1].replace('<root>', root)}")
            lines += contract_lines(m[2], text, starts)
    return lines


def defaults_file() -> Path | None:
    """The plugin's shipped `config/chantier.defaults.yml`, None with no plugin."""
    root = plugin_root()
    return root / "config" / "chantier.defaults.yml" if root else None


def _by_host() -> dict[str, list[str]]:
    return {h: with_sessions(plugin_roles(h), skill_dir(), plugin_root()) for h in HOSTS}


def read_playbook(repo: Repo, host: str) -> tuple[dict[str, Any] | None, list[str]]:
    """The configuration in layers (the plugin's shipped defaults, then the user's `chantier.yaml`
    files), resolved for this host: `(None, [])` when no user file is present, else the playbook,
    or the problems found."""
    return layers.load(repo, host, _by_host(), defaults_file())


def config_warnings(repo: Repo) -> list[str]:
    """The warnings of the user's files that are no problem: an entry of a role the plugin no
    longer has (`gone` in roles.yaml) is ignored, with a line naming the file, the line and the
    role that replaces it; so is, of a `newest-<family>` model and a pinned one that a release
    made one, the later entry."""
    return [*gone_warn.gone_warnings(repo, _by_host()), *newest_warn.newest_warnings(repo)]


def read_timing(repo: Repo, host: str) -> tuple[dict[str, Any] | None, list[str]]:
    """The timing of this host, resolved from the shipped defaults and the user's files (the
    defaults alone with no user file), or the problems found. None with no plugin."""
    found, problems = timing.load_timing(repo, _by_host(), defaults_file())
    return (found or {}).get(host), problems


def read_limits(repo: Repo) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """The limits (`specifying.parallel`, `batch.slots`, `context.autocompact`,
    `context.maximum`), each `{value, layer, src, layers}`, from the user's files and the shipped
    defaults; with no plugin, from the user's files alone (a limit none sets has a None value).
    The problems found come back instead."""
    found, problems = limits.load_limits(repo, _by_host(), defaults_file())
    return found or {}, problems


def read_surface_limits(repo: Repo) -> limits.SurfaceLimits:
    """`surface.slots` and `surface.reservation` (see `limits.load_surface`): the surface root's
    file and the shipped defaults; a project that plans in its own repository has none."""
    return limits.load_surface(repo, {}, defaults_file())


def read_wake_rules(repo: Repo) -> dict[str, Any]:
    """The watcher's wake rules (`events.wake_every`), from the user's files and the shipped
    defaults: `{text, seconds, layer, src, events_problems, other}` (see
    `events.load_wake_rules`); with no plugin, from the user's files alone."""
    return events.load_wake_rules(repo, _by_host(), defaults_file())


def read_issues(repo: Repo) -> issues.Issues:
    """The `issues` settings (whose comments trigger, how often they are read), from the user's
    files and the shipped defaults."""
    return issues.load_issues(repo, defaults_file())


def recorded_timing(record: Any) -> dict[str, Any] | None:
    """The timing a batch opened with; a record with none runs the plugin's shipped defaults."""
    if record.timing:
        held: dict[str, Any] = record.timing
        return held
    tree, _ = layers.read_defaults(defaults_file(), _by_host())
    return timing.timing_from([], tree).get(record.host) if tree else None


user_files = layers.user_files


def agent_problems(host: str) -> list[str]:
    """The plugin's agents for this host, all at this version."""
    if host == "t3code":
        skill = skill_dir()
        if not (skill / "references" / "hosts" / "t3code.json").is_file():
            return ["t3code host reference is missing from the skill folder"]
        return [] if role_names(skill) else ["no roles found in roles.yaml"]
    folder, files = _agent_files(host)
    if folder is None:
        return [
            "the chantier plugin is not installed (a skill alone has no agents): install the "
            "plugin and restart the session"
        ]
    if not files:
        return [f"no plugin agent in {folder}"]
    return [
        f"plugin agent {p.name} is not version {__version__}"
        for p in files
        if (m := AGENT_VERSION.search(p.read_text(encoding="utf-8"))) is None or m[1] != __version__
    ]
