"""`chantier issues`: its refusals (nothing written), the one labels read and the labels'
creation on `--create-label`, `on` and `off`, the cost line per host and the allow-rules line.

`gh` is a stand-in at the connectors' one spawn point; no test reaches a forge."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import Chantier, sh

from chantier.commands.issues import IDLE_PER_DAY
from chantier.connectors import run as run_mod
from chantier.core import clock

NOW = "2026-12-05T00:00:00Z"
OWNER = "issues:\n  owner: someone\n"
READ = ["api", "--paginate", "repos/acme/demo/labels?per_page=100"]
PRIORITIES = {"P1": "b60205", "P2": "d93f0b", "P3": "fbca04", "P4": "c2e0c6"}
LABELS = ["chantier", *PRIORITIES]


def create(label: str) -> list[str]:
    said, colour = "chantier priority", PRIORITIES.get(label, "5319e7")
    if label == "chantier":
        said = "chantier listens to the owner's /chantier comments here"
    args = ["label", "create", label, "--repo", "acme/demo", "--description", said]
    return [*args, "--color", colour]


LISTENING = (
    "issues: listening on acme/demo for someone's /chantier comments on issues labelled "
    "chantier, every 30m"
)
RULES = [
    "gh api repos/*/issues/comments/*",
    "gh issue view *",
    "gh issue comment *",
    "gh api repos/*/issues/*/comments *",
    "gh issue edit *",
    "gh api -X PATCH repos/*/issues/comments/*",
]


class Gh:
    """`gh`: the repository's labels, and whether creating one fails."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.labels, self.create_fails = list(LABELS), False
        self.calls: list[list[str]] = []
        monkeypatch.setattr(run_mod, "shutil", SimpleNamespace(which=lambda p: p))
        monkeypatch.setattr(
            run_mod,
            "subprocess",
            SimpleNamespace(run=self.run, TimeoutExpired=subprocess.TimeoutExpired),
        )

    def run(self, argv: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv[1:])
        if argv[1] == "api":
            found = json.dumps([{"name": x} for x in self.labels])
            return subprocess.CompletedProcess(argv, 0, found, "")
        if argv[1] == "label" and self.create_fails:
            return subprocess.CompletedProcess(argv, 1, "", "HTTP 403: must have admin rights\n")
        return subprocess.CompletedProcess(argv, 0, "{}", "")


