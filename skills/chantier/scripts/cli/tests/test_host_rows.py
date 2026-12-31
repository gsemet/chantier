"""The host rows (`references/hosts/*.json`) and `chantier host`: the data's shape, that no row
carries history, that each capability has its story in `docs/proofs/`, and the command's
answers on prepared states, in-process."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from batch_helpers import host, open_batch, record, write_record
from conftest import PLUGIN_ROOT, SKILL, Chantier

from chantier import host_rows
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.host_rows import FILES, UNTESTED, HostRow, HostWay, load_rows, row_lines
from chantier.playbook.models import MODELS, WORKER_EFFORT
from chantier.plugin_files import HOSTS, plugin_roles

CARDS = {"claude": "claude-code", "copilot": "copilot", "t3code": "t3code"}
EXTRA_ROLES = {
    "chief-of-staff",
    "site-manager",
    "foreman",
    "griller",
    "issue-griller",
    "researcher",
}
HISTORY = re.compile(
    r"\d{4}-\d{2}-\d{2}|batch-\d+|CR-\d+|PR \d+|#\d+"
    r"|\b(proved|unproved|documented|untested|trial)\b",
    re.I,
)
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MIN_MEANS, MAX_MEANS, MAX_LINE = 2, 4, 160
MIN_WAY_MEANS = 1
KNOWN = 61


def _raw(host_name: str) -> dict[str, object]:
    path = SKILL / "references" / "hosts" / FILES[host_name]
    data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return data


@pytest.mark.parametrize("name", HOSTS)
def test_every_row_has_means_and_a_one_word_mark(name: str) -> None:
    rows = load_rows(name)
    assert _raw(name)["host"] == name
    assert [r.capability for r in rows] == [r.capability for r in load_rows("claude")]
    assert len(rows) == KNOWN
    assert len({r.capability for r in rows}) == len(rows)
    valid = set(plugin_roles(name)) | EXTRA_ROLES
    for r in rows:
        assert KEBAB.match(r.capability), r.capability
        assert r.name, r.capability
        assert r.roles and set(r.roles) <= valid, (r.capability, r.roles)
        assert MIN_MEANS <= len(r.means) <= MAX_MEANS, r.capability
        assert all(m and len(m) <= MAX_LINE for m in r.means), r.capability
        assert r.mark in ("proved", "untested"), r.capability


def test_the_models_rows_list_what_the_host_offers_and_the_skills_rows_name_configure() -> None:
    """What `/chantier:configure` recommends from rests on data (CR-540)."""
    means = {name: {r.capability: " ".join(r.means) for r in load_rows(name)} for name in HOSTS}
    assert all(m.id in means["claude"]["models"] for m in MODELS["claude"])
    (named,) = re.findall(r"`(skills/[^`]*copilot-models\.json)`", means["copilot"]["models"])
    assert (PLUGIN_ROOT / named).is_file()
    assert all("configure" in means[name]["skills"] for name in HOSTS)
    assert all("seven" in means[name]["skills"] for name in ("copilot", "t3code"))
    assert {r.mark for r in load_rows("t3code") if r.capability == "skills"} == {"untested"}


def test_every_copilot_row_is_untested() -> None:
    assert {r.mark for r in load_rows("copilot")} == {"untested"}


@pytest.mark.parametrize("name", HOSTS)
def test_means_carry_no_history(name: str) -> None:
    found = [
        (r.capability, line, m.group(0))
        for r in load_rows(name)
        for line in (*r.means, *(m for w in r.ways for m in w.means))
        if (m := HISTORY.search(line))
    ]
    assert not found, found


@pytest.mark.parametrize("name", HOSTS)
def test_every_way_has_a_tool_its_means_and_a_mark(name: str) -> None:
    for r in load_rows(name):
        for w in r.ways:
            at = (r.capability, w.tool)
            assert w.tool, r.capability
            assert MIN_WAY_MEANS <= len(w.means) <= MAX_MEANS, at
            assert all(m and len(m) <= MAX_LINE for m in w.means), at
            assert w.mark in ("proved", "untested"), at


@pytest.mark.parametrize("name", HOSTS)
def test_every_untested_row_prints_the_sentence(name: str) -> None:
    for r in load_rows(name):
        lines = row_lines(r)
        assert lines[0] == f"{r.capability}: {r.name} ({r.mark})"
        own = [f"  {m}" for m in r.means] + ([] if r.mark == "proved" else [f"  {UNTESTED}"])
        assert lines[1 : 1 + len(own)] == own, r.capability
        assert (len(lines) == 1 + len(own)) == (not r.ways), r.capability


def test_a_row_prints_each_way_after_its_own_means() -> None:
    ways = (
        HostWay("Tool", ("do",), "proved"),
        HostWay("a background command", ("run", "read"), "untested"),
    )
    row = HostRow("cap", "Name", ("foreman",), ("one", "two"), "untested", ways)
    assert row_lines(row) == [
        "cap: Name (untested)",
        "  one",
        "  two",
        f"  {UNTESTED}",
        "  way: Tool (proved)",
        "    do",
        "  way: a background command (untested)",
        "    run",
        "    read",
        f"    {UNTESTED}",
    ]


GOOD_WAY = {"tool": "Tool", "means": ["do"], "mark": "untested"}


@pytest.mark.parametrize(
    ("ways", "said"),
    [
        ([GOOD_WAY, {"tool": "x", "mark": "untested"}], ", way 2 is not readable: "),
        ([{**GOOD_WAY, "mark": "tried"}], ", way 1 has mark `tried`: one of proved, untested"),
        (None, ": `ways` is not a list"),
    ],
)
def test_a_bad_way_is_refused_with_its_file_row_and_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ways: object, said: str
) -> None:
    row = {"capability": "cap", "name": "Name", "roles": ["foreman"], "means": ["one", "two"]}
    data = {"host": "t3code", "rows": [{**row, "mark": "untested", "ways": ways}]}
    folder = tmp_path / "references" / "hosts"
    folder.mkdir(parents=True)
    (folder / FILES["t3code"]).write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(host_rows, "skill_dir", lambda: tmp_path)
    with pytest.raises(ChantierError) as refused:
        load_rows("t3code")
    assert refused.value.code == EXIT_PRECONDITION
    assert str(refused.value).startswith(f"host rows: t3code.json: row 1 (`cap`){said}")


def _watcher_row(host_name: str) -> HostRow:
    return next(r for r in load_rows(host_name) if r.capability == "run-watcher")


def test_only_t3code_starts_a_driver_on_another_machine() -> None:
    means = {
        name: next(r for r in load_rows(name) if r.capability == "start-driver-elsewhere").means
        for name in FILES
    }
    assert "`target.environmentId`" in " ".join(means["t3code"])
    for name in ("claude", "copilot"):
        assert means[name][0] == "This host starts no Driver on another machine."


def test_the_t3code_watcher_row_names_its_task_and_its_ways() -> None:
    row = _watcher_row("t3code")
    assert row.mark == "proved" and len(row.means) == MAX_MEANS
    # a way added between the first and the last needs no edit here
    first, last = row.ways[0], row.ways[-1]
    assert [(w.tool, w.mark) for w in (first, last)] == [
        ("Monitor", "proved"),
        ("a background command", "untested"),
    ]
    task = (
        "schedule_task",
        "bindToCurrentThread",
        "scheduledTaskId",
        "delete_scheduled_task",
        "30-minute",
    )
    assert all(named in " ".join(row.means) for named in task)
    assert any("expiry" in m and "no batch running or paused" in m for m in first.means)
    # the board outlives the Monitor's expiry, and the watcher run again links from its cursor
    assert any("board outlives the expiry" in m and "from the cursor" in m for m in first.means)
    assert any("At its expiry" in m and "`still watching`" in m for m in first.means)
    assert len(first.means) <= MAX_MEANS
    assert any("in 2 h" in m and "no batch running or paused" in m for m in last.means)


def test_the_claude_watcher_row_names_the_timeout_and_the_re_arm() -> None:
    means = " ".join(_watcher_row("claude").means)
    assert "no timeout" not in means and "start again at once" not in means
    assert "its longest timeout (30 minutes)" in means
    assert "At the monitor's expiry, arm it again" in means
    assert "while a batch runs or is paused" in means


def test_the_t3code_turn_never_ends_on_a_background_wait_and_its_proof_says_what_was_seen() -> None:
    (row,) = [r for r in load_rows("t3code") if r.capability == "end-turn-background"]
    means = " ".join(row.means)
    assert row.mark == "untested" and "not woken" in means and "Never end the turn" in means
    text = (PLUGIN_ROOT / "docs" / "proofs" / "t3code.md").read_text(encoding="utf-8")
    story = " ".join(text.split("## end-turn-background", 1)[1].split("\n## ", 1)[0].split())
    told = ("Untested.", "didn't finish before the previous session ended", "another T3 Code")
    assert all(w in story for w in (*told, "while its parent is still in", "t3_background_wait"))


def test_the_t3code_write_guard_rows_say_where_the_guard_runs() -> None:
    rows = {r.capability: r for r in load_rows("t3code")}
    guard = " ".join(rows["write-guard"].means)
    refusal = "is outside the folders this agent may write in"
    assert f"`refused: <path> {refusal} (...); write there`" in guard
    assert "`delegate_task` child" in guard and rows["write-guard"].mark == "untested"
    both = f"{guard} {' '.join(rows['driver-start-folder'].means)}"
    assert not re.search(r"\bno\b[^.:]*\bhook\b", both, re.I), both


def test_the_t3code_driver_starts_by_delegate_task_and_its_worker_by_agent() -> None:
    """A worker is never a full thread on T3 Code but for another provider's model (CR-575)."""
    rows = {r.capability: r for r in load_rows("t3code")}
    start = rows["start-driver"]
    assert start.means[0].startswith("A Driver, from the steering session: `delegate_task`")
    native, delegated = start.ways
    assert (native.tool, native.mark, delegated.tool) == ("Agent", "proved", "delegate_task")
    assert '`subagent_type: "chantier:<role>"`' in native.means[0]
    assert "`run_in_background: false`" in native.means[0]
    assert "another provider's model" in delegated.means[0]
    assert "starts every child" not in " ".join(rows["start-generic-agent"].means)


