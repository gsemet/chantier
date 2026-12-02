"""`help`: the topic index (`references/topics.json`) resolves on both hosts, every topic file has a
topic, every topic a CLI line names exists, and the command prints what it says. The shipped
files are read at the head under test; the prepared files cover only what none of them can hold."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import PLUGIN_ROOT, SKILL

import chantier
from chantier import roles_data
from chantier.board.cli_run import judge
from chantier.cli import main
from chantier.commands.help import load_topics, section
from chantier.core import remote_wire
from chantier.core.errors import ChantierError

REFERENCES = SKILL / "references"
SRC = Path(chantier.__file__).resolve().parent
MIN_POINTERS = 360  # 413 before CR-516, 361 after CR-517's 31 pages; the cards' own, none dead
MIN_NAMED = 19  # 5 lease refusals, 2 push, 2 restack, 1 handed back, 9 watcher lines, as written
ROLES = list(roles_data.names())  # the roles `help --for` takes, from roles.yaml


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


def test_every_topic_file_has_a_topic() -> None:
    read = {
        r.partition("#")[0]
        for t in load_topics().values()
        for reading in t.readings
        for r in ([*reading.values()] if isinstance(reading, dict) else [reading])
    }
    files = {f"topics/{p.name}" for p in (REFERENCES / "topics").iterdir()}
    assert files and files <= read, sorted(files - read)


def test_no_topic_page_is_cut_in_parts() -> None:
    """One theme, one file: no `-pN` page and no `(part k of n)` heading (CR-519)."""
    parts = sorted(
        p.relative_to(REFERENCES).as_posix()
        for p in REFERENCES.rglob("*.md")
        if re.search(r"-p\d+\.md$", p.name)
    )
    marker = re.compile(r"^# .* \(part \d+ of \d+\)$")
    marked = [
        f"{p.relative_to(REFERENCES).as_posix()}:{n}: {line}"
        for p in sorted(REFERENCES.rglob("*.md"))
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if marker.match(line)
    ]
    assert not parts and not marked, [*parts, *marked]


def test_every_topic_a_line_names_exists() -> None:
    names = [
        m
        for path in SRC.rglob("*.py")
        for m in re.findall(r"`help ([a-z][a-z0-9-]*)`", path.read_text(encoding="utf-8"))
    ]
    assert len(names) >= MIN_NAMED, len(names)
    assert set(names) <= set(load_topics()), sorted(set(names) - set(load_topics()))


def _key(reading: Any) -> str:
    return json.dumps(reading, sort_keys=True) if isinstance(reading, dict) else str(reading)


def _covered(topics: dict[str, set[str]]) -> dict[str, list[str]]:
    """Each topic that adds no text, with the topics that print all its readings: those whose
    readings are a strict subset of its own."""
    out = {}
    for name, own in topics.items():
        under = [n for n, r in topics.items() if n != name and r < own]
        if under and own <= set().union(*(topics[n] for n in under)):
            out[name] = under
    return out


def test_every_topic_holds_a_text_of_its_own() -> None:
    # a host map reading counts as one reading
    topics = {n: {_key(r) for r in t.readings} for n, t in load_topics().items()}
    assert _covered(topics) == {}


def test_a_topic_that_only_prints_other_topics_pages_is_named_with_them() -> None:
    topics = {"all": {"a", "b", "c"}, "ab": {"a", "b"}, "c": {"c"}, "cd": {"c", "d"}, "d": {"d"}}
    assert _covered(topics) == {"all": ["ab", "c"], "cd": ["c", "d"]}


# A pointer is `help <name>` or `$CHANTIER help <name>` inside backticks, and the backticked
# names of a comma list that follows it (`help a`, `b`, `c`): prose such as "I can help refine"
# is no pointer.
POINTER = re.compile(r"(?:`|\$CHANTIER )help +([a-z][a-z0-9-]*)`?((?:, `[a-z][a-z0-9-]*`)*)")
# A card's "Rare cases:" list after `$CHANTIER help <topic>`: each topic backticked, its case in
# parentheses, whose own backticks name no topic: `a` (when); `b` (when, `x`).
RARE = re.compile(r"`\$CHANTIER help <topic>`:(.*)")


def _pointers(text: str) -> list[tuple[int, str]]:
    found = []
    for m in POINTER.finditer(text):
        found.append((text.count("\n", 0, m.start(1)) + 1, m.group(1)))
        for more in re.finditer(r"`([a-z][a-z0-9-]*)`", m.group(2)):
            found.append((text.count("\n", 0, m.start(2) + more.start()) + 1, more.group(1)))
    for m in RARE.finditer(text):
        rest = m.group(1)
        while (inner := re.sub(r"\([^()]*\)", " ", rest)) != rest:
            rest = inner
        line = text.count("\n", 0, m.start()) + 1
        found += [(line, name) for name in re.findall(r"`([a-z][a-z0-9-]*)`", rest)]
    return found


def _dead_pointers(files: dict[str, str], topics: set[str]) -> list[str]:
    return [
        f"{name}:{line}: help {topic}"
        for name, text in files.items()
        for line, topic in _pointers(text)
        if topic not in topics
    ]


def test_every_help_pointer_of_the_cards_names_a_topic() -> None:
    paths = [*REFERENCES.rglob("*.md"), *PLUGIN_ROOT.glob("skills/*/SKILL.md")]
    files = {p.relative_to(PLUGIN_ROOT).as_posix(): p.read_text(encoding="utf-8") for p in paths}
    assert sum(len(_pointers(t)) for t in files.values()) >= MIN_POINTERS
    assert _dead_pointers(files, set(load_topics())) == []


def test_a_help_pointer_to_a_name_no_topic_has_is_found_with_its_file_and_line() -> None:
    files = {
        "a.md": "I can help refine this.\nSee `help lease`, `ready-asks`.\n",
        "b.md": "x\n\ny `$CHANTIER help ready-asks` and `help lease`.\n",
        "c.md": "\nRare cases: `$CHANTIER help <topic>`: `lease` (a `take`, `x (y)`); `gone` (z)\n",
    }
    assert _dead_pointers(files, {"lease"}) == [
        "a.md:2: help ready-asks",
        "b.md:3: help ready-asks",
        "c.md:2: help gone",
    ]


SCRATCH_TEXT = (REFERENCES / "topics" / "verifier-scratch.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("term", "source", "where"),
    [
        ("server.stop", "board/api/protocol.py", '"server.stop":'),
        ("--stop-idle", "declare/serve.py", '"--stop-idle"'),
        ("X-Chantier-Board-Key", "board/key.py", 'HEADER = "x-chantier-board-key"'),
    ],
)
def test_the_verifiers_board_stop_names_what_the_code_reads(
    term: str, source: str, where: str
) -> None:
    assert term in SCRATCH_TEXT
    assert where in (SRC / source).read_text(encoding="utf-8")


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
    assert code == 1 and "no topic leas; did you mean help lease" in err
    assert "help lists them all" in err
    code, _, err = _run(capsys, "help", "lease", "--for", "cr-driver")
    assert code == 1 and "help takes a topic or --for, not both" in err


def test_help_stays_local() -> None:
    assert "help" in remote_wire.NEVER_REMOTE
    cmd, why = judge(SimpleNamespace(argv=["help", "lease"], env={}, project=None, stdin=None))
    assert cmd == "help" and why == "cli.run: help does not run through the server"


# A wait's page per host: T3 Code's own words, and the words of today's page on the others.
WAIT_PAGES = {
    "ci": ("bounded poll", ("background shell", "wake you")),
    "ci-beside-gate": ("one after the other", ("in its own background shell", "wakes you")),
    "stack-gate": ("shell tool's longest timeout", ("at each wake",)),
    "stack-make": ("shell tool's longest timeout", ("at each wake",)),
    "trouble-gate": ("is not woken", ("When its end wakes you",)),
}
NO_WAKE = ("wakes you", "end your turn", "end the turn", "in its own background shell")


@pytest.mark.parametrize("host", ["claude", "copilot", "t3code"])
@pytest.mark.parametrize("topic", list(WAIT_PAGES))
def test_a_wait_page_says_the_hosts_own_wait(
    capsys: pytest.CaptureFixture[str], topic: str, host: str
) -> None:
    code, out, err = _run(capsys, "help", topic, "--host", host)
    assert code == 0, err
    text, (t3, today) = "\n".join(out), WAIT_PAGES[topic]
    if host == "t3code":
        assert t3 in text and not [w for w in NO_WAKE if w in text], topic
        assert topic != "ci" or "by its id" in text, topic
    else:
        assert t3 not in text and all(w in text for w in today), topic


SHARED_WAIT_LINES = ("cr-driver.md", "stack-driver.md", "release-driver.md")


@pytest.mark.parametrize(
    "card", [*SHARED_WAIT_LINES, "topics/session-shell.md", "topics/conflicts-early-push.md"]
)
def test_no_shared_card_says_a_commands_end_wakes_you(card: str) -> None:
    text = (REFERENCES / card).read_text(encoding="utf-8")
    said = ("the end of the command wakes you", "in its own background shell")
    assert not [w for w in said if w in text], card
    if card in SHARED_WAIT_LINES:
        assert "`help ci`" in text and "host end-turn-background" in text, card


def _topics_file(tmp_path: Path, reading: Any, **more: Any) -> Path:
    (tmp_path / "a.md").write_text("# A\n\n## One\n\ntext\n\n## Two\n\nmore\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("# B\n\nother\n", encoding="utf-8")
    topic = {"readings": [reading], "roles": ["foreman"], "trigger": "when", **more}
    path = tmp_path / "topics.json"
    path.write_text(json.dumps({"version": 1, "topics": {"t": topic}}), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("reading", "more", "problem"),
    [
        ("@driver:session", {}, "@action form is not allowed"),
        ("a.md#Three", {}, "no level-2 heading"),
        ("a.md#One", {"review_by": "next"}, "review_by"),
    ],
    ids=["prepared @action", "prepared missing heading", "prepared bad review_by"],
)
def test_prepared_topics_are_refused(
    tmp_path: Path, reading: Any, more: dict[str, Any], problem: str
) -> None:
    with pytest.raises(ChantierError, match=problem):
        load_topics(_topics_file(tmp_path, reading, **more))


def test_prepared_host_map_reading_is_resolved_per_host(tmp_path: Path) -> None:
    path = _topics_file(
        tmp_path, {"claude": "a.md#One", "copilot": "b.md", "t3code": "b.md"}, review_by="0.16.0"
    )
    assert load_topics(path)["t"].review_by == "0.16.0"
    from chantier.commands import help as help_command  # noqa: PLC0415

    topic = load_topics(path)["t"]
    claude = help_command._print_topic(topic, "claude", tmp_path)
    copilot = help_command._print_topic(topic, "copilot", tmp_path)
    t3code = help_command._print_topic(topic, "t3code", tmp_path)
    assert claude[1] == "--- references/a.md#One ---" and "text" in claude
    assert copilot[1] == "--- references/b.md ---" and "other" in copilot
    assert t3code[1] == "--- references/b.md ---" and "other" in t3code


def _entry_points(where: str) -> str:
    """The board's entry points as shipped: the `first-turn` topic's last reading's last line, or
    the router's role question (`SKILL.md`'s first bullet)."""
    if where == "first-turn":
        reading = load_topics()["first-turn"].readings[-1]
        assert isinstance(reading, str)
        return (REFERENCES / reading).read_text("utf-8").strip().splitlines()[-1]
    text = (SKILL / "SKILL.md").read_text("utf-8")
    return next(line for line in text.splitlines() if line.startswith("- With **no live Chief"))


@pytest.mark.parametrize("where", ["first-turn", "router"])
def test_the_welcome_ends_with_the_boards_entry_points_and_no_key(where: str) -> None:
    text = _entry_points(where)
    for command in ("`/chantier-board`", "`chantier live`", "`chantier webui`"):
        assert command in text, (where, command)
    # The pane's host is named by the id `$CHANTIER host` prints (the row's "host"), never the
    # row file's stem.
    host_id = json.loads((REFERENCES / "hosts" / "claude-code.json").read_text("utf-8"))["host"]
    assert f"`{host_id}`" in text and "`claude-code`" not in text, where
    assert "?k=" not in text and not re.search(r"https?://\S*[?&]k(ey)?=", text), where
    assert not re.search(r"(?<!not )(?<!never )\brun (`\$CHANTIER |`chantier |`)?webui", text), (
        where
    )


_PANE_ON_LOAD = re.compile(
    r"(load\w*|skill|charg\w*)\b[^.\n]{0,60}\b(opens?|ouvre)\b[^.\n]{0,20}\b(pane|volet)\b"
    r"|\b(pane|volet)\b[^.\n]{0,40}\b(opens?|opened|ouvert)\b[^.\n]{0,30}\b(load|charg)",
    re.IGNORECASE,
)


@pytest.mark.parametrize("folder", ["skills", "agents", "com.github.copilot/agents"])
def test_no_shipped_text_says_a_skill_load_opens_the_pane(folder: str) -> None:
    found = [
        f"{p.relative_to(PLUGIN_ROOT)}:{n}"
        for ext in ("*.md", "*.js")
        for p in sorted((PLUGIN_ROOT / folder).rglob(ext))
        for n, line in enumerate(p.read_text("utf-8").splitlines(), 1)
        if _PANE_ON_LOAD.search(line) and "opens nothing" not in line
    ]
    assert not found, found
