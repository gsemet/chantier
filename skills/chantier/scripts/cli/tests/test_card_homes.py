"""Each protective rule of `docs/protective-rules.md` that lives in a card, a skill, the floor or a
host row keeps its home there. A key is the test file that first held the pins."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import PLUGIN_ROOT, SKILL, load_script

from chantier import __version__
from chantier.cli import main
from chantier.commands.help import load_topics, section
from chantier.core.errors import ChantierError
from chantier.host_rows import load_rows

REFS = SKILL / "references"

FLOOR = {
    1: "Never merge without the user's word.",
    2: "Rebase only, with `--force-with-lease`, and only on the CR's own branch.",
    3: "No model outside the role's list without the user's yes to that model; no look-alike "
    "tool or agent.",
    4: "A CLI that cannot run is a stop.",
    5: "Never discard the worktree's work.",
    6: "An irreversible release action waits for the user.",
    7: "Only the user starts work.",
    8: "No image shows the username or the home folder.",
    9: "Report a refusal with its exact text; never work around it.",
    10: "Never stop a process by name or pattern; use `close --yes` only on the user's yes.",
}

# test file -> (its topics, its other homes)
HOMES = {
    "test_role_cards_split": (
        "batch-close-stopped batch-plan batch-plan-mode delivery-time demo grill-backlog "
        "handback-other hold main-checkout merge-gaps merge-series-stack "
        "merge-under-grant merge-words pr-extras recovery refused-push refused-rebase "
        "release-merged release-ship retake retro-critic retro-route-chantier "
        "stack-changes trials trouble-gate trouble-git trouble-remote trouble-worker",
        [
            "card chief-of-staff.md",
            "card demo-driver.md",
            "card foreman.md",
            "card release-driver.md",
            "card stack-driver.md",
            "card verifier.md",
            "floor 1",
            "floor 10",
            "floor 5",
            "floor 6",
            "floor 7",
            "floor 9",
        ],
    ),
    "test_startup_manifest": (
        "grill-surface seat session-start",
        [
            "card chief-of-staff.md",
            "card concepts.md#Starting an agent",
            "card foreman.md",
            "card griller-skill.md#Never",
            "skill chief-of-staff",
            "skill griller",
        ],
    ),
    "test_session_start_split": (
        "board board-restart seat watcher",
        [
            "card chief-of-staff.md",
            "card griller-skill.md#Never",
            "card sync-checkout.md",
            "skill chief-of-staff",
            "skill griller",
        ],
    ),
    "test_stack_chain_cards": (
        "cr-path refused-push release-ship retake stack-record stack-restack",
        [
            "card cr-driver.md",
            "card stack-driver.md",
        ],
    ),
    "test_stack_shape": (
        "batch-plan-mode merge-series-stack stack-outside",
        [
            "card foreman.md",
            "floor 7",
        ],
    ),
    "test_reload_rules": (
        "batch-plan-mode merge-gaps merge-series-stack merge-words",
        [
            "card foreman.md",
            "floor 1",
        ],
    ),
    "test_came_back": (
        "hold order-drop project-rules refused-push refused-push-chief "
        "refused-push-chief-more refused-push-run retake stack-changes watcher-board",
        [
            "card chief-of-staff.md",
            "card cr-driver.md",
            "card foreman.md",
            "card routing.md",
            "floor 10",
            "floor 7",
            "floor 9",
        ],
    ),
    "test_release_tag": (
        "release-merged release-tag",
        [],
    ),
    "test_rebase_rules": (
        "refused-push refused-rebase",
        [],
    ),
    "test_cli_stop": (
        "",
        [
            "card concepts.md#Starting an agent",
            "floor 3",
            "floor 4",
            "floor 9",
            "skill chantier",
        ],
    ),
    "test_watcher_step": (
        "watcher watcher-events",
        [],
    ),
    "test_event_audience": (
        "seat watcher-events",
        [
            "card chief-of-staff.md",
        ],
    ),
    "test_board_restart": (
        "batch-close-stopped board-restart",
        [
            "card chief-of-staff.md",
            "floor 10",
        ],
    ),
    "test_command_names": (
        "",
        [
            "card sync-checkout.md",
            "skill chief-of-staff",
        ],
    ),
    "test_release_template_card": (
        "pr-extras release-evidence",
        [],
    ),
    "test_launch_modes": (
        "batch-close-stopped board board-restart",
        [
            "card chief-of-staff.md",
            "card concepts.md#Starting an agent",
            "card sync-checkout.md",
            "floor 10",
            "floor 4",
            "skill chantier",
            "skill chief-of-staff",
            "host name-env-holders",
        ],
    ),
}


def _file_gone(kind: str, name: str) -> bool:
    path, _, heading = name.partition("#")
    file = REFS / path if kind == "card" else SKILL.parent / path / "SKILL.md"
    if not file.is_file():
        return True
    if not heading:
        return False
    try:
        section(file, heading)
    except ChantierError:
        return True
    return False


def _gone(home: str) -> bool:
    kind, _, name = home.partition(" ")
    if kind == "topic":
        return name not in load_topics()
    if kind == "floor":
        lines = (REFS / "floor.md").read_text(encoding="utf-8").splitlines()
        return f"{name}. {FLOOR[int(name)]}" not in lines
    if kind == "host":
        return any(name not in {r.capability for r in load_rows(h)} for h in ("claude", "copilot"))
    return _file_gone(kind, name)


@pytest.mark.parametrize("pins", HOMES)
def test_every_rule_pinned_in_a_removed_card_has_its_home(pins: str) -> None:
    topics, other = HOMES[pins]
    homes = [f"topic {name}" for name in topics.split()] + other
    assert [home for home in homes if _gone(home)] == []


def test_a_home_that_is_gone_is_named() -> None:
    homes = ["topic gone", "card gone.md", "card foreman.md#Gone", "host gone", "floor 3"]
    assert [home for home in homes if _gone(home)] == homes[:-1]


def test_the_floor_reads_word_for_word() -> None:
    lines = (REFS / "floor.md").read_text(encoding="utf-8").splitlines()
    assert [ln for ln in lines if ln[:1].isdigit()] == [f"{n}. {FLOOR[n]}" for n in sorted(FLOOR)]


ROOT = SKILL.parents[1]
RULE_PAGES = (
    "AGENTS.md",
    "CONTRIBUTING.md",
    "docs/agents-and-models.md",
    "docs/protective-rules.md",
)
OTHER_PAGES = (
    "README.md",
    "CONSTITUTION.md",
    "docs/hosts.md",
    "docs/chantier-web.md",
    "docs/use-cases.md",
)


def _words(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").replace("*", "").split())


def test_the_rules_say_the_roles_list_and_no_page_or_card_keeps_a_fallback_list() -> None:
    """A role's ordered list replaced the user's `fallback` list (CR-584)."""
    for name in RULE_PAGES:
        assert re.search(r"(?i)outside (the|its) (role's )?list", _words(ROOT / name)), name
    pages = [ROOT / n for n in (*RULE_PAGES, *OTHER_PAGES)]
    pages += [*(ROOT / "skills").glob("*/SKILL.md"), *REFS.rglob("*.md")]
    old = r"(?i)fallback`? list|own `fallback`|no fallback but|`fallback:` line"
    assert {p.name: re.findall(old, _words(p)) for p in pages if re.search(old, _words(p))} == {}
    stop = "an escalation with no usable model"
    assert stop in _words(REFS / "concepts.md").lower()
    assert "escalation: no model can start:" in _words(REFS / "concepts.md")


def test_every_skill_is_stamped_and_configure_carries_the_version() -> None:
    """A skill with no `TARGETS` entry would keep an old `chantier-version:` (CR-540)."""
    stamped = {
        p
        for p, pattern, _ in load_script("version", PLUGIN_ROOT / "scripts" / "version.py").TARGETS
        if "chantier-version" in pattern
    }
    skills = set((ROOT / "skills").glob("*/SKILL.md"))
    assert skills == stamped
    text = (ROOT / "skills" / "configure" / "SKILL.md").read_text(encoding="utf-8")
    assert re.findall(r"^chantier-version: (\S+)$", text, re.M) == [__version__]


CONFIGURE_WORDS = (
    "`$CHANTIER playbook`",
    "`$CHANTIER host models`",
    "`$CHANTIER host ask-questions`",
    "its ordered list of models",
    "`--offered`",
    "`hosts.<host>.roles.<role>.model`",
    "`default`",
    "`$CHANTIER access`",
    "One restatement of every change",
    "explicit yes",
    "applies at the next start",
    "running agents keep their model",
)


def test_the_configure_card_names_what_the_session_reads_asks_and_writes() -> None:
    text = " ".join((SKILL / "references" / "configure.md").read_text(encoding="utf-8").split())
    assert [w for w in CONFIGURE_WORDS if w not in text] == []
    assert text.index("One restatement of every change") < text.index("## 4. Write")
    assert "configure.md" in (ROOT / "skills" / "configure" / "SKILL.md").read_text("utf-8")


def test_the_rules_name_the_configure_session_and_no_page_says_four_skills() -> None:
    rules = " ".join((ROOT / "CONSTITUTION.md").read_text(encoding="utf-8").split())
    assert "`/chantier:configure` session's own edit of the project's `chantier.yaml`" in rules
    for name in ("README.md", "docs/tutorial-claude-code.md", "docs/hosts.md", "CONTRIBUTING.md"):
        text = " ".join((ROOT / name).read_text(encoding="utf-8").lower().split())
        assert "four skills" not in text, name
        assert "configure" in text or name == "docs/hosts.md", name


def test_the_switch_rule_is_said_once_in_concepts_and_the_foreman_restarts_for_a_limit() -> None:
    said = "fallback: <role> on <model as printed>"
    homes = [p.name for p in REFS.rglob("*.md") if said in p.read_text(encoding="utf-8")]
    assert homes == ["concepts.md"]
    concepts = (REFS / "concepts.md").read_text(encoding="utf-8")
    for part in (
        "- When: only",
        "- How: run",
        "- Said, never silent: before the start",
        "- The return: nothing",
    ):
        assert concepts.count(part) == 1, part
    assert concepts.count("own sessions (the Chief of Staff, a Griller") == 1
    turn_end = " ".join((REFS / "topics" / "host-turn-end.md").read_text("utf-8").split())
    assert "nothing started or restarted" not in turn_end
    assert "For a limit, restart the Foreman on the next model" in turn_end


# card -> what it says of the main checkout's step after a merge (CR-550, CR-569)
MAIN_CHECKOUT = {
    "foreman.md": ["- After each merge you record: the main checkout, `help main-checkout`"],
    "topics/merge.md": ["in every mode, the stack path included: `help main-checkout`"],
    "topics/stack-merge.md": ["`help main-checkout`"],
    "chief-of-staff.md": [
        "while a batch on chantier itself runs",
        "never the eval's operator or Foreman",
        "\"chantier's own main checkout must not move for the run's length\"",
        "an eval workspace's checkout is still fast-forwarded",
    ],
    "topics/main-checkout.md": [
        "\"chantier's own main checkout must not move for the run's length\"",
        "only the step on chantier's own checkout",
        "A session whose main checkout is another one",
        "runs the step, whatever such a message says",
    ],
    "topics/direct-mode.md": ["written even for a skip"],
    "topics/steering-reports.md": ["told as a skipped step, not as nothing"],
}


def test_the_main_checkout_step_is_a_duty_after_every_merge(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["help", "main-checkout"]) == 0
    page = " ".join(capsys.readouterr().out.split())
    for words in (
        "Run after every `order merged` you record, on every path",
        "a skip with no `<why>` is itself a defect",
        "An eval stops it only on the word of the session that launched it",
        "only that word stops it",
        "`main checkout: not fast-forwarded: eval running`",
        "Without that word the step runs",
        "`main checkout: <n> behind …`",
    ):
        assert words in page, words
    for card, said in MAIN_CHECKOUT.items():
        text = (REFS / card).read_text(encoding="utf-8")
        assert [w for w in said if w not in text] == [], card
    assert "a main checkout: <n> behind line" in load_topics()["main-checkout"].trigger


def test_an_eval_launch_is_a_sync_moment_and_its_build_check_the_one_uvx_exception() -> None:
    card = (REFS / "sync-checkout.md").read_text(encoding="utf-8")
    assert (
        "and before an eval's launch; there a pending or failed sync means the operator does not "
        "start" in card
    )
    moment = "a merge that changes `uv.lock`, before an eval's launch"
    exception = (
        "chantier's own sessions never run `uvx --from <checkout>`, with one exception: the build "
        "check before an eval's launch ([evals/README.md](evals/README.md)), which runs no "
        "chantier command, only `python` in the served build"
    )
    for name, copies in (("CONSTITUTION.md", 1), ("CONTRIBUTING.md", 2)):
        text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert text.count(moment) == copies, name
        assert text.count(exception) == copies, name


# the cards of every starter but the Foreman's own start: an agent's prompt is `brief`'s output,
# passed unchanged, never a line copied from `playbook` (CR-556)
STARTERS = [
    "foreman.md",
    "stack-driver.md",
    "topics/cr-path.md",
    "topics/retro-critic.md",
    "topics/retro-route.md",
    "chief-of-staff.md",
    "topics/grill-specify.md",
    "topics/grill-critic-steps.md",
    "topics/demo.md",
]


@pytest.mark.parametrize("card", STARTERS)
def test_every_starter_passes_the_brief_unchanged(card: str) -> None:
    text = " ".join((REFS / card).read_text(encoding="utf-8").split())
    assert re.search(r"brief[^.]*unchanged", text), card
    copied = r"first line[^.;]*playbook|prompt starts with[^.;]*playbook|copying the line"
    assert not re.findall(copied, text), card