@pytest.mark.parametrize("role", ["spec-writer", "spec-critic", "retro-critic"])
def test_the_t3code_spec_writer_and_critics_start_by_a_foreground_agent(role: str) -> None:
    """A full thread only for what `Agent` cannot run, as for a worker."""
    (row,) = [r for r in load_rows("t3code") if r.capability == f"start-{role}"]
    native, delegated = row.ways
    assert (native.tool, delegated.tool) == ("Agent", "delegate_task")
    assert (row.mark, native.mark, delegated.mark) == ("proved", "proved", "untested")
    said = " ".join(native.means)
    assert f'`subagent_type: "chantier:{role}"`' in said
    assert "`run_in_background: false`" in said
    assert "`model`: the printed one" in said and "always passed when" in said
    assert ("none printed: `high`" in said) == (role != "retro-critic")  # its brief prints one
    limit = delegated.means[0]
    cases = ("another provider's model", "no listed `Agent` alias", "`inherit`", "no native")
    assert limit.startswith("Only for ") and all(case in limit for case in cases)


@pytest.mark.parametrize("name", HOSTS)
def test_every_capability_is_a_heading_in_the_proof_file(name: str) -> None:
    text = (PLUGIN_ROOT / "docs" / "proofs" / f"{CARDS[name]}.md").read_text(encoding="utf-8")
    headings = [ln[3:].strip() for ln in text.splitlines() if ln.startswith("## ")]
    assert [r.capability for r in load_rows(name)] == [
        h for h in headings if not h.startswith("Other: ")
    ]


