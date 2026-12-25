"""A role's ordered list of models: the shipped lists, the refusals, the one choice from a list
(`--offered`, `--provider`) and the `=== start` block `brief` prints, read now."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batch_helpers import host, open_batch, points_for
from conftest import PLUGIN_ROOT, Chantier
from test_driver_prompt import brief_path, prompt_of

from chantier.board.api import protocol, topics
from chantier.commands.brief_start import MARK
from chantier.core.errors import EXIT_PRECONDITION
from chantier.core.repo import Repo
from chantier.forge import journal
from chantier.playbook import choice, config, models
from chantier.playbook.lists import items
from chantier.plugin_lists import read_starts
from chantier.role_wrappers import role_contract_lines

# the shipped lists on T3 Code: the Claude, the Gemini, then the OpenAI identifier
BIG = ["claude-opus-5-6", "gemini-4-neon", "gpt-6.2-astra"]
STEER = ["claude-sonnet-5-6", "gemini-4-carbon", "gpt-6.1-terra"]
CODE = ["claude-sonnet-5-6", "gemini-4-carbon", "gpt-6.1-sol"]
LOOK = ["claude-sonnet-5-6", "gemini-4-hydrogen", "gpt-5.6-luna"]
CRITIC = ["claude-fable-5-2", "gemini-4-neon", "gpt-6.2-astra", "claude-opus-5-6", "gpt-6.1-sol"]
COPILOT_CRITIC = [m.replace("5-6", "5.6").replace("5-2", "5.2") for m in CRITIC]
ESCALATED = ("coder", "debugger", "conflict-resolver")
CRITICS = ("retro-critic", "spec-critic", "study-reviewer")
T3 = {
    **dict.fromkeys(["spec-writer", "board-griller"], BIG),
    **dict.fromkeys(["foreman", "cr-driver", "stack-driver", "release-driver"], STEER),
    **dict.fromkeys(["pruning-driver"], STEER),
    "researcher": BIG,
    **dict.fromkeys(["qa-driver", "conflict-resolver", "debugger", "verifier"], STEER),
    **dict.fromkeys(["demo-driver"], STEER),
    **dict.fromkeys(["coder", "inspector"], CODE),
    **dict.fromkeys(["investigator"], LOOK),
    **{r: CRITIC for r in CRITICS},
}
COPILOT = {
    "claude-opus-5.6": "board-griller spec-writer release-driver researcher stack-driver",
    "claude-sonnet-5.6": "cr-driver foreman pruning-driver qa-driver demo-driver",
    "gpt-6.1-sol": "coder inspector",
    "gpt-6.1-terra": "conflict-resolver debugger verifier",
    "gpt-5.6-luna": "investigator",
}
SHIPPED = {
    "t3code": (T3, BIG),
    "claude": (
        {r: [m[0]] for r, m in T3.items()} | {r: [CRITIC[0], CRITIC[3]] for r in CRITICS},
        [BIG[0]],
    ),
    "copilot": (
        {r: [model] for model, roles in COPILOT.items() for r in roles.split()}
        | {r: COPILOT_CRITIC for r in CRITICS},
        ["claude-opus-5.6"],
    ),
}


@pytest.mark.parametrize("host_name", sorted(SHIPPED))
def test_every_role_of_every_host_ships_its_lists(host_name: str) -> None:
    tree, problems = config.read_tree(PLUGIN_ROOT / "config" / "chantier.defaults.yml", "d")
    assert tree is not None and not problems
    roles = tree.value["hosts"][1].value[host_name][1].value["roles"][1].value
    held = {
        key: {
            role: [e.value for e in items(node.value[key][1])]
            for role, (_, node) in roles.items()
            if key in node.value
        }
        for key in ("model", "escalation")
    }
    models, escalation = SHIPPED[host_name]
    assert held == {"model": models, "escalation": dict.fromkeys(ESCALATED, escalation)}


def mine(repo: Path, host_name: str, text: str) -> None:
    """The user's `chantier.yaml`: `text` under the coder of `host_name`."""
    head = f"hosts:\n  {host_name}:\n    roles:\n      coder:\n        "
    (repo / "chantier.yaml").write_text(head + text + "\n", encoding="utf-8")


def block(chantier: Chantier, *words: str) -> list[str]:
    """The `=== start` block of one `brief`, its prompt checked above it."""
    code, out, err = chantier("brief", *words)
    assert code == 0, err
    assert prompt_of(out)[0].startswith(f"chantier {words[0]} ")
    return out[out.index(MARK) + 1 :]


