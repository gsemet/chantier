"""The configuration in layers: the surface, its project's folder and the code repository, the
resets, the shipped defaults, and what a running batch keeps."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from batch_helpers import FROM_AGENTS_MD, host, prepared
from conftest import PLUGIN_ROOT, Chantier, Surface
from test_playbook_config import CODER, DRIVER, HEAD, OPUS, A, ci_line
from test_plugin_files import ALL_ROLES, _front, agent_file

from chantier.board.address import settings
from chantier.core.errors import EXIT_PRECONDITION
from chantier.core.repo import Repo
from chantier.playbook import config, layers, limits
from chantier.playbook.context import DRIVER_ROLES, agent_window
from chantier.playbook.long_gate import load_long_gate
from chantier.playbook.yaml_subset import is_reset
from chantier.plugin_files import HOSTS, _by_host, plugin_roles, read_playbook

COPILOT_CODER = "hosts:\n  copilot:\n    roles:\n      coder:\n"
RESET_LINE = (
    "coder: agent=chantier:coder [reset in surface project] "
    "model=(its file's) [reset in repository]"
)
PORT = 8123
SESSION = "foreman"  # a session with a configured model


def plain(result: tuple[int, list[str], str]) -> tuple[int, list[str], str]:
    """A `playbook` run with each role line cut before its escalation, which these tests leave to
    test_playbook_config.py."""
    code, out, err = result
    return code, [re.sub(r" escalation=.*$", "", ln) for ln in out], err


DEFAULTS = PLUGIN_ROOT / "config" / "chantier.defaults.yml"


def put(path: Path, text: str | None) -> None:
    if text is not None:
        path.write_text(HEAD + "".join(f"{A}{ln}\n" for ln in text.splitlines()), encoding="utf-8")


@pytest.mark.parametrize("host_name", ["claude", "copilot"])
def test_the_shipped_defaults_give_each_role_the_model_its_agent_file_declares(
    host_name: str,
) -> None:
    tree, problems = config.read_tree(DEFAULTS, "config/chantier.defaults.yml")
    assert tree is not None and not problems
    found: list[tuple[int, str]] = []
    config.check(tree, _by_host(), lambda n, m: found.append((n, m)))
    assert not found and set(tree.value) == {
        "hosts",
        "specifying",
        "batch",
        "context",
        "events",
    }  # valid, and nothing else
    assert set(tree.value["hosts"][1].value) == set(HOSTS)
    held = tree.value["hosts"][1].value[host_name][1].value
    assert set(held) == {"roles", "timing"}
    roles = held["roles"][1].value
    # one per agent file, plus the session's, which no agent file declares
    assert sorted(ALL_ROLES) == sorted(plugin_roles(host_name))
    assert sorted(roles) == sorted([*ALL_ROLES, SESSION])
    for role, (_, node) in roles.items():
        assert set(node.value) - {"escalation", "effort"} == {"model"}
        assert not any(is_reset(n) for _, n in node.value.values())  # no reset
        if role != SESSION:
            front = _front(agent_file(role, host_name))[0]
            declared = front["model"].strip("[]").split(", ")[-1]
            assert node.value["model"][1].value == declared, role


def test_the_shipped_effort_is_medium_for_the_foreman_and_drivers_in_no_agent_file() -> None:
    tree, problems = config.read_tree(DEFAULTS, "config/chantier.defaults.yml")
    assert tree is not None and not problems
    held = {
        host_name: {
            role: node.value["effort"][1].value
            for role, (_, node) in block.value["roles"][1].value.items()
            if "effort" in node.value
        }
        for host_name, (_, block) in tree.value["hosts"][1].value.items()
    }
    medium = dict.fromkeys([*DRIVER_ROLES, SESSION], "medium")
    assert held == {"claude": medium, "copilot": {}, "t3code": medium}
    for host_name in ("claude", "copilot"):
        assert not [r for r in ALL_ROLES if "effort" in _front(agent_file(r, host_name))[0]]


EFFORT_REFUSED = 'role "coder": effort "huge" is not one of low, medium, high, xhigh, max'
NO_MEANS = (
    'role "coder": Copilot cannot start an agent with an effort (references/hosts/copilot.json, '
    'row "effort-at-start"): remove "effort" for coder under hosts.copilot.roles'
)
EFFORT_CHECKS = [
    ("claude", "medium", "effort=medium [repository]"),
    ("t3code", "medium", "effort=medium [repository]"),
    ("claude", "huge", EFFORT_REFUSED),
    ("copilot", "medium", NO_MEANS),
    ("claude", "default", "effort=(none) [reset in repository]"),
]


@pytest.mark.parametrize("case", EFFORT_CHECKS)
def test_an_effort_is_accepted_refused_in_one_line_or_taken_back(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, str],
) -> None:
    host_name, value, want = case
    host(monkeypatch, host_name)
    role = "cr-driver" if value == "default" else "coder"  # a reset of a shipped value too
    text = f"hosts:\n  {host_name}:\n    roles:\n      {role}:\n{A}effort: {value}\n"
    (surface.clone / "chantier.yaml").write_text(text, encoding="utf-8")
    code, out, err = plain(chantier("playbook"))
    said = "\n".join(out) + err
    refused = want in (EFFORT_REFUSED, NO_MEANS)
    assert (code == EXIT_PRECONDITION) == refused and want in said, said
    if not refused:
        assert next(ln for ln in out if ln.startswith(f"{role}: ")).endswith(want), said


def _efforts(out: list[str]) -> dict[str, str]:
    found = (re.match(r"(?:team: )?([a-z-]+):? .*?effort=(.*)", ln) for ln in out)
    return {m[1]: m[2] for m in found if m}


def test_playbook_prints_each_effort_and_a_batch_keeps_the_one_it_opened_with(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    shipped = dict.fromkeys([*DRIVER_ROLES, SESSION], "medium")
    assert _efforts(plain(chantier("playbook"))[1]) == shipped
    own = surface.project / "chantier.yaml"
    put(own, "effort: low")
    low = shipped | {"coder": "low [surface project]"}
    assert _efforts(plain(chantier("playbook"))[1]) == low
    item = prepared(surface.root, chantier, "Effort kept")
    code, _, err = chantier("open", str(item), *FROM_AGENTS_MD)
    assert code == 0, err
    path = next((surface.project / "changes").rglob("batch.json"))
    opened = json.loads(path.read_text("utf-8"))
    batch, cr = opened["id"], opened["crs"][0]["id"]
    put(own, "effort: high")
    assert _efforts(plain(chantier("playbook", "--batch", batch))[1]) == low
    code, out, err = chantier("handoff", cr)
    assert code == 0, err
    team = [ln for ln in out if ln.startswith("team: ")]
    assert team == ["team: coder effort=low [surface project]"], out
    saved = json.loads(path.read_text("utf-8"))
    del saved["effort"]  # a batch opened before the key
    path.write_text(json.dumps(saved), encoding="utf-8")
    assert _efforts(plain(chantier("playbook", "--batch", batch))[1]) == {}
    out = chantier("handoff", cr)[1]
    assert not [ln for ln in out if "effort=" in ln], out


def test_the_driver_agent_files_carry_the_shipped_autocompact_and_the_others_200000() -> None:
    tree, problems = config.read_tree(DEFAULTS, "config/chantier.defaults.yml")
    assert tree is not None and not problems
    shipped = limits.held(tree, "context.autocompact")
    windows = {r: _front(agent_file(r, "claude"))[0].get("autoCompactWindow") for r in ALL_ROLES}
    assert {r: windows[r] for r in DRIVER_ROLES} == dict.fromkeys(DRIVER_ROLES, str(shipped))
    others = {r: w for r, w in windows.items() if r not in DRIVER_ROLES and w is not None}
    assert set(others.values()) == {"200000"} and len(others) == 10, others  # noqa: PLR2004
    assert windows["board-griller"] is None
    assert all(agent_window(r) == shipped for r in DRIVER_ROLES)


def test_the_layers_merge_in_order_and_each_value_names_its_layer(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    put(surface.root / "chantier.yaml", "model: opus\nskills: [a, b]\nagent: root-coder")
    put(surface.project / "chantier.yaml", "skills: [jira]\nagent: project-coder")
    put(surface.clone / "chantier.yaml", "agent: repo-coder")
    code, out, err = plain(chantier("playbook"))
    files = "chantier.yaml, projects/demo/chantier.yaml, projects/demo/.repo/chantier.yaml"
    assert code == 0, err
    assert out[0] == f"playbook: {files}, valid, host claude"
    want = (
        f"coder: agent=repo-coder [repository] model={OPUS} [surface] skills=jira [surface project]"
    )
    assert want in out  # the list [jira] replaced [a, b] whole


@pytest.mark.parametrize(
    "case",
    [
        ("default", "agent: x", "agent: default\nmodel: opus", "model: default", RESET_LINE),
        ("tilde", "agent: x", "agent: ~\nmodel: opus", "model: ~", RESET_LINE),
        ("null", "agent: x", "agent: null\nmodel: opus", "model: null", RESET_LINE),
        (
            "set again",
            "agent: x",
            "agent: default",
            "agent: repo-coder",
            "coder: agent=repo-coder [repository] model=(its file's)",
        ),
        (
            "a quoted tilde",
            None,
            None,
            'agent: "~"',
            "coder: agent=~ [repository] model=(its file's)",
        ),
        ("nothing weaker", None, None, "skills: default", CODER),
    ],
)
def test_a_plain_default_tilde_or_null_takes_a_value_back_and_the_print_says_where(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str | None, str | None, str, str],
) -> None:
    label, root, project, clone, line = case
    host(monkeypatch)
    put(surface.root / "chantier.yaml", root)
    put(surface.project / "chantier.yaml", project)
    put(surface.clone / "chantier.yaml", clone)
    code, out, err = plain(chantier("playbook"))
    assert code == 0, err
    assert line in out, (label, out)
    assert ("reset in" in " ".join(out)) == (line == RESET_LINE), label


@pytest.mark.parametrize("where", ["clone", "root", "project"])
def test_both_file_names_in_one_place_are_refused_with_both_paths(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    host(monkeypatch)
    folder = getattr(surface, where)
    for name in ("chantier.yaml", "chantier.yml"):
        put(folder / name, "agent: x")
    code, out, err = plain(chantier("playbook"))
    shown = folder.relative_to(surface.root).as_posix()
    paths = [f"{shown}/{n}" if shown != "." else n for n in ("chantier.yaml", "chantier.yml")]
    assert code == EXIT_PRECONDITION
    assert f"{paths[0]} and {paths[1]} are both present: keep one" in "\n".join(out) + err


def test_a_yml_file_alone_is_read_and_a_problem_names_the_file_it_is_in(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    put(surface.project / "chantier.yml", "agent: project-coder")
    code, out, err = plain(chantier("playbook"))
    assert code == 0 and out[0] == "playbook: projects/demo/chantier.yml, valid, host claude", err
    assert "coder: agent=project-coder [surface project] model=(its file's)" in out
    (surface.project / "chantier.yml").unlink()
    put(surface.project / "chantier.yaml", "colour: red")
    code, out, err = plain(chantier("playbook"))
    assert code == EXIT_PRECONDITION
    assert any(ln.startswith("projects/demo/chantier.yaml:5: ") for ln in out + err.splitlines())
    _, pre, _ = chantier("preflight")
    assert any(ln.startswith("P12 FAIL projects/demo/chantier.yaml:5: ") for ln in pre)


def test_a_model_equal_to_its_agents_is_not_passed_unless_the_agent_is_set_too(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    yaml = repo / "chantier.yaml"
    yaml.write_text(COPILOT_CODER + A + "model: gpt-6.1-sol\n", encoding="utf-8")
    code, out, err = plain(
        chantier("playbook", "--host", "copilot")
    )  # the file's own: accepted, silent
    assert code == 0 and "coder: agent=chantier-coder model=(its file's)" in out, err
    yaml.write_text(
        COPILOT_CODER + A + "model: gpt-6.1-sol\n" + A + "agent: mine\n", encoding="utf-8"
    )
    code, out, err = plain(
        chantier("playbook", "--host", "copilot")
    )  # with an agent: passed, refused
    assert code == EXIT_PRECONDITION
    assert "chantier.yaml:5:" in err + "".join(out)
    assert "cannot start a named agent with a model" in err + "".join(out)
    yaml.write_text(HEAD + A + "model: sonnet\n" + A + "agent: mine\n", encoding="utf-8")
    code, out, err = plain(chantier("playbook"))  # on Claude the model is passed beside the agent
    model = "sonnet (claude-sonnet-5-5, Claude Sonnet 5.5) [repository]"
    assert code == 0 and f"coder: agent=mine [repository] model={model}" in out, err
    yaml.write_text(HEAD + A + "model: sonnet\n", encoding="utf-8")
    assert "coder: agent=chantier:coder model=(its file's)" in plain(chantier("playbook"))[1]


def test_a_batch_opened_in_a_surface_keeps_its_configuration_when_a_surface_file_changes(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    root_file = surface.root / "chantier.yaml"
    root_file.write_text(DRIVER + "ci:\n  beside_gate: true\n", encoding="utf-8")
    item = prepared(surface.root, chantier, "Playbook surface")
    code, _, err = chantier("open", str(item), *FROM_AGENTS_MD)
    assert code == 0, err
    saved = json.loads(next((surface.project / "changes").rglob("batch.json")).read_text("utf-8"))
    frozen = saved["playbook"]
    assert frozen["files"] == ["chantier.yaml"] and frozen["layers"]["ci"] == "surface"
    assert frozen["roles"] == {"cr-driver": {"agent": "my-driver", "start": "named"}}
    assert "prices" not in frozen and "price_layers" not in frozen
    root_file.write_text(HEAD + A + "agent: other-coder\n", encoding="utf-8")
    code, out, err = plain(chantier("playbook", "--batch", saved["id"]))
    assert code == 0 and "opened it" in out[0], err
    assert "cr-driver: agent=my-driver [surface] model=(its file's) effort=medium" in out
    assert "other-coder" not in "".join(out) and len(ci_line(out)) == 1


SONNET = "sonnet (claude-sonnet-5-5, Claude Sonnet 5.5)"
HAIKU = "haiku (claude-haiku-5-5, Claude Haiku 5.5)"
FALLBACKS = [
    # (id, surface root's list, surface project's, code repository's) -> the `fallback:` line
    ("one layer", "[sonnet, haiku]", None, None, f"fallback: {SONNET}, {HAIKU} [surface]"),
    ("replaced whole", "[sonnet, haiku]", "[haiku]", None, f"fallback: {HAIKU} [surface project]"),
    ("the repository's wins", "[sonnet]", "[haiku]", "[opus, sonnet]",
     f"fallback: {OPUS}, {SONNET} [repository]"),
    ("default takes it back", "[sonnet]", "[haiku]", "default", "fallback: (none)"),
    ("a reset of the host", "[sonnet]", None, "~", "fallback: (none)"),
    ("set after a reset", "[sonnet]", "default", "[haiku]", f"fallback: {HAIKU} [repository]"),
]  # fmt: skip


@pytest.mark.parametrize("case", FALLBACKS, ids=[c[0] for c in FALLBACKS])
def test_a_stronger_layers_fallback_list_replaces_a_weaker_one_whole_and_default_takes_it_back(
    surface: Surface,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str | None, str | None, str | None, str],
) -> None:
    _, root, project, clone, line = case
    host(monkeypatch)
    for folder, held in ((surface.root, root), (surface.project, project), (surface.clone, clone)):
        if held is not None:
            text = (
                f"hosts:\n  claude: {held}\n"
                if held == "~"
                else (f"hosts:\n  claude:\n    fallback: {held}\n")
            )
            (folder / "chantier.yaml").write_text(text, encoding="utf-8")
    code, out, err = chantier("playbook")
    assert code == 0, err
    assert out[-1] == line and out[-2].startswith("escalate: ")


def test_the_light_readers_see_the_board_and_long_gate_keys_of_any_layer(
    surface: Surface,
) -> None:
    (surface.root / "chantier.yml").write_text(
        f"long_gate:\n  parallel: 2\nboard:\n  port: {PORT}\n", "utf-8"
    )
    (surface.clone / "chantier.yaml").write_text("long_gate:\n  parallel: 3\n", encoding="utf-8")
    repo = Repo.find()
    assert load_long_gate(repo) == (3, {}, [], [])  # the stronger layer wins
    board, problems = layers.load_board(repo)
    assert problems == [] and board.get("port") == PORT
    assert settings(repo, None, None) == ("127.0.0.1", PORT, False)
    (surface.clone / "chantier.yaml").write_text("long_gate: default\n", encoding="utf-8")
    assert load_long_gate(repo) == (1, {}, [], [])  # a reset takes the weaker value back too


def test_a_prices_entry_is_replaced_whole_and_a_reset_model_is_accepted_on_copilot(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    entry = "prices:\n  mystery-model:\n" + "".join(
        f"    {k}: {n}\n" for n, k in enumerate(config.PRICE_NAMES)
    )
    long = "    long_context:\n      above: 200000\n" + entry.split("\n", 2)[2].replace(
        "    ", "      "
    )
    (surface.root / "chantier.yaml").write_text(entry + long, encoding="utf-8")
    (surface.clone / "chantier.yaml").write_text(entry.replace("input: 0", "input: 7"), "utf-8")
    made, problems = read_playbook(Repo.find(), "claude")
    assert made and not problems  # the repository's entry stands alone: no long_context left
    assert made["prices"]["mystery-model"] == {
        **dict.fromkeys(config.PRICE_NAMES, 0),
        "input": 7,
    } | {k: float(n) for n, k in enumerate(config.PRICE_NAMES) if k != "input"}
    assert made["price_layers"] == {"mystery-model": "repository"}
    (surface.clone / "chantier.yaml").unlink()
    (surface.root / "chantier.yaml").write_text(
        COPILOT_CODER + A + "model: gpt-5.6-luna\n", encoding="utf-8"
    )
    (surface.project / "chantier.yaml").write_text(COPILOT_CODER + A + "model: default\n", "utf-8")
    code, out, err = plain(chantier("playbook", "--host", "copilot"))  # reset: no model, accepted
    assert code == 0, err
    assert "coder: agent=chantier-coder model=(its file's) [reset in surface project]" in out
