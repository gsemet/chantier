"""`help`: the topic index (`references/topics.json`) resolves on both hosts, every topic file has a
topic, every topic a CLI line names exists, and the command prints what it says. The shipped
files are read at the head under test; the prepared files cover only what none of them can hold."""

from __future__ import annotations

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
from chantier.core import remote_wire
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE

REFERENCES = SKILL / "references"
SRC = Path(chantier.__file__).resolve().parent
ROLES = list(roles_data.names())  # the roles `help --for` takes, from roles.yaml
# The guard of CR-577 (help-cut-Q5, Q8): each topic's printed size in bytes (`help <topic> --host
# claude`, LF), at most this figure; a topic that grows changes its figure in the same PR.
_FIGURES = """
session-shell=2956 worker-shell=1508 verifier-scratch=2786
verifier-delta-matrix=1623 verifier-before-after=1850
spec-writer-extras=1655 lease=3283 refused-push=3283 refused-push-answer=1241 restart=1319
steering-messages=1551 trouble-worker=2867 trouble-remote=1752 trouble-gate=1634
trouble-git=1045 ci=4988 ci-no-check=1190 ci-beside-gate=2240 conflicts=5073
conflicts-early-push=1052 conflicts-local-gate=1479 handback-other=5180 handback-refused=1515
handback-gate-draft=1691 pr-extras=1723 pr-images=2028 retake=7412
retake-stack=2183 retake-notes=2697 cr-path=10860 commits=569 stack-restack=3920
stack-make=3427 stack-joins=2020
stack-changes=3212 stack-hold=2378 release-notes=2156 release-ship=3069 release-merged=2956
release-end=1278 qa-results=1118 stack-record=1598 stack-gate=1583 merge=1668
take-back=1647 main-checkout=3257 sync=7222 merge-under-grant=2865 long-gate=2864
local-gate=1580 orders=1368 drop=1235 cleanup=1679 chain=2821 escalation=1331 lost-driver=7283
lost-restart=1774 lost-context=1465 lost-outside=1612 hold=1658 park=1879 mode-switch=2462
conflict-check=1619 release-take=2154 release-tag=2089 retro=4629 retro-critic=2618 wakes=3836
handover=1111 writer-off=530 stack=2616 stack-grows=4030 stack-deliver=1128 stack-drop=2525
stack-checks=1793 stack-merge=1636 refused-answer=1135 refused-rebase=2171
refused-push-judgement=2410 refused-push-route=2561 stack-asks=2201 stack-ends=925
wakes-forge=2205 refused-push-run=1310 refused-push-gate=1344 retro-critic-write=742
stack-takes=1121 lost-silent=1241 stack-outside=1284 refused-rebase-run=994 release-stale=1132
long-gate-waiver=1564 merge-github=801 park-back=934 grill-series=1632 grill-options=1625
grill-backlog=2524 grill-restate=1310 grill-specify=1953 grill-critic=1596
grill-critic-steps=1691 where-cr-goes=1837 grill-surface=1204 grill-outside-pr=1550
ticket-summary=2736 ticket-summary-post=1460 session-start=1327 session-start-surface=1397
seat=2756 first-turn=2249 reload=1189 titles=1647 writer=1669 griller-offline=1510
griller-worktree=1350 board=1852
board-restart=1897 watcher=2295 watcher-lines=2117 watcher-events=2555 watcher-board=1334
watcher-pull=1014 remote-login=1158 allow-rules=1546 allow-rules-more=1965
forge-permissions=2726 forge-permissions-say=974 config=3446 project-rules=2332
refusals-to-say=2452 refusals-to-say-more=1714 delivery-time=2508 trials=1848 batch-plan=1609
batch-plan-show=2296 batch-plan-mode=4444 batch-plan-cut=2358 foreman-start=3145
steering-reports=2388 wake-status=2011 refused-push-chief=2205 refused-push-chief-more=1577
refused-rebase-chief=1403 ask-lines=1475 order-verbs=3127 order-drop=2257 chain-conflict=1292
rounds-exception=1043 driver-question=1498 merge-words=2350 merge-gaps=2963 merge-recorded=1611
merge-series-stack=3252 merge-stack-ready=4068 stack-changes-chief=2411 batch-pause=1637
retro-route=2517 retro-route-chantier=1994 batch-close=2438 batch-close-stopped=2116
recovery=1592 direct-mode=7456 direct-mode-switch=5805 direct-mode-epoch=1113
direct-mode-accept=2250 release-chief=4121 release-chief-approve=1934 release-chief-auto=2380
release-chief-after=2392 seat-handover=1526 demo=1493 host-allow-broad=1534 host-allow-add=1511
host-allow-add-lines=1681 host-refused=1342 host-compact=1438 host-sessions=1560
host-remote=1561 host-subagent-signs=1503 host-auto-fix=1679 host-turn-end=1867
host-driver-silence=1428 host-heartbeat=1481 init-checks=1646 init-tools=1619
release-evidence=1848 status-notes=2946 no-pr-handback=1663 no-pr-accept=2755 stack-final=2156
issues=3112 factory=5137 pr-template=5133 pr-audit=1247
"""
TOPIC_BYTES = {n: int(b) for n, _, b in (w.partition("=") for w in _FIGURES.split())}
# The topics CR-577 cut that are still pages, printed at 58942c0.
CUT_FROM = {"session-shell": 3_190, "pr-extras": 3_964}
# The seven pages of a CR Driver's path that `cr-path` and `commits` replaced (CR-616).
ONE_PAGE = ["cr-workers", "cr-rounds", "cr-review-step", "cr-ship", "cr-handback"]
ONE_PAGE += ["closing", "cr-prompt"]
PATH_CEILING = 10_900  # `help cr-path` printed; the spec's 7,000 awaits the user's answer (CR-616)
# One phrase for each rule those pages held that no command or card says: (page, phrase).
PATH_RULES = [
    ("cr-path", "`log <cr>` say where the CR stands"),
    ("cr-path", "before each Coder only"),
    ("cr-path", "`blocked rounds: <what is still wrong>`; budget spent"),
    ("cr-path", "start the worker with the agent, model and effort of its `=== start` block"),
    ("cr-path", "(and `take`'s archive path), nothing else"),
    ("cr-path", "then you write or update `pr-body.md`"),
    (
        "cr-path",
        "the rebase, the checks before the first push, the long gate (`gate <cr> <name> "
        "--lease <n>`; a failure is a round), push, the PR",
    ),
    ("cr-path", "one command per call"),
    ("cr-path", "passed unchanged, follow-ups too"),
    ("cr-path", "worktree add -b <branch> <path> <base>"),
    ("cr-path", "a stack or QA driver records none"),
    ("cr-path", "`note <cr> --draft <path>`"),
    ("cr-path", "work/scratch/artifacts-<run id>/"),
    ("cr-path", "`verdict` exactly `APPROVE` or `FIX-REQUIRED`"),
    ("cr-path", "the whole matrix in every Inspector prompt"),
    ("cr-path", "marks `open` or leaves unmarked"),
    ("cr-path", "scratch-folder rule"),
    ("cr-path", "start a new `inspector` in the same round"),
    ("cr-path", "`r<n> body re-inspection approved at <head>`"),
    ("cr-path", "`at <head7> (carried from <sha7>)`"),
    ("cr-path", "`git rebase --abort` is allowed"),
    ("cr-path", "your prompt is all it knows"),
    ("cr-path", "Read <skill>/references/review-step.md;"),
    ("cr-path", "No `writes:` line"),
    ("cr-path", "committed as <sha>"),
    ("commits", "never a rewrite for a message alone"),
    ("cr-path", "`phase <cr> verifier matrix probe --hold --lease <n>`"),
    ("cr-path", "a `chain base:` it prints replaces"),
    ("cr-path", "`gate <cr> <name> --lease <n>`"),
    ("cr-path", "`before first push at <sha7>: <command>: pass`"),
    ("cr-path", "Before each post, read `pr-body.md` once"),
    ("cr-path", "a change of base or draft state on the forge is followed by `ship`"),
    ("cr-path", "the previous `verify.md` after the first"),
    ("cr-path", "a fresh Driver resumes at the first step with no note"),
    ("cr-path", "`closing: description pass VERIFIED at <sha7>`"),
    ("cr-path", "`closing: VERIFIED at <sha7>; PR <link>"),
    ("cr-path", "`context: closing: <last step done>; next: <what is left>`"),
    ("cr-path", "runs it again before the PR turns ready"),
    ("cr-path", "with no new `ship`, gate or `verifier`"),
    (
        "cr-path",
        "replaces the long gate check only, never the head, clean, pushed and verdict checks",
    ),
    ("cr-path", "draft on <base>: waits for <what>"),
    ("cr-path", "none added, none missing"),
]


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
            form = reading[host] if isinstance(reading, dict) else reading
            file, _, heading = form.partition("#")
            body = (
                section(REFERENCES / file, heading)
                if heading
                else (REFERENCES / file).read_text("utf-8")
            )
            assert body.strip(), (t.name, form)
        assert t.review_by is None or re.fullmatch(r"\d+\.\d+\.\d+", t.review_by), t.name