def offered(*pairs: str) -> list[str]:
    return [word for pair in pairs for word in ("--offered", pair)]


SKIP = " (not offered)"
ALL = offered(*(f"p/{m}" for m in [*CODE, *BIG]))
CHOICES = [
    # (id, the user's coder line, the words after `brief coder`, lines of the block)
    ("all offered", None, ALL,
     [f"model: p/{CODE[0]} next=p/{CODE[1]}, p/{CODE[2]}",
      f"escalation: p/{BIG[0]} next=p/{BIG[1]}, p/{BIG[2]}"]),
    ("Gemini only", None, offered("g/gemini-4-carbon", "g/gemini-4-neon"),
     [f"model: g/gemini-4-carbon skipped={CODE[0]}{SKIP}, {CODE[2]}{SKIP}"]),
    ("OpenAI only", None, offered("o/gpt-6.1-sol", "o/gpt-6.2-astra"),
     [f"model: o/gpt-6.1-sol skipped={CODE[0]}{SKIP}, {CODE[1]}{SKIP}"]),
    ("the offered spelling", None, offered("o/gpt-6-1-sol"),
     [f"model: o/gpt-6-1-sol skipped={CODE[0]}{SKIP}, {CODE[1]}{SKIP}",
      f"escalation: none of its models is available: {', '.join(BIG)}"]),
    ("the session's provider", None,
     [*offered(f"a/{CODE[0]}", f"b/{CODE[0]}"), "--provider", "b"],
     [f"model: b/{CODE[0]} skipped={CODE[1]}{SKIP}, {CODE[2]}{SKIP}"]),
    ("a provider's entry", "model: [mine/gpt-9, other-9]", offered("x/gpt-9", "x/other-9"),
     [f"model: x/other-9 skipped=mine/gpt-9{SKIP}"]),
    ("inherit", "model: inherit", offered("x/anything"),
     ["model: inherit (inherit, Inherit parent thread)"]),
    ("a family", "model: [newest-sonnet]", offered(f"x/{CODE[0]}"),
     [f"model: x/{CODE[0]} (newest-sonnet)"]),
    ("not told", None, [],
     [f"model: {CODE[0]} next={CODE[1]}, {CODE[2]}", choice.NOT_TOLD]),
]  # fmt: skip


@pytest.mark.parametrize("case", CHOICES, ids=[c[0] for c in CHOICES])
def test_the_start_block_takes_the_first_offered_model_of_a_list(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str | None, list[str], list[str]],
) -> None:
    _, line, words, want = case
    host(monkeypatch, "t3code")
    if line:
        mine(repo, "t3code", line)
    held = block(chantier, "coder", *words)
    assert all(w in held for w in want), held
    assert (choice.NOT_TOLD in held) == (not words)


# versions compare as numbers, and a model not generally available is no family's newest
CATALOG = [
    {"id": ident, "name": ident, "release_status": status}
    for ident, status in [
        ("gpt-10-sol", "GA"),
        ("gpt-9.5-sol", "GA"),
        ("gpt-11-sol", "Public preview"),
        ("claude-opus-5.10", "GA"),
        ("claude-opus-5.6", "GA"),
    ]
]


@pytest.mark.parametrize(
    ("host_name", "opus"), [("copilot", "claude-opus-5.10"), ("t3code", "claude-opus-5-6")]
)
def test_newest_is_the_highest_released_version_of_each_family(
    monkeypatch: pytest.MonkeyPatch, host_name: str, opus: str
) -> None:
    monkeypatch.setattr(models, "copilot_catalog", lambda: CATALOG)
    held = {family: model.id for family, model in models.families(host_name).items()}
    assert (held["sol"], held["opus"]) == ("gpt-10-sol", opus), held
    assert models.resolve(host_name, "newest-sol")[0] == models.families(host_name)["sol"]