def test_an_unknown_capability_lists_the_known_ones(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    host(monkeypatch)
    code, out, err = chantier("host", "nope")
    assert code == EXIT_PRECONDITION and not out
    ids = [r.capability for r in load_rows("claude")]
    assert err.strip() == f"error: unknown capability `nope` on claude: one of {', '.join(ids)}"
    assert "start-driver" in err


def test_the_batch_record_decides_the_host(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_batch(repo, chantier, monkeypatch, "Fix login")
    batch = record(repo)["id"]
    code, out, _ = chantier("host", "start-driver")
    assert (code, out[0]) == (0, f"host: claude ({batch})")
    assert out[1].endswith("(proved)") and UNTESTED not in out
    data = record(repo)
    data["host"] = "copilot"
    write_record(repo, data)
    code, out, _ = chantier("host", "start-driver")  # the session is still Claude's
    assert (code, out[0]) == (0, f"host: copilot ({batch})")
    assert out[1].endswith("(untested)") and out[-1] == f"  {UNTESTED}"
    code, every, _ = chantier("host")
    rows = load_rows("copilot")
    assert code == 0 and every.count("") == len(rows) - 1
    assert [ln.split(":")[0] for ln in every[1:] if ln and not ln.startswith(" ")] == [
        r.capability for r in rows
    ]


@pytest.mark.parametrize("name", HOSTS)
def test_the_fallback_start_row_is_on_every_host_untested_and_says_so_through_host(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """How a parent starts the next model of a role's list."""
    host(monkeypatch, name)
    (row,) = [r for r in load_rows(name) if r.capability == "fallback-start"]
    model_at_start = next(r for r in load_rows(name) if r.capability == "model-at-start")
    assert row.mark == "untested" and row.roles == model_at_start.roles
    assert any("`next=`" in m for m in row.means)
    assert any(m.startswith("The Foreman: ") for m in row.means)
    code, out, err = chantier("host", "fallback-start")
    assert code == 0, err
    assert out[1] == "fallback-start: Start the next model of a role's list (untested)"
    assert out[-1] == f"  {UNTESTED}"


def test_no_host_and_no_batch_is_refused(repo: Path, chantier: Chantier) -> None:
    code, out, err = chantier("host")
    assert code == EXIT_USAGE and not out
    assert "cannot tell the host" in err
    code, out, _ = chantier("host", "start-driver", "--batch", "9")
    assert code != 0 and not out


@pytest.mark.parametrize("name", CARDS)
def test_a_workers_default_effort_is_the_one_the_hosts_row_records(name: str) -> None:
    path = SKILL / "references" / "hosts" / f"{CARDS[name]}.json"
    rows = json.loads(path.read_text("utf-8"))["rows"]
    means = next(r["means"] for r in rows if r["capability"] == "effort-at-start")
    found = re.findall(r"else `(\w+)`, the host's default", " ".join(means))
    assert found == ([WORKER_EFFORT[name]] if name in WORKER_EFFORT else [])
    targets = json.loads((PLUGIN_ROOT / "evals" / "kit" / "cost-targets.json").read_text("utf-8"))
    value = next(t["value"] for t in targets["targets"] if t["id"] == "worker-effort")
    assert value.get(name) == WORKER_EFFORT.get(name)
