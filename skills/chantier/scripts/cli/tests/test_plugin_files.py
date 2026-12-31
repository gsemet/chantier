"""The plugin's files: versions, manifests, agents, the model table, references and hosts."""

import json
import re
import subprocess
import tomllib
from pathlib import Path
from types import ModuleType

import pytest
from conftest import PLUGIN_ROOT, SKILL, load_script

from chantier import __version__
from chantier.commands.allow_samples import filled_allow
from chantier.commands.help import section
from chantier.connectors import CONNECTORS
from chantier.core.repo import Repo
from chantier.launch import launcher_line
from chantier.playbook.copilot_catalog import normalise
from chantier.playbook.models import MODELS, resolve
from chantier.plugin_files import sync_check_command

CLAUDE_MODELS = {"claude-sonnet-5-6", "claude-opus-5-6", "claude-fable-5-2"}


DRIVERS = (
    "cr-driver",
    "stack-driver",
    "qa-driver",
    "release-driver",
    "pruning-driver",
)


WORKERS = (
    "investigator",
    "coder",
    "inspector",
    "debugger",
    "verifier",
    "conflict-resolver",
    "demo-driver",
)


CHIEF_ROLES = (
    "spec-writer",
    "spec-critic",
    "retro-critic",
    "study-reviewer",
)  # started by a steering session or a Researcher; its card is its own file

ROLES = DRIVERS + WORKERS + CHIEF_ROLES
BOARD_ROLES = ("board-griller",)  # started by the Chantier Board, headless; its own contract
ALL_ROLES = ROLES + BOARD_ROLES

CRITICS = ("spec-critic", "retro-critic", "study-reviewer")  # Fable first, on both hosts
CLAUDE_OPUS_ROLES = {"spec-writer"}  # Sonnet by default; escalation starts Opus at need


COPILOT_OPUS_ROLES = {
    "stack-driver",
    "release-driver",
    "spec-writer",
}


def agent_file(role: str, host: str) -> Path:
    """The plugin installs one agent per role and host: `chantier:<role>` on Claude from
    `agents/`, `chantier-<role>` on Copilot from `com.github.copilot/agents/`."""
    if host == "claude":
        return PLUGIN_ROOT / "agents" / f"{role}.md"
    return PLUGIN_ROOT / "com.github.copilot" / "agents" / f"chantier-{role}.agent.md"


def _version_script() -> ModuleType:
    return load_script("version", PLUGIN_ROOT / "scripts" / "version.py")


def _front(path: Path) -> tuple[dict[str, str], str]:
    _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    return dict(line.split(": ", 1) for line in front.splitlines() if ": " in line), body


HOST_TOOLS = (
    "SendMessage",
    "send_message",
    "write_agent",
    "TaskStop",
    "ScheduleWakeup",
    "start_session",
    "create_session",
    "get_session",
    "/every",
    "/loop",
    "/compact",
    "/autocompact",
    "CLAUDE_CODE_SESSION_ID",
    "COPILOT_AGENT_SESSION_ID",
)


def test_release_scan_catches_a_uuid_after_an_underscore() -> None:
    module = load_script("release_notes", PLUGIN_ROOT / "scripts" / "release_notes.py")
    hits = module.scan_text("see local_00000000-1111-2222-3333-444444444444", "f", module.FIXED)
    assert any(h.endswith("uuid") for h in hits)


def test_every_file_carries_the_same_version() -> None:
    version = _version_script()
    for path, pattern, count in version.TARGETS:
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        found = [m.group(1) for m in re.finditer(pattern, text, re.M)]
        assert found == [__version__] * count, path


