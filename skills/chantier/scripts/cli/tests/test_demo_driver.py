"""The Demo driver (CR-654): its brief and the four facts only it takes, its stop of a background
task on the three hosts, the `demo:` line of the instructions' `chantier` section, the old role
name a `chantier.yaml` may still hold, and the record that follows the CR from folder to folder."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
from batch_helpers import DEMO_WORDS, changes, host, open_batch, record, write_record
from conftest import PLUGIN_ROOT, SKILL, Chantier, sh
from test_batch_end import merge
from test_brief import _norm
from test_driver_prompt import PROJECT_SECTION, brief_facts, brief_of, brief_path, prompt_of
from test_plugin_files import agent_file
from test_release_leaves import steered

from chantier.commands.help import load_topics
from chantier.core.errors import EXIT_PRECONDITION
from chantier.roles_data import gone_roles, load_roles

REFS = SKILL / "references"
HOSTS = ("claude", "copilot", "t3code")
ARCHIVED = "261201-1000-990-demo-record"
OLD = "hosts:\n  claude:\n    roles:\n      demo-explorer:\n        model: opus\n"
WARNING = (
    'config warning: chantier.yaml:4: role "demo-explorer" is gone, ignored: '
    'set its models under "demo-driver"'
)


def _brief(chantier: Chantier, *words: str) -> tuple[int, list[str], str]:
    return chantier("brief", "demo-driver", *words)


def _words(**given: str) -> list[str]:
    """The four options, each replaced by `given` (by its dest-free name) or dropped when ''."""
    pairs = dict(zip(DEMO_WORDS[::2], DEMO_WORDS[1::2], strict=True))
    pairs |= {f"--{k.replace('_', '-')}": v for k, v in given.items()}
    return [w for k, v in pairs.items() if v for w in (k, v)]


@pytest.mark.parametrize("where", ["archived", "in the batch"])
@pytest.mark.parametrize("on", HOSTS)
def test_the_demo_drivers_brief_holds_the_card_the_facts_and_the_cr_drivers_models(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, on: str, where: str
) -> None:
    if where == "in the batch":
        (cr,) = open_batch(repo, chantier, monkeypatch, "Shown", on=on)
        record_cr = cr
    else:
        host(monkeypatch, on)
        record_cr = "CR-990"
    archive = changes(repo) / "5-archives" / ARCHIVED
    archive.mkdir(parents=True)
    code, out, err = _brief(chantier, *_words(crs=record_cr, record_cr=record_cr))
    assert code == 0, err
    assert (
        prompt_of(out)[0]
        == f"chantier demo-driver for the Chief of Staff, in the project {repo.as_posix()}."
    )
    text = _norm(brief_path(out))
    card = (SKILL / "references" / "demo-driver.md").read_text("utf-8").replace("\r\n", "\n")
    assert text.startswith(card.rstrip("\n") + "\n\n=== floor\n")
    facts = text.split("\n\n=== facts\n", 1)[1].split("\n\n=== host rows", 1)[0].split("\n")
    folder = archive if where == "archived" else next((changes(repo) / "4-batch").glob("*/101-*"))
    head = sh("git", "rev-parse", "HEAD", cwd=repo).strip()
    assert facts[facts.index("kind: asked") :] == [
        "kind: asked",
        f"CRs: {record_cr}",
        f"commit: {head}",
        f"record CR: {record_cr}",
        f"CR folder: {folder.as_posix()}",
        f"output folder: {(folder / 'work' / 'demo').as_posix()}",
        f"planning folder: {changes(repo).as_posix()}",
    ]
    assert not (folder / "work").exists(), "brief creates no folder"
    # the CR driver's models, with or without an open batch: the same list and effort on the host
    block = out[out.index("=== start (not part of the prompt)") :]
    assert block[1] == "agent: chantier:demo-driver" or on != "claude"
    code, listed, err = chantier("models", "cr-driver", "--host", on)
    assert code == 0, err
    want = listed[1].split(": ", 1)[1].removesuffix(" (defaults)")
    first = want.split(", ")[0]
    assert any(ln.startswith("model: ") and first.split(" ")[0] in ln for ln in block), block


@pytest.mark.parametrize(
    ("words", "said"),
    [
        (_words(kind=""), "demo-driver needs --kind: --kind not given"),
        (_words(crs=""), "demo-driver needs --crs: --crs not given"),
        (_words(commit=""), "demo-driver needs --commit: --commit not given"),
        (_words(record_cr=""), "demo-driver needs --record-cr: --record-cr not given"),
        (_words(commit="no-such-rev"), "--commit no-such-rev is not a commit of "),
        (_words(record_cr="CR-991"), "CR-991 is not found: no CR folder of that number"),
        (_words(crs="CR-990,CR-992"), "CR-992 is not found: no CR folder of that number"),
    ],
)
def test_the_demo_drivers_brief_refuses_a_missing_fact_and_one_that_names_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, words: list[str], said: str
) -> None:
    host(monkeypatch, "claude")
    (changes(repo) / "5-archives" / ARCHIVED).mkdir(parents=True)
    code, out, err = _brief(chantier, *words)
    assert code == EXIT_PRECONDITION and f"brief: {said}" in err and not out, err


@pytest.mark.parametrize("option", ["kind", "crs", "commit", "record-cr"])
def test_another_role_is_refused_the_demo_drivers_facts(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, option: str
) -> None:
    (cr,) = open_batch(repo, chantier, monkeypatch, "Shown")
    value = "stack" if option == "kind" else "HEAD" if option == "commit" else cr
    roles = [r.name for r in load_roles() if not r.brief_options]
    assert "demo-driver" not in roles and "coder" in roles
    code, out, err = chantier("brief", "coder", cr, f"--{option}", value)
    assert code == EXIT_PRECONDITION and not out
    assert f"brief: --{option} is for demo-driver only, not coder" in err


@pytest.mark.parametrize("on", HOSTS)
def test_the_demo_driver_stops_what_it_started_with_the_hosts_means_on_each_host(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, on: str
) -> None:
    body = agent_file("demo-driver", "claude").read_text("utf-8")
    assert re.search(r"^tools: .*\bTaskStop\b", body, re.M)
    host(monkeypatch, on)
    (changes(repo) / "5-archives" / ARCHIVED).mkdir(parents=True)
    code, out, err = _brief(chantier, *DEMO_WORDS)
    assert code == 0, err
    text = _norm(brief_path(out))
    rows = text.split("\n\n=== host rows: ", 1)[1]
    assert "\nstop-own-background-task: " in "\n" + rows
    file = SKILL / "references" / "hosts" / f"{'claude-code' if on == 'claude' else on}.json"
    row = next(
        r
        for r in json.loads(file.read_text("utf-8"))["rows"]
        if r["capability"] == "stop-own-background-task"
    )
    assert {"demo-driver", "chief-of-staff"} <= set(row["roles"])


# the project's `chantier` section: a `demo:` line is no review step, another name still is
DEMO_LINE = '- demo: `docs/demo/README.md`, "A live demo"\n'
SECTION = PROJECT_SECTION.replace(
    "- release: RELEASING.md\n", f"- release: RELEASING.md\n{DEMO_LINE}"
)


def test_a_demo_line_of_the_chantier_section_is_no_review_step_and_no_file_the_rules_load(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (repo / "docs" / "demo").mkdir(parents=True)
    (repo / "docs" / "demo" / "README.md").write_text("# Demo\n", encoding="utf-8")
    shipped = (PLUGIN_ROOT / "AGENTS.md").read_text("utf-8")
    assert DEMO_LINE in shipped.replace("\r\n", "\n")
    with (repo / "AGENTS.md").open("a", encoding="utf-8") as f:
        f.write(SECTION)
    open_batch(repo, chantier, monkeypatch, "One")
    code, out, err = chantier("take", "CR-101", "--note", "why", "--epoch", 1)
    assert code == 0, err
    _, lines = brief_of(chantier, out)
    team = next(ln for ln in lines if ln.startswith("Team: "))
    assert "review step docs-review:" in team and "review step demo" not in team
    assert "review step style-review:" in team
    code, listed, err = chantier("rules")
    assert code == 0, err
    assert not any("docs/demo/README.md" in ln for ln in listed), listed
    # the same line as a link is a file the rules load, so the code form is what keeps it out
    text = (repo / "AGENTS.md").read_text("utf-8")
    (repo / "AGENTS.md").write_text(
        text.replace(DEMO_LINE, "- demo: [A live demo](docs/demo/README.md)\n"), encoding="utf-8"
    )
    code, listed, err = chantier("rules")
    assert code == 0 and any("docs/demo/README.md" in ln for ln in listed), err


def test_a_chantier_yaml_that_sets_the_old_role_loads_with_one_warning_and_the_new_one_runs(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch, "claude")
    assert gone_roles() == {"demo-explorer": "demo-driver"}
    path = repo / "chantier.yaml"
    path.write_text(OLD, encoding="utf-8")
    (changes(repo) / "5-archives" / ARCHIVED).mkdir(parents=True)
    for words in (("playbook",), ("rules",), ("models", "--host", "claude")):
        code, out, err = chantier(*words)
        assert code == 0, (words, err)
        assert out.count(WARNING) == 1, (words, out)
    code, out, err = _brief(chantier, *DEMO_WORDS)
    assert code == 0, err
    assert "model: sonnet (claude-sonnet-5-5, Claude Sonnet 5.5)" in out, "its own list"
    code, out, err = chantier("models", "set", "demo-driver", "opus", "--host", "claude")
    assert code == 0, err
    held = path.read_text("utf-8")
    assert held.startswith(OLD) and "demo-driver:" in held, held
    code, out, err = chantier("models", "demo-driver", "--host", "claude")
    assert (
        out[1].startswith("demo-driver: claude-opus-5-5 (repository)") and out.count(WARNING) == 1
    ), out
    code, out, err = chantier("models", "set", "demo-explorer", "opus", "--host", "claude")
    assert code == EXIT_PRECONDITION and 'is gone: set its models under "demo-driver"' in err
    path.write_text(OLD.replace("demo-explorer", "codr"), encoding="utf-8")
    code, out, err = chantier("playbook")
    assert code == EXIT_PRECONDITION and "not one of the plugin" in " ".join([*out, err])


def test_the_record_and_the_demo_file_follow_the_cr_to_its_archive(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(tmp_path / "claude-projects"))
    (cr,) = open_batch(repo, chantier, monkeypatch, "Followed")
    number = cr.removeprefix("CR-")
    steered(repo, chantier, tmp_path)
    data = record(repo)
    data["crs"][0].update(status="ready", pr="https://example.com/pr/1", pr_draft=False)
    write_record(repo, data)
    (folder,) = (changes(repo) / "4-batch").glob(f"*/{number}-*")
    demo = folder / "work" / "demo"
    demo.mkdir(parents=True)
    (demo / "20261201-1000-demo.md").write_text("the visit\n", encoding="utf-8")
    (demo / "record.md").write_text("demo: first visit\n", encoding="utf-8")
    words = ["--kind", "batch", "--crs", cr, "--commit", "HEAD", "--record-cr", cr]

    def output() -> str:
        code, out, err = _brief(chantier, *words)
        assert code == 0, err
        return next(ln for ln in brief_facts(out) if ln.startswith("output folder: "))

    assert output() == f"output folder: {demo.as_posix()}"
    data = record(repo)
    data["crs"][0]["notes"] = [f"note {i}" for i in range(12)]
    write_record(repo, data)
    assert (demo / "record.md").read_text("utf-8") == "demo: first visit\n"
    code, _, err = merge(chantier, cr)
    assert code == 0, err
    (done,) = (changes(repo) / "4-batch" / "3-done").glob(f"{number}-*")
    assert (
        not folder.exists() and output() == f"output folder: {(done / 'work' / 'demo').as_posix()}"
    )
    with (done / "work" / "demo" / "record.md").open("a", encoding="utf-8") as f:
        f.write("demo: second visit\n")
    code, _, err = chantier("close", "--yes")
    assert code == 0, err
    (kept,) = (changes(repo) / "5-archives").glob(f"*-{number}-*")
    assert not done.exists() and not folder.exists()
    monkeypatch.delenv("CHANTIER_BATCH")  # the batch is closed: a visit after it has none
    assert (kept / "work" / "demo" / "record.md").read_text("utf-8") == (
        "demo: first visit\ndemo: second visit\n"
    )
    assert (kept / "work" / "demo" / "20261201-1000-demo.md").read_text("utf-8") == "the visit\n"
    assert output() == f"output folder: {(kept / 'work' / 'demo').as_posix()}"
    assert len(list((changes(repo)).rglob("20261201-1000-demo.md"))) == 1


# the demo (CR-654): the Chief of Staff's offers and record, and the Demo driver's rules
DEMO = {
    "topics/demo.md": [
        "It never starts an implementation: no commit, push, PR, or write in a CR's worktree.",
        "Prepare any fixture outside the repository's tracked files and remove it at the end.",
        "nothing `to come` but release CRs",
        "A partial stack, a lone PR or one PR of a stack gets none",
        "the demo needs the user at the machine where the project runs",
        "never on a timer or at a wake",
        "`work/demo/record.md`",
        "A demo is never an approval",
        "never click for them",
        "never by name or pattern",
    ],
    "demo-driver.md": [
        "never overwrite an earlier one",
        "fix, commit, push, comment or open a PR",
        "by name or pattern",
        "`$CHANTIER host stop-own-background-task`",
        "No private data in the file or its captures",
    ],
}


@pytest.mark.parametrize("card", DEMO)
def test_the_demo_cards_keep_their_rules(card: str) -> None:
    text = " ".join((REFS / card).read_text(encoding="utf-8").split())
    assert [w for w in DEMO[card] if w not in text] == [], card


def test_the_demo_trigger_names_the_stack_ask_and_the_card_its_heading() -> None:
    assert "stack-ready-to-merge" in load_topics()["demo"].trigger
    card = (REFS / "demo-driver.md").read_text(encoding="utf-8")
    assert card.startswith("# Demo Driver")
    assert not (REFS / "demo-explorer.md").exists()


# a record of the past keeps the old name; so does the data that declares it and the tests of it
OLD_ROLE = re.compile(rb"(?i)demo[- ]explorer")
KEPT = (
    "docs/release-notes/",
    "docs/proofs/",
    "evals/results/",
    "skills/chantier/roles.yaml",
    "skills/chantier/scripts/cli/tests/",
)


def test_no_live_file_names_the_old_demo_role() -> None:
    listed = subprocess.run(
        ["git", "-C", str(PLUGIN_ROOT), "ls-files", "-z"], capture_output=True, check=False
    )
    if listed.returncode != 0:
        pytest.skip("not a git checkout")
    files = [n for n in listed.stdout.decode("utf-8").split("\0") if n and not n.startswith(KEPT)]
    named = [
        n
        for n in files
        if (PLUGIN_ROOT / n).is_file() and OLD_ROLE.search((PLUGIN_ROOT / n).read_bytes())
    ]
    assert named == []
