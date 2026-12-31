"""`help`: the topic index (`references/topics.json`) resolves on both hosts, every topic file has a
topic, every topic a CLI line names exists, and the command prints what it says. The shipped
files are read at the head under test; the prepared files cover only what none of them can hold."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import SKILL

import chantier
from chantier import roles_data
from chantier.board.cli_run import judge
from chantier.cli import main
from chantier.commands.help import load_topics, section
from chantier.commands.rules import linked
from chantier.core import remote_wire

REFERENCES = SKILL / "references"
SRC = Path(chantier.__file__).resolve().parent
ROLES = list(roles_data.names())  # the roles `help --for` takes, from roles.yaml
# The two totals (CR-617): the bytes of every file of `references/topics/`, and of the whole of
# `references/` (`topics/`, `topics.json`, `hosts/` and `forges/` included). A CR that grows the
# cards raises a figure in the same PR, or removes as much text elsewhere. Each figure is its
# measure rounded up to the next 100 bytes, made by CR-617 on its base, a80a694e, with its edits.
# CR-618 raised both by its lines on the Chantier Board an isolated Griller starts and its watcher.
# CR-623 raised both by the `study-pr` topic and the cards' lines on a study with a PR.
# CR-625 raised both by the newer-data banner and refusal on the board-restart topic's first line.
# CR-637 raised both by the board-restart topic's lines on an older build's watcher and the
# restart's packages, and by the Board's names.
# CR-642 raised both, to the exact size of the cards, by its lines on the surface slots.
# CR-652 raised both by the `grill-visuals` topic, its host rows and the Griller's lines.
# CR-654 raised both, to the next 100 bytes of the cards' size, by the Demo driver's card, the
# `demo` topic's offers, restack and record, and the lines of the cards that name them.
# CR-663 raised REFERENCES_TOTAL by its line in `release-driver.md`.
# CR-666 raised `REFERENCES_TOTAL` by the two cards' rule on a user's correction.
# CR-664 raised both by the retro offer at the pause: how the kept points are presented and picked,
# and the Retro layout.
# CR-665 raised both by the lines on the session title: the Site Manager's start step and the
# `first-turn`, `foreman-start` and `titles` topics.
# CR-667 raised `REFERENCES_TOTAL` by the Inspector card's rule to try to refute the change.
# CR-668 raised REFERENCES_TOTAL by the sentences on the ids of the points to prove in
# `spec-writer.md` and `verifier.md`.
# CR-669 raised both by the release template's lines on a feature item and on performance, and by
# the `release-notes` and `release-evidence` topics' lines.
# CR-670 raised the references one by the T3 Code host rows on the write guard.
# CR-671 raised both, to the next 100 bytes, by the lines on a study or pruning CR in a stack.
# CR-674's dev-only reading's form in `topics.json` fits within that references figure: no raise.
# CR-675 raised both by `models set --surface` (`config`), the references one by `configure.md` too.
# CR-678 raised both by its two handover topics and cards' lines, the references one by host rows.
# CR-679 raised REFERENCES_TOTAL by the lines of `init.md` on a project in a planning surface.
# CR-686's whole `summary` commands in `spec-writer.md` fit within that references figure: no raise.
# CR-681 raised REFERENCES_TOTAL by the `remote-driver` topic and the lines that name it.
# CR-687 raised REFERENCES_TOTAL by the lines naming a worker's `brief` among the steps' commands.
# CR-682 raised both by the `remote-driver`, lease, lost-silent and gate trouble topics' lines.
# CR-683 raised both by the lines on described environments: `config`, `remote-driver`, the cards.
# CR-688 raised both by the launcher's rule: the host card, two topics and the sync page.
# CR-692 raised TOPICS_TOTAL by the PR template and its customised version moving out of
# `pr-template.md` into two topics; the references total did not grow.
# CR-693 raised REFERENCES_TOTAL by the ways of the T3 Code rows of the spec-writer and the critics,
# and, stacked on CR-692, TOPICS_TOTAL by the lines of its own three topics.
# CR-694 raised both by the creation steps and the migration in `init.md` and the surface topic.
# CR-699 raised both by the `worker-shell` topic's exception for a command over 4 minutes, the
# references one by the five cards' `Shell:` lines and the Inspector's exception too.
# CR-705 raised both by the `add-machine` topic and the lines that lead to it.
# CR-707 raised both by the `repair-cr` topic, the rule on minor decisions and the lines on the
# escalated rounds and the chained wait.
# CR-708 raised both by the Chief of Staff's card and host rows and by `talk-to-user` and its lines.
TOPICS_TOTAL = 405_300
REFERENCES_TOTAL = 774_000


def _run(
    capsys: pytest.CaptureFixture[str], *argv: str, cwd: Path | None = None
) -> tuple[int, list[str], str]:
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out.splitlines(), out.err


@pytest.mark.parametrize("host", ["claude", "copilot", "t3code"])
def test_every_topic_resolves_on_every_host(host: str) -> None:
    topics = load_topics()
    assert topics
    for t in topics.values():
        assert t.trigger.strip() and set(t.roles) <= set(ROLES), t.name
        for reading in t.readings:
            form = reading
            if isinstance(reading, dict):
                form = reading["dev"] if "dev" in reading else reading[host]
            file, _, heading = form.partition("#")
            body = (
                section(REFERENCES / file, heading)
                if heading
                else (REFERENCES / file).read_text("utf-8")
            )
            assert body.strip(), (t.name, form)


@pytest.mark.parametrize("role", ["cr-driver", "stack-driver", "foreman", "site-manager"])
def test_for_lists_only_that_roles_topics(capsys: pytest.CaptureFixture[str], role: str) -> None:
    code, out, _ = _run(capsys, "help", "--for", role)
    assert code == 0
    found = roles_data.role(role)
    assert found is not None and out[0] == f"commands: {', '.join(found.commands)}"
    assert {ln.partition(":")[0] for ln in out[1:]} == {
        n for n, t in load_topics().items() if role in t.roles
    }
    assert ("wake-status" in {ln.partition(":")[0] for ln in out[1:]}) == (
        role == "site-manager"
    )  # the Site Manager's wakes only


def test_for_a_role_with_no_topic_and_for_an_unknown_role(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    mine = {n: t for n, t in load_topics().items() if "board-griller" not in t.roles}
    monkeypatch.setattr("chantier.commands.help.load_topics", lambda: mine)  # every role has one
    assert _run(capsys, "help", "--for", "board-griller")[:2] == (
        0,
        ["commands: summary, access, rules", "no topic for board-griller; help lists them all"],
    )
    monkeypatch.undo()
    code, _, err = _run(capsys, "help", "--for", "nobody")
    assert code == 1 and "no role nobody; roles: cr-driver" in err
    code, _, err = _run(capsys, "help", "--for", "router")  # a skill, not a role of roles.yaml
    assert code == 1 and f"no role router; roles: {', '.join(ROLES)}" in err


def test_help_lists_them_all(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = _run(capsys, "help")
    assert code == 0 and out[0].startswith(f"topics: {len(load_topics())};")
    assert len(out) == 1 + len(load_topics())


def test_a_shipped_topic_holds_its_three_keys_only() -> None:
    """No review mark on a topic, so the one CR-617 removed does not come back."""
    raw = json.loads((REFERENCES / "topics.json").read_text(encoding="utf-8"))["topics"]
    assert [n for n, t in raw.items() if set(t) != {"readings", "roles", "trigger"}] == []


@pytest.mark.parametrize("topic", ["lease", "wake-status"])
def test_help_prints_the_topic_whole_with_no_project(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, topic: str
) -> None:
    monkeypatch.chdir(tmp_path)
    code, out, err = _run(capsys, "help", topic)
    assert code == 0, err
    assert out[0].startswith(f"topic {topic}: ")
    page = (REFERENCES / "topics" / f"{topic}.md").read_text(encoding="utf-8")
    assert page.rstrip("\n") in "\n".join(out)


def test_factory_is_the_site_managers_topic_only() -> None:
    topics = load_topics()
    assert topics["factory"].roles == ["site-manager"]
    assert (REFERENCES / "topics" / "factory.md").is_file()


def test_help_stack_explains_a_stack_of_one(capsys: pytest.CaptureFixture[str]) -> None:
    """`help stack` says when a stack is rebuilt and how the one CR left asks, after the stack's
    other lines."""
    code, out, err = _run(capsys, "help", "stack")
    assert code == 0, err
    page = "\n".join(out)
    rebuild = page.index("- A stack is rebuilt")
    assert "only while two PRs or more remain" in page[rebuild:]
    alone = page.index("When one PR remains")
    assert page.index("The stack as it stands") < rebuild < alone < page.index("The other asks:")
    for token in ("`forge-stack rebuild`", "(HTTP 422)"):
        assert token in page[rebuild:alone]
    for token in (
        '`asks "ready-to-merge <cr>"` is refused',
        "`judge` prints `no ask:`",
        '`asks "stack-ready-to-merge <cr> <pr>"`',
        '`--outside-stack "O-<k>: <why>"`',
    ):
        assert token in page[alone:]


def test_help_stays_local() -> None:
    assert "help" in remote_wire.NEVER_REMOTE
    cmd, why = judge(SimpleNamespace(argv=["help", "lease"], env={}, project=None, stdin=None))
    assert cmd == "help" and why == "cli.run: help does not run through the server"


def test_help_prints_several_topics_in_order_each_whole_and_a_repeat_once(
    capsys: pytest.CaptureFixture[str],
) -> None:
    one = _run(capsys, "help", "lease")[1]
    two = _run(capsys, "help", "ci", "--host", "claude")[1]
    code, out, err = _run(capsys, "help", "lease", "ci", "lease", "--host", "claude")
    assert code == 0, err
    assert out == [*one, *two]
    assert [x for x in out if x.startswith("topic ")] == [one[0], two[0]]
    assert _run(capsys, "help", "lease", "lease")[1] == one


def test_help_accepts_and_ignores_batch_and_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    want = _run(capsys, "help", "lease")[1]
    code, out, err = _run(capsys, "help", "--batch", "batch-4", "lease")
    assert (code, out) == (0, want), err
    assert _run(capsys, "help", "lease", "--batch", "batch-4")[1] == want
    with pytest.raises(SystemExit) as done:
        main(["help", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert (
        done.value.code == 0
        and "accepted and ignored: help reads no batch" in text
        and "`--batch B`, ignored" in text
    )


def test_help_topics_lists_them_as_help_does(capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(capsys, "help", "topics") == _run(capsys, "help")


def test_the_cards_stay_within_their_totals() -> None:
    grown = []
    for folder, name, figure in (
        ("references/topics", "TOPICS_TOTAL", TOPICS_TOTAL),
        ("references", "REFERENCES_TOTAL", REFERENCES_TOTAL),
    ):
        size = sum(  # CRLF counted as LF: one figure for Linux, macOS and Windows
            len(p.read_bytes().replace(b"\r\n", b"\n"))
            for p in (SKILL / folder).rglob("*")
            if p.is_file()
        )
        if size > figure:
            grown.append(
                f"{folder}: {size:,} bytes, past its figure {figure:,}: set {name} to "
                f"{-(-size // 100) * 100:_} in test_help_topics.py in this PR, or remove as much "
                "text elsewhere"
            )
    assert not grown, "\n".join(grown)


AGENTS_LINES, AGENTS_BYTES = 500, 10_000


def test_agents_md_stays_short() -> None:
    """Every session of this project loads `AGENTS.md` whole, at each call (CR-650)."""
    raw = (SKILL.parents[1] / "AGENTS.md").read_bytes().replace(b"\r\n", b"\n")  # CRLF as LF
    lines = raw.count(b"\n") + (0 if raw.endswith(b"\n") else 1)
    assert lines <= AGENTS_LINES and len(raw) <= AGENTS_BYTES, (
        f"AGENTS.md is {lines} lines and {len(raw):,} bytes; the limits are {AGENTS_LINES} lines "
        f"and {AGENTS_BYTES:,} bytes. Move text to CONSTITUTION.md or to a guideline in "
        ".agents/guidelines/; never raise the limit."
    )


def test_rules_does_not_list_the_constitution() -> None:
    """`rules` lists the Markdown files `AGENTS.md` links, two levels deep (its own `linked`);
    `CONSTITUTION.md` is named as code, so it is not loaded at each start."""
    root = SKILL.parents[1]
    seen = [(root / "AGENTS.md").resolve()]
    linked(seen[0], root.resolve(), seen, 2)
    names = [p.name for p in seen]
    assert "CONTRIBUTING.md" in names, names
    assert "CONSTITUTION.md" not in names, names
    assert (root / "CONSTITUTION.md").is_file()


# The audit list as `pr-template.md` held it before CR-615 moved it to `pr-audit.md`.
_AUDIT = """
1. English, written for a reader outside the team.
2. No section missing that has something to say, and none empty or "None".
3. No internal reference or chantier role as the doer, outside Internal references.
4. With an `issue:` line: each ticket is there with the right closing verb.
5. Changes, Impacts and Deliverables match the diff: nothing claimed that is not done, nothing done left out; a structural change has a visual.
6. Blast radius has one grade, explained.
7. Autonomous decisions and Human decisions match the notes and `02-answers.md`: nothing dropped or invented.
8. Known gaps holds every unproven claim and every gap left on purpose.
9. Internal references is last, outside the fold.
Blocking: a false or unproven claim, a delivered change or a gap left out, a decision invented or dropped, a missing ticket, the Review box checked with no recorded pass. The rest is a fix you name, never blocking. With a project template or PR rules, check its sections as it asks.
"""  # noqa: E501


def test_the_pr_audit_list_has_its_own_file_beside_the_template() -> None:
    for name, parts in (
        ("pr-template.md", ("## Scope and precedence", "## The rules")),
        ("topics/pr-template-body.md", ("## The template", "```markdown")),
        ("topics/own-pr-template.md", ("## A customised version",)),
    ):
        page = (REFERENCES / name).read_text(encoding="utf-8")
        assert "## The audit" not in page, name
        for part in parts:
            assert part in page, part
    audit = (REFERENCES / "pr-audit.md").read_text(encoding="utf-8").splitlines()
    assert [ln for ln in _AUDIT.strip().splitlines() if ln not in audit] == []


def test_the_verifier_holds_the_look_of_an_image_itself() -> None:
    card = (REFERENCES / "verifier.md").read_text(encoding="utf-8")
    for phrase in (
        "login name and home folder path's last part, which can differ",
        "any form, inside a longer path too",
        "a scratch project under `work/scratch` is under it",
        "open it as an image",
        "capture again with made-up paths",
        "A PR image that fails: `NOT VERIFIED`, `verify.md` naming it",
    ):
        assert phrase in card, phrase
    for page in ("verifier.md", "topics/verifier-scratch.md", "topics/verifier-before-after.md"):
        text = (REFERENCES / page).read_text(encoding="utf-8")
        assert "pr-images" not in text and "pr-extras" not in text, page
    topics = load_topics()
    drivers = {"cr-driver", "stack-driver", "qa-driver", "release-driver"}
    assert drivers <= set(topics["pr-images"].roles)
    assert "verifier" not in topics["pr-images"].roles
    assert "verifier" not in topics["pr-extras"].roles


# Each rule of the two pages CR-614 moved into their cards, pinned in the card that now holds it.
MOVED_RULES = {
    "inspector.md": (
        "needs, per cell, a test or check in the diff running its real flow; none, or one on a "
        "record or configuration built by hand: `blocking`",
        "judge only what it touches and each item left open",
        "(`git range-diff <old base>..<old head> <new base>..<new head>` for a rebase or restack",
        "say in `minor` what you carried. A clean move starts no pass",
    ),
    "verifier.md": (
        "A full pass never judges the PR's description. Given it",
        "it does not render (line breaks, sections, fold, images that resolve; an empty section "
        "left out is no fault)",
        "it differs from the diff at the pushed head (a claimed change missing, a delivered one "
        "unmentioned)",
        "a checked box has no recorded proof, a `STALE` mark is left",
        "or the head moved past a proof",
        "an `**UNVERIFIED:**` claim, a pair `before-after.md` says was not captured, a failed "
        "claim accepted, not fixed",
        "a decision is invented or dropped, or an `issue:` line's ticket is missing",
        "the Review box is checked or says approved with no Driver's note of an approved pass at "
        "its SHA (`$CHANTIER log <cr>`: reviewed `head`, `committed as <sha>`, the move's head, "
        "`carried from <sha7>`)",
        "an image fails the look, or a project rule refuses the PR for the fault",
        "Any other fault leaves the verdict: an internal reference",
        'as `Wording: <section>: "<as posted>" -> "<replacement>"`',
        "reply one more line `Wording: <count>, in <file>`",
        "Given images only, check only those.",
        "A `NOT VERIFIED` description cancels an earlier `VERIFIED` at that head until a later "
        "pass says `VERIFIED`.",
    ),
}


def test_the_audit_and_description_pages_are_in_their_cards() -> None:
    topics = load_topics()
    for name in ("inspector-audit", "verifier-description", "verifier-review-box"):
        assert name not in topics and not (REFERENCES / "topics" / f"{name}.md").exists(), name
    for card, phrases in MOVED_RULES.items():
        text = (REFERENCES / card).read_text(encoding="utf-8")
        assert not [p for p in phrases if p not in text], card
    shell = (REFERENCES / "topics" / "worker-shell.md").read_text(encoding="utf-8")
    assert "Write `$CHANTIER` out" not in shell and "Write or Edit tool" not in shell
    for kept in ("`Set-Location`", "`gh --repo`", "`gate <cr> --stop`"):
        assert kept in shell, kept


def test_a_driver_attaching_an_image_is_sent_to_pr_images() -> None:
    # A Driver's card sends "an image to attach" to `pr-extras`, whose attach bullet names the look.
    for card in ("cr-driver.md", "stack-driver.md", "release-driver.md"):
        text = (REFERENCES / card).read_text(encoding="utf-8")
        assert "`pr-extras` (a prototype above 1 MB, an image to attach)" in text, card
    page = (REFERENCES / "topics" / "pr-extras.md").read_text(encoding="utf-8")
    attach = "or attach to the PR (the two cases below included)"
    assert f"{attach} passes the look first (`help pr-images`)" in page
    drivers = {"cr-driver", "stack-driver", "release-driver"}
    assert drivers <= set(load_topics()["pr-images"].roles)


def test_an_isolated_griller_grills_and_only_a_live_seat_stops_it() -> None:
    card = (REFERENCES / "griller-skill.md").read_text(encoding="utf-8")
    topic = (REFERENCES / "topics" / "griller-offline.md").read_text(encoding="utf-8")
    (waits,) = [ln for ln in card.splitlines() if "record nothing" in ln]
    assert "if the seat names a live session" in waits and "wait for that Site Manager" in waits
    assert "ask the user once" in waits
    assert "`--unpublished`" in card and "`help griller-offline`" in card
    for text in (card, topic):  # `sync now` is only ever denied
        assert text.count("sync now") == len(
            re.findall(r"[Rr]un no `(?:\$CHANTIER )?sync now", text)
        )
    for name in ("planning-sync", "board"):
        page = (REFERENCES / "topics" / f"{name}.md").read_text(encoding="utf-8")
        assert "`--unpublished`" in page and "`help griller-offline`" in page, name
        assert "records nothing" not in page, name
    assert "griller" in load_topics()["griller-offline"].roles


def test_a_worker_reads_no_driver_or_steering_shell_line() -> None:
    topics = load_topics()
    kinds = {r.name: r.kind for r in roles_data.load_roles()}
    workers = {n for n, k in kinds.items() if k in ("worker", "critic", "review-step")}
    assert not workers & set(topics["session-shell"].roles)
    page = (REFERENCES / "topics" / "worker-shell.md").read_text(encoding="utf-8")
    for driver_line in ("CHANTIER_ROOT", "--body-file", "pending", "user's"):
        assert driver_line not in page, driver_line