@pytest.mark.parametrize("role", ["cr-driver", "stack-driver", "foreman", "chief-of-staff"])
def test_for_lists_only_that_roles_topics(capsys: pytest.CaptureFixture[str], role: str) -> None:
    code, out, _ = _run(capsys, "help", "--for", role)
    assert code == 0
    found = roles_data.role(role)
    assert found is not None and out[0] == f"commands: {', '.join(found.commands)}"
    assert {ln.partition(":")[0] for ln in out[1:]} == {
        n for n, t in load_topics().items() if role in t.roles
    }
    assert ("wake-status" in {ln.partition(":")[0] for ln in out[1:]}) == (
        role == "chief-of-staff"
    )  # the Chief of Staff's wakes only


def test_for_a_role_with_no_topic_and_for_an_unknown_role(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert _run(capsys, "help", "--for", "board-griller")[:2] == (
        0,
        ["commands: summary, access, rules", "no topic for board-griller; help lists them all"],
    )
    code, _, err = _run(capsys, "help", "--for", "nobody")
    assert code == 1 and "no role nobody; roles: cr-driver" in err
    code, _, err = _run(capsys, "help", "--for", "router")  # a skill, not a role of roles.yaml
    assert code == 1 and f"no role router; roles: {', '.join(ROLES)}" in err


def test_help_lists_them_all(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = _run(capsys, "help")
    assert code == 0 and out[0].startswith(f"topics: {len(load_topics())};")
    assert len(out) == 1 + len(load_topics())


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


def test_factory_is_the_chief_of_staffs_topic_only() -> None:
    topics = load_topics()
    assert topics["factory"].roles == ["chief-of-staff"]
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


def test_help_refuses_a_near_name_and_a_topic_with_for(capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = _run(capsys, "help", "leas")
    assert code == EXIT_PRECONDITION and "no topic leas (did you mean lease" in err
    assert "help lists them all" in err
    code, _, err = _run(capsys, "help", "lease", "--for", "cr-driver")
    assert code == EXIT_USAGE and "help takes topics or --for, not both" in err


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


def test_one_unknown_topic_refuses_the_whole_call_naming_each(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, out, err = _run(capsys, "help", "lease", "nope", "leese")
    assert code == EXIT_PRECONDITION and out == []
    assert "no topics nope, leese (did you mean lease?); nothing printed" in err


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


def test_every_topic_stays_within_its_figure(capsys: pytest.CaptureFixture[str]) -> None:
    topics = load_topics()
    assert set(TOPIC_BYTES) == set(topics)
    grown = {}
    for name in topics:
        code, out, err = _run(capsys, "help", name, "--host", "claude")
        size = len(("\n".join(out) + "\n").encode("utf-8"))
        assert code == 0, err
        if size > TOPIC_BYTES[name]:
            grown[name] = size
    assert not grown, f"topics past their figure (set it in this PR): {grown}"
    assert all(TOPIC_BYTES[n] < was for n, was in CUT_FROM.items()), CUT_FROM
    assert TOPIC_BYTES["worker-shell"] < CUT_FROM["session-shell"]  # a worker's half of it
    assert "verifier-review-box" not in topics


def test_the_driver_path_page_keeps_each_rule() -> None:
    pages = {
        n: (REFERENCES / "topics" / f"{n}.md").read_text(encoding="utf-8") for n, _ in PATH_RULES
    }
    assert [(n, words) for n, words in PATH_RULES if words not in pages[n]] == []
    readings = load_topics()["cr-path"].readings
    assert readings == ["topics/cr-path.md", "topics/commits.md"]


def test_the_driver_path_is_one_page_under_its_ceiling() -> None:
    topics = load_topics()
    for name in ONE_PAGE:
        assert name not in topics, name
        assert not (REFERENCES / "topics" / f"{name}.md").exists(), name
    assert TOPIC_BYTES["cr-path"] < PATH_CEILING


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
    template = (REFERENCES / "pr-template.md").read_text(encoding="utf-8")
    assert "## The audit" not in template
    for part in (
        "## Scope and precedence",
        "## The rules",
        "## The template",
        "```markdown",
        "## A customised version",
    ):
        assert part in template, part
    audit = (REFERENCES / "pr-audit.md").read_text(encoding="utf-8").splitlines()
    assert [ln for ln in _AUDIT.strip().splitlines() if ln not in audit] == []


def test_the_verifier_holds_the_look_of_an_image_itself() -> None:
    card = (REFERENCES / "verifier.md").read_text(encoding="utf-8")
    for phrase in (
        "both the login name and the home folder path's last part, which can differ",
        "any form, inside a longer path too",
        "a scratch project under `work/scratch` is under it",
        "open it as an image",
        "capture again with made-up paths, keeping none meanwhile",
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
        "on a CR's round, read `<work folder>/pr-body.md` (your facts' `work:` line) with the diff",
        "against the project's PR template and rules, else the audit list "
        "(`$CHANTIER help pr-audit`)",
        "for a grilled CR, `02-answers.md` (the work folder's parent) for Human decisions",
        "A missing file is `blocking`",
        "`blocking` only as the list's \"Blocking:\" line (or the project's rule) says, "
        "any other is `minor`: `pr-body.md: <section>: <fault>; <words to change>`",
        "needs, per cell, a test or check in the diff running its real flow; none, or one on a "
        "record or configuration built by hand: `blocking`",
        "judge only what it changed in the CR's patch (`git range-diff",
        "for a rebase or restack, the diff for a resolved conflict); say in `minor`",
    ),
    "verifier.md": (
        "is a claim too, as posted on the forge. `NOT VERIFIED` when:",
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
        "Given only the description, check only it.",
        "A `NOT VERIFIED` description cancels an earlier `VERIFIED` at that head until a later "
        "pass says `VERIFIED`.",
    ),
}


def test_the_audit_and_description_pages_are_in_their_cards() -> None:
    topics = load_topics()
    for name in ("inspector-audit", "verifier-description"):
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
    assert "if the seat names a live session" in waits and "wait for that Chief of Staff" in waits
    assert "ask the user once" in waits
    assert "`--unpublished`" in card and "`help griller-offline`" in card
    for text in (card, topic):  # `sync now` is only ever denied
        assert text.count("sync now") == len(
            re.findall(r"[Rr]un no `(?:\$CHANTIER )?sync now", text)
        )
    for name in ("writer", "board"):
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