@pytest.mark.parametrize("host_name", ["t3code", "copilot"])
def test_a_start_through_newest_records_its_model_once_and_tells_a_newer_one(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, host_name: str
) -> None:
    host(monkeypatch, host_name)
    mine(repo, host_name, "model: newest-sonnet")
    newest = models.families(host_name)["sonnet"].id
    generic = host_name == "copilot"  # it gives a model other than the agent file's to no named one
    path = repo / ".agents" / "changes" / journal.FILE

    def moves() -> list[dict[str, Any]]:
        read = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        return [e for e in map(json.loads, read) if e["type"] == "newest@1"]

    for _ in range(2):  # the first record of a family wakes no one, and is written once
        code, out, err = chantier("brief", "coder")
        assert code == 0 and MARK in out and "newer model" not in err, err
        assert ("agent: (generic)" in out) == generic, out
        assert [(e["old"], e["new"], e["wakes"]) for e in moves()] == [(None, newest, False)]

    def pushed() -> tuple[str, list[str]]:  # the `events` topic, which `live` and the web page read
        project = SimpleNamespace(repo=Repo.find())
        projects = SimpleNamespace(refresh=lambda: None, get=lambda _: project)
        ctx: Any = SimpleNamespace(journal_seen={}, projects=projects)
        read = topics.read(ctx, "events", protocol.EventsArgs(project="p", after=0), None)
        assert read is not None and read[1] is not None
        return read[0], [e["text"] for e in read[1]["lines"] if e["type"] == "newest@1"]

    assert pushed() == ("1", [])  # sent to no one, the cursor past it
    pull = ("watch", "--once", "--after", "0")
    assert not any("newer model" in line for line in chantier(*pull)[1])  # told to no one
    path.write_text(path.read_text("utf-8").replace(newest, "claude-sonnet-4.5"), "utf-8")
    code, out, err = chantier("brief", "coder")
    assert code == 0 and "newer model in use: Newest Sonnet claude-sonnet-4.5 -> " in err, err
    assert ("the role now starts as a generic agent, with every tool" in err) == generic, err
    assert [(e["wakes"], e["generic"]) for e in moves()] == [(False, generic), (True, generic)]
    assert not any("newer model" in line for line in out)  # never in the prompt
    told = [line for line in chantier(*pull)[1] if "newer model" in line]
    assert len(told) == 1 and " claude-sonnet-4.5 -> " in told[0], told
    assert pushed() == ("2", told)


def test_a_newest_entry_that_a_release_made_equal_to_a_pinned_one_warns_and_blocks_no_save(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "claude")
    mine(repo, "claude", "model: [newest-sonnet, claude-sonnet-5-6]")
    code, out, err = chantier("playbook")
    said = "\n".join(out) + err
    assert code == 0 and "config warning: chantier.yaml:5: " in said, said
    assert "the later entry is ignored" in said
    code, _, err = chantier("models", "set", "inspector", "opus", "--host", "claude")
    assert code == 0, err


NONE_LINE = choice.NONE_MODEL.format(role="coder", entries=", ".join(CODE))
FLAG = "--offered and --provider are for T3 Code only: this host is "
STOPS = [
    ("none offered", "t3code", offered("x/other"), NONE_LINE),
    ("not a pair", "t3code", offered("sonnet"), '--offered "sonnet" is not <provider>/<model>'),
    ("off T3 Code", "claude", offered("x/sonnet"), FLAG + "Claude Code"),
    ("a provider off T3 Code", "copilot", ["--provider", "x"], FLAG + "Copilot"),
]


@pytest.mark.parametrize("case", STOPS, ids=[c[0] for c in STOPS])
def test_brief_stops_with_no_prompt_when_it_cannot_choose(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, list[str], str],
) -> None:
    name, host_name, words, line = case
    host(monkeypatch, host_name)
    code, out, err = chantier("brief", "coder", *words)
    assert code == EXIT_PRECONDITION and line in err and not out, (out, err)
    if name == "none offered":
        assert "or set model: inherit there to run the parent's model" in line
        _, told, _ = chantier("playbook", *words)
        assert any(line in ln for ln in told), told


REFUSED = [
    ("empty", "claude", "model: []", 'role "coder": "model" is an empty list'),
    ("twice", "claude", "model: [sonnet, sonnet]", 'names the model "claude-sonnet-5-6" twice'),
    ("inherit in a list", "t3code", "model: [inherit, gpt-9]", '"inherit" stands alone'),
    ("inherit on Copilot", "copilot", "model: inherit", "is not valid on Copilot"),
    ("malformed on Copilot", "copilot", "model: a b", 'model "a b" is not valid on Copilot'),
    ("a bad entry", "copilot", "escalation: [gpt-9, 77]", 'model "77": name the model'),
    ("default in a list", "copilot", "model: [gpt-9, default]",
     'role "coder": "model": no model is named "default"'),
    ("null in a list", "t3code", "escalation: [null, gpt-9]",
     'role "coder": "escalation": no model is named "null"'),
    ("a quoted default in a list", "claude", 'model: [sonnet, "default"]',
     'role "coder": "model": no model is named "default"'),
    ("two spellings of one model", "t3code", "model: [claude-sonnet-5-6, claude-sonnet-5.6]",
     'role "coder": "model" names the model "claude-sonnet-5.6" twice'),
    ("unknown family", "claude", "model: newest-foo", 'no family "foo" on Claude Code'),
    ("unknown family on T3 Code", "t3code", "model: newest-foo", 'no family "foo" on T3 Code'),
    ("unknown family on Copilot", "copilot", "model: newest-foo",
     'no family "foo" on Copilot; known: newest-'),
    ("a provider's family", "t3code", "model: mine/newest-opus", '"mine/newest-opus"'),
]  # fmt: skip