@pytest.fixture
def gh(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Gh:
    """A project on GitHub whose `issues.owner` is set."""
    sh("git", "remote", "set-url", "origin", "https://github.com/acme/demo.git", cwd=repo)
    (repo / "chantier.yaml").write_text(OWNER, encoding="utf-8")
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix(NOW)
    return Gh(monkeypatch)


def file(repo: Path) -> Path:
    return repo / ".agents" / "changes" / "issues.json"


@pytest.mark.parametrize(
    ("case", "error"),
    [
        ("owner", "issues on: set issues.owner in chantier.yaml first (help issues)"),
        (
            "origin",
            "issues on: only GitHub issues are read; origin is "
            "git@gitlab.example.com:acme/demo.git",
        ),
        (
            "label",
            "issues on: acme/demo has no label chantier; on the user's yes: "
            "chantier issues on --create-label",
        ),
        ("creation", "HTTP 403: must have admin rights"),
    ],
)
def test_on_refused_writes_nothing(
    repo: Path, gh: Gh, chantier: Chantier, case: str, error: str
) -> None:
    if case == "owner":
        (repo / "chantier.yaml").unlink()
    elif case == "origin":
        sh("git", "remote", "set-url", "origin", "git@gitlab.example.com:acme/demo.git", cwd=repo)
    elif case == "label":
        gh.labels = []
    else:
        gh.labels, gh.create_fails = [], True
    flag = ["--create-label"] if case == "creation" else []
    code, _, err = chantier("issues", "on", *flag)
    assert code != 0 and error in err, err
    assert not file(repo).exists()
    expected = {
        "owner": [],
        "origin": [],
        "label": [READ],
        "creation": [READ, create("chantier")],
    }
    assert gh.calls == expected[case]


@pytest.mark.parametrize(
    ("there", "flag"),
    [(LABELS, True), ([], True), (["chantier", "P1", "P3"], False)],
    ids=["labels there", "labels created", "priorities missing"],
)
def test_on_writes_the_file_and_creates_the_labels_only_when_asked(
    repo: Path, gh: Gh, chantier: Chantier, there: list[str], flag: bool
) -> None:
    gh.labels = list(there)
    code, out, err = chantier("issues", "on", *(["--create-label"] if flag else []))
    assert code == 0, err
    made = [x for x in LABELS if x not in there] if flag else []
    assert gh.calls == [READ, *(create(x) for x in made)]
    said = [f"issues: label {x} created on acme/demo" for x in made]
    if there and not flag:
        said = [
            "issues: labels missing: P2, P4; on the user's yes: chantier issues on --create-label"
        ]
    assert out[: len(said) + 1] == [*said, LISTENING]
    assert out[len(said) + 1].startswith("issues: cost: while listening,")
    assert json.loads(file(repo).read_text(encoding="utf-8")) == {
        "schema": 1,
        "listening": True,
        "on_at": NOW,
        "read_at": NOW,
    }
    ignored = (file(repo).parent / ".gitignore").read_text(encoding="utf-8")
    assert "/issues.json" in ignored.splitlines()


@pytest.mark.parametrize("host", ["t3code", "claude", "copilot"])
def test_on_says_what_it_costs_on_this_host(
    repo: Path, gh: Gh, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, host: str
) -> None:
    monkeypatch.setenv("CHANTIER_HOST", host)
    (repo / "chantier.yaml").write_text(OWNER + "  budget: 2\n", encoding="utf-8")
    code, out, err = chantier("issues", "on")
    assert code == 0, err
    cost = next(x for x in out if x.startswith("issues: cost: "))
    if host == "t3code":
        assert (
            "; on T3 Code each issue with a /chantier comment gets its own Griller session, which "
            "spends up to $2 before your yes; with no comment it is woken up to 48 times in 24 h "
            f"(about ${IDLE_PER_DAY} a day, counted in that budget), then ends"
        ) in cost
    else:
        named = {"claude": "Claude Code", "copilot": "Copilot"}[host]
        assert cost.endswith(f"; on {named} chantier only acknowledges (no issue Griller here)")


def test_on_when_on_writes_nothing_and_off_turns_it_off(
    repo: Path, gh: Gh, chantier: Chantier
) -> None:
    assert chantier("issues")[1][0] == "issues: listening off"
    assert chantier("issues", "on")[0] == 0
    before = file(repo).read_bytes()
    clock.fix("2026-12-06T00:00:00Z")
    code, out, _ = chantier("issues", "on")
    assert code == 0 and LISTENING in out and file(repo).read_bytes() == before
    assert chantier("issues")[1][:3] == [
        f"issues: listening on since {NOW}",
        "issues: repository acme/demo, owner someone, every 30m",
        f"issues: read_at {NOW}; the forge reader's last error: none",
    ]
    code, out, _ = chantier("issues", "off")
    assert code == 0
    assert out == ["issues: listening off; your watcher keeps its 2 h end again"]
    assert chantier("issues")[1][0] == f"issues: listening off (last turned on {NOW})"


@pytest.mark.parametrize("allowed", [True, False], ids=["rules there", "rules missing"])
def test_on_says_whether_the_allow_rules_are_there(
    repo: Path, gh: Gh, chantier: Chantier, allowed: bool
) -> None:
    if allowed:
        settings = repo / ".claude" / "settings.json"
        settings.parent.mkdir()
        rules = [f"{tool}({r})" for r in RULES for tool in ("Bash", "PowerShell")]
        settings.write_text(json.dumps({"permissions": {"allow": rules}}), encoding="utf-8")
    code, out, err = chantier("issues", "on")
    assert code == 0, err
    said = next(x for x in out if "allow" in x)
    if allowed:
        assert said == "issues: allow rules ok"
        assert not any(x.startswith("next: ") for x in out[:4])
    else:
        assert said.startswith("issues: 6 of 6 commands its agents run are not allowed")
        assert "next: on the user's yes, add the allow rules named above (help allow-rules)" in out


def test_create_label_goes_with_on_only(repo: Path, gh: Gh, chantier: Chantier) -> None:
    code, _, err = chantier("issues", "--create-label")
    assert code == 1 and "--create-label goes with `issues on`" in err and gh.calls == []