def test_manifests_agree() -> None:
    agent_plugin = json.loads(
        (PLUGIN_ROOT / ".github" / "plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    claude = json.loads(
        (PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    markets = [
        json.loads((PLUGIN_ROOT / p / "marketplace.json").read_text(encoding="utf-8"))
        for p in (".claude-plugin", ".github/plugin")
    ]
    assert {agent_plugin["name"], claude["name"]} | {m["plugins"][0]["name"] for m in markets} == {
        "chantier"
    }
    for skill in agent_plugin["skills"]:
        assert (PLUGIN_ROOT / skill / "SKILL.md").exists()
    for folder in agent_plugin["agents"]:
        assert agent_file("coder", "copilot").parent == (PLUGIN_ROOT / folder).resolve()


def test_the_board_mod_is_wired_on_claude_only() -> None:
    claude = json.loads(
        (PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    hooks = json.loads((PLUGIN_ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    assert hooks["modules"]
    for module in hooks["modules"]:
        assert (PLUGIN_ROOT / "hooks" / module).is_file(), module
    if "types" in claude:
        assert (PLUGIN_ROOT / claude["types"]).is_file()
    copilot = json.loads(
        (PLUGIN_ROOT / ".github" / "plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert "/schemas/1.0.0/" in copilot["$schema"]
    assert "hooks" not in copilot and "types" not in copilot


def test_copilot_cost_helper_declares_pypi() -> None:
    text = (SKILL / "scripts" / "cli" / "session_usage.py").read_text(encoding="utf-8")
    block = re.search(r"(?m)^# /// script\n((?:#.*\n)*?)# ///$", text.replace("\r\n", "\n"))
    assert block is not None
    metadata = tomllib.loads(
        "\n".join(line[2:] if line.startswith("# ") else line[1:] for line in block[1].splitlines())
    )
    assert "copilot-session-usage>=1" in metadata["dependencies"]
    indexes = metadata["tool"]["uv"]["index"]
    assert len(indexes) == 1
    assert indexes[0]["url"] == "https://pypi.org/simple" and indexes[0]["default"]


def _has_bom(path: Path) -> bool:
    if not path.is_file():  # a tracked path deleted from the working tree has no bytes
        return False
    with path.open("rb") as handle:
        return handle.read(3) == b"\xef\xbb\xbf"


def test_no_tracked_file_starts_with_a_utf8_byte_order_mark() -> None:
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=PLUGIN_ROOT, capture_output=True, check=True
    )
    names = listed.stdout.decode("utf-8").split("\0")
    marked = [name for name in names if name and _has_bom(PLUGIN_ROOT / name)]
    assert not marked, (
        "files with a UTF-8 byte-order mark (write them as UTF-8 without one): " + ", ".join(marked)
    )


@pytest.mark.parametrize("host", ["claude", "copilot"])
def test_each_host_ships_one_agent_per_role_and_nothing_else(host: str) -> None:
    folder = agent_file("coder", host).parent
    assert sorted(p.name for p in folder.iterdir()) == sorted(
        agent_file(r, host).name for r in ALL_ROLES
    )


@pytest.mark.parametrize("role", ROLES)
def test_each_host_gives_a_role_its_own_frontmatter(role: str) -> None:
    """The name, the description, the tools, the first line and the bodies' identity are
    `just roles`'s checks (`scripts/roles_check.py`, against `roles.yaml`); this keeps the rest."""
    for host in ("claude", "copilot"):  # a BOM hides the frontmatter from a host
        assert not agent_file(role, host).read_bytes().startswith(b"\xef\xbb\xbf")
    claude, claude_body = _front(agent_file(role, "claude"))
    copilot, copilot_body = _front(agent_file(role, "copilot"))
    # the refusal says a new start is needed; a later message gets the same answer
    for body in (claude_body, copilot_body):
        assert "a message to me gets this same answer: start a new agent with that line" in body
        assert "Any later message gets the same answer." in body
    assert claude["model"] in CLAUDE_MODELS
    assert (claude["model"] == "claude-opus-5-6") == (role in CLAUDE_OPUS_ROLES)
    assert (claude["model"] == "claude-fable-5-2") == (role in CRITICS)
    assert ("Opus" in copilot["model"]) == (role in COPILOT_OPUS_ROLES)
    assert ("Fable" in copilot["model"]) == (role in CRITICS)
    # the Coder's file alone drops `model-policy: required`, for the eval's probe
    assert copilot.get("model-policy") == (None if role == "coder" else "required")
    assert copilot["user-invocable"] == "false"
    assert copilot["strict-tools-list"] == "true"
    assert (
        ("Agent" in claude["tools"])
        == ('"agent"' in copilot["tools"])
        == (role in ("cr-driver", "stack-driver", "pruning-driver"))
    )
    assert (claude.get("background") == "true") == (role in DRIVERS)


def test_the_board_griller_has_its_own_frontmatter_and_its_board_section() -> None:
    """Its name, description, first line and the bodies' identity are `just roles`'s checks."""
    claude, claude_body = _front(agent_file("board-griller", "claude"))
    copilot, copilot_body = _front(agent_file("board-griller", "copilot"))
    assert claude["model"] == "claude-opus-5-6" and "Opus 5.6" in copilot["model"]
    assert copilot["model-policy"] == "required" and copilot["user-invocable"] == "false"
    assert "Agent" not in claude["tools"] and '"agent"' not in copilot["tools"]
    for body in (claude_body, copilot_body):
        assert "## Started from the board" in body


@pytest.mark.parametrize("host", ["claude", "copilot"])
@pytest.mark.parametrize("role", [r for r in WORKERS if r != "demo-driver"])
def test_a_worker_agent_file_points_to_its_card(role: str, host: str) -> None:
    """What its refusal paragraph asks of a prompt is `test_brief.py`'s check."""
    body = _front(agent_file(role, host))[1]
    assert (SKILL / "references" / f"{role}.md").is_file()
    assert f"Your card is `{role}.md`: it opens that brief" in body


@pytest.mark.parametrize("host", ["claude", "copilot"])
def test_the_model_table_names_every_model_the_agent_files_name(host: str) -> None:
    for role in ALL_ROLES:
        front, _ = _front(agent_file(role, host))
        # Copilot writes `[Display name, id]`; Claude the id alone
        named = front["model"].strip("[]").split(", ")[-1]
        found, why = resolve(host, named)
        assert why is None and found is not None and found.id == named, (role, named, why)
        if host == "copilot":
            assert front["model"].strip("[]").split(", ")[0] == found.name, (role, found.name)


@pytest.mark.parametrize(
    ("change", "expect"),
    [
        ({}, "ok"),
        ({6: "gpt-5.6-luna"}, "MISMATCH"),
        ({6: None}, "not recorded"),
        ("short", "unmatched (event count)"),
    ],
)
def test_copilot_models_script_checks_each_role_on_a_fake_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    change: object,
    expect: str,
) -> None:
    script = load_script("copilot_models", PLUGIN_ROOT / "evals" / "kit" / "copilot_models.py")
    models: list[str | None] = [script.expected(r) for r in script.ROLES]
    if isinstance(change, dict):
        for i, m in change.items():
            models[i] = m
    else:
        models = models[:-1]
    folder = tmp_path / "session-state" / "s1"
    folder.mkdir(parents=True)
    lines = []
    for m in models:
        data = {"firstDispatchedModel": m, "modelSelectionSource": "x"}
        if m:
            data["model"] = m
        lines += [
            {"type": "subagent.started", "data": data},
            {"type": "subagent.completed", "data": data},
        ]
    (folder / "events.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    monkeypatch.setenv("COPILOT_HOME", str(tmp_path))
    assert script.main(["--session", "s1"]) == (0 if expect == "ok" else 1)
    out = capsys.readouterr().out
    assert expect in out
    event_lines = [ln for ln in out.splitlines() if ln.startswith("subagent.")]
    assert event_lines and all("no agent field in the event" in ln for ln in event_lines)


def test_the_model_table_names_no_model_twice_per_host() -> None:
    for host, models in MODELS.items():
        ids = [normalise(m.id) for m in models]
        assert len(set(ids)) == len(ids), host
        names = [normalise(m.name) for m in models]
        assert len(set(names)) == len(names), host


def test_skill_and_references_links_resolve() -> None:
    for page in [
        *(PLUGIN_ROOT / "skills").glob("*/SKILL.md"),
        *(SKILL / "references").glob("*.md"),
        PLUGIN_ROOT / "README.md",
        *(PLUGIN_ROOT / "docs").glob("*.md"),
    ]:
        for link in re.findall(r"\]\(([^)#\s]+)", page.read_text(encoding="utf-8")):
            if not link.startswith("http"):
                assert (page.parent / link).exists(), f"{page.name}: {link}"


def test_seven_skills_the_router_and_six_thin_ones_listed_by_copilot() -> None:
    names = "chantier chief-of-staff configure griller researcher site-manager status".split()  # noqa: SIM905
    for name in names:
        front, _ = _front(PLUGIN_ROOT / "skills" / name / "SKILL.md")
        assert front["name"] == name
    for name in names[1:]:
        text = (PLUGIN_ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert "../chantier/references/" in text and "../chantier/scripts/cli/" in text
    copilot = json.loads(
        (PLUGIN_ROOT / ".github" / "plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert copilot["skills"] == [f"./skills/{n}" for n in names]
    front, _ = _front(PLUGIN_ROOT / "skills" / "site-manager" / "SKILL.md")
    assert front["argument-hint"] == (
        '"[foreman|direct|factory] [parallel|series|stack|continuous-stack|final-stack]"'
    )


def test_every_role_has_its_own_card() -> None:
    """Every parent names a real role card; a Driver's and a worker's card opens with its role."""
    for role in CHIEF_ROLES:
        assert (SKILL / "references" / f"{role}.md").is_file(), role
    for role in DRIVERS + WORKERS:
        text = (SKILL / "references" / f"{role}.md").read_text(encoding="utf-8")
        title = role.replace("-", " ").capitalize()
        title = title.replace("Cr ", "CR ").replace("Qa ", "QA ").replace("driver", "Driver")
        assert text.startswith(f"# {title}\n"), (role, title)
    assert (SKILL / "references" / "review-step.md").is_file()


def test_each_host_has_its_reference_and_the_cards_hold_no_host_tool() -> None:
    """The host's tools are named in its rows (`hosts/`) and the host topics alone."""
    references = SKILL / "references"
    for name in ("claude-code.md", "claude-code.json", "copilot.json", "t3code.json"):
        assert (references / "hosts" / name).is_file(), name
    pages = [*references.glob("*.md"), *(references / "topics").glob("*.md")]
    for page in (p for p in pages if not p.name.startswith("host-")):
        text = page.read_text(encoding="utf-8")
        body = "\n".join(ln for ln in text.splitlines() if "hosts/" not in ln)
        assert [t for t in HOST_TOOLS if t in body] == [], page.name


@pytest.mark.parametrize("name", ["griller-skill.md", "griller.md", "sync-checkout.md"])
def test_the_startup_cards_name_no_forge_tool(name: str) -> None:
    text = (SKILL / "references" / name).read_text(encoding="utf-8")
    assert not re.search(r"\b(gh|glab)\b", text), name


def test_each_connector_has_its_forge_card_and_the_doc_names_the_step() -> None:
    for connector in CONNECTORS:
        card = SKILL / "references" / "forges" / f"{connector.name}.md"
        assert card.is_file(), card
        text = card.read_text(encoding="utf-8")
        assert f"`{connector.program}`" in text, card
        assert "forge-connectors.md" in text, card
        assert (card.parent / "../../../../docs/forge-connectors.md").resolve().is_file()
    doc = section(PLUGIN_ROOT / "docs" / "forge-connectors.md", "Adding a connector")
    assert "forges/<name>.md" in doc


def test_the_launcher_and_check_lines_are_one_text_with_their_p10_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Byte identity, `<plugin root>` filled in: the launcher line of the six SKILL.md and the check
    line are what stands inside the rules P10 prints, in the Bash and PowerShell forms."""
    root = tmp_path / "dev"
    (root / "skills" / "chantier").mkdir(parents=True)
    (root / ".git").mkdir()
    (root / "skills" / "chantier" / "SKILL.md").write_text("x\n", encoding="utf-8")
    monkeypatch.setenv("CHANTIER_SKILL_DIR", str(root / "skills" / "chantier"))
    project = tmp_path / "project"
    (project / ".claude-plugin").mkdir(parents=True)
    (project / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": "chantier"}), encoding="utf-8"
    )
    command = sync_check_command(Repo(project, project / ".git", {}))
    line = 'uv sync --locked --check --project "<plugin root>"'
    for name in ("chantier", "site-manager", "configure", "griller", "researcher", "status"):
        text = (PLUGIN_ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert f"`{launcher_line(Path('<plugin root>'))} --print`" in text, name
    assert command == line.replace("<plugin root>", root.resolve().as_posix())
    rules = filled_allow()
    for inside in (command, f"{launcher_line(root.resolve())} *"):
        assert f"Bash({inside})" in rules and f"PowerShell({inside})" in rules