@pytest.mark.parametrize("case", REFUSED, ids=[c[0] for c in REFUSED])
def test_a_list_that_cannot_be_read_is_refused_with_its_file_and_line(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, str, str],
) -> None:
    _, host_name, line, words = case
    host(monkeypatch, host_name)
    mine(repo, host_name, line)
    code, out, err = chantier("playbook")
    said = "\n".join(out) + err
    assert code == EXIT_PRECONDITION and "chantier.yaml:5: " in said and words in said, said


@pytest.mark.parametrize("value", ["[sonnet]", "default"])
def test_a_fallback_key_is_refused_with_the_line_to_write_instead(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    host(monkeypatch, "claude")
    (repo / "chantier.yaml").write_text(
        f"hosts:\n  claude:\n    fallback: {value}\n", encoding="utf-8"
    )
    code, out, err = chantier("playbook")
    want = (
        "chantier.yaml:3: hosts.claude.fallback is gone: write each role's list instead, "
        'hosts.claude.roles.<role>.model: [<first>, <next>], and remove "fallback"'
    )
    assert code == EXIT_PRECONDITION and want in "\n".join(out) + err, (out, err)


def test_a_copilot_list_takes_an_identifier_outside_the_catalog_and_marks_a_generic_start(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "copilot")
    mine(repo, "copilot", "model: [my-model-9, gpt-6.1-sol]")
    held = block(chantier, "coder")
    assert held[0] == "agent: (generic)", held
    model = next(ln for ln in held if ln.startswith("model: "))
    assert model.startswith("model: my-model-9 (generic) next=gpt-6.1-sol "), model
    assert not model.endswith("(generic)")  # the agent file's own model: a named start


@pytest.mark.parametrize("role", CRITICS)
def test_a_copilot_critics_brief_holds_the_contract_a_generic_start_needs(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    host(monkeypatch, "copilot")
    code, out, err = chantier("brief", role, *points_for(role))
    assert code == 0, err
    starts, problems = read_starts(Repo.find(readonly=True), "copilot")
    lines = role_contract_lines("copilot", role, starts)
    assert not problems and lines
    text = brief_path(out).read_text("utf-8")
    assert all(ln in text for ln in lines), lines


CRITIC_STARTS = {
    "claude": "model: fable (claude-fable-5-2, Claude Fable 5.2) "
    "next=opus (claude-opus-5-6, Claude Opus 5.6)",
    "t3code": f"model: {CRITIC[0]} next={', '.join(CRITIC[1:])}",
}


@pytest.mark.parametrize("role", CRITICS)
@pytest.mark.parametrize("host_name", sorted(CRITIC_STARTS))
def test_a_critics_brief_starts_on_its_whole_shipped_list(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, host_name: str, role: str
) -> None:
    host(monkeypatch, host_name)
    held = block(chantier, role, *points_for(role))
    assert CRITIC_STARTS[host_name] in held, held


def test_the_next_brief_of_an_open_batch_shows_a_list_changed_after_open(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (cr,) = open_batch(repo, chantier, monkeypatch, "Live lists")
    sonnet = "sonnet (claude-sonnet-5-6, Claude Sonnet 5.6)"
    assert block(chantier, "coder", cr) == [
        "agent: chantier:coder",
        f"model: {sonnet}",
        "escalation: opus (claude-opus-5-6, Claude Opus 5.6)",
        "effort: medium",
    ]
    mine(repo, "claude", "model: [haiku, sonnet]\n        effort: high")
    held = block(chantier, "coder", cr)
    assert held[1] == f"model: haiku (claude-haiku-5-5, Claude Haiku 5.5) next={sonnet}"
    assert held[-1] == "effort: high"
