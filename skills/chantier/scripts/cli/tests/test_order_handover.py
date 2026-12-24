"""`order handover` and `order return`: the refusals, the suspended lease, the Driver's refused
commands, the slot, the return's git checks and the proofs it cuts. One real worktree and a bare
origin for the git reads; the other cases are prepared records."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from batch_helpers import changes, events, name_gate, name_server, open_batch, record, write_record
from conftest import Chantier, sh
from test_release_due import ENDS, HELD, OVER, event, lines, world
from watch_fakes import served

from chantier.board.needs import needs_you
from chantier.commands import orders_handover
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE
from chantier.core.handover_record import Handover
from chantier.core.records import CrEntry
from chantier.core.repo import Repo
from chantier.forge import autostart
from chantier.forge.watch import EVENTS, Watch
from chantier.forge.watch_reads import Rules

PR = "https://gitlab.example.com/acme/demo/-/merge_requests/1"
NOTE = "handover-20261201-1000.md"


class Taken(NamedTuple):
    """CR-1 working in a worktree of its own, pushed to a bare origin."""

    repo: Path
    chantier: Chantier
    cr: str
    wt: Path


def cr_entry(repo: Path, i: int = 0) -> dict[str, Any]:
    entry: dict[str, Any] = record(repo)["crs"][i]
    return entry


def work_folder(repo: Path, i: int = 0) -> Path:
    path: Path = changes(repo) / cr_entry(repo, i)["path"] / "work"
    path.mkdir(exist_ok=True)
    return path


def commit(wt: Path, name: str, push: bool = True) -> None:
    (wt / name).write_text(f"{name}\n", encoding="utf-8")
    sh("git", "add", name, cwd=wt)
    sh("git", "-c", "user.name=t", "-c", "user.email=t@e.com", "commit", "-qm", name, cwd=wt)
    if push:
        sh("git", "push", "-q", "origin", "HEAD", cwd=wt)


def run(t: Taken, *args: object) -> list[str]:
    code, out, err = t.chantier(*args)
    assert code == 0, (args, out, err)
    return out


@pytest.fixture
def taken(repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Taken:
    (one,) = open_batch(repo, chantier, monkeypatch, "Take me over")
    bare = tmp_path / "origin.git"
    sh("git", "init", "--quiet", "--bare", str(bare))
    sh("git", "remote", "set-url", "origin", str(bare), cwd=repo)
    sh("git", "push", "-q", "origin", "main", cwd=repo)
    name_gate(repo, "quick", "git --version")
    assert chantier("take", one, "--epoch", 1)[0] == 0
    cr = cr_entry(repo)
    wt = Path(cr["worktree"])
    sh("git", "worktree", "add", "-q", "-b", cr["branch"], str(wt), "HEAD", cwd=repo)
    commit(wt, "driver.txt")
    return Taken(repo, chantier, one, wt)


def handed(t: Taken) -> str:
    """Handed over and the Driver paused: the handover's order id."""
    run(t, "order", "handover", t.cr)
    oid = str(cr_entry(t.repo)["handover"]["order"])
    run(t, "order", "done", oid, "--epoch", 1)
    return oid


def verified(t: Taken) -> None:
    head = sh("git", "rev-parse", "HEAD", cwd=t.wt)
    (work_folder(t.repo) / "verify.md").write_text(f"Head: {head}\n", encoding="utf-8")
    run(t, "verdict", t.cr, "VERIFIED")


def state(**fields: Any) -> Callable[[dict[str, Any]], None]:
    def mutate(data: dict[str, Any]) -> None:
        data["crs"][0].update(fields)

    return mutate


@pytest.mark.parametrize(
    ("mutate", "words"),
    [
        (state(status="queued"), "is queued: nothing to take over yet"),
        (state(status="ready"), "is ready: take it back first (`take CR-1 --note"),
        (state(held="O-9", status="blocked"), "is held (order O-9): `order unhold CR-1` first"),
        (state(parked="2026-11-21T10:00:00Z", status="blocked"), "is parked: clear its wait"),
        (state(kind="release"), "is a release CR: none: its irreversible steps"),
        (state(worktree="nowhere"), "has no worktree yet: nothing to take over yet"),
        (state(), "has no worktree yet: nothing to take over yet"),
    ],
)
def test_handover_refuses_and_records_nothing(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mutate: Callable[[dict[str, Any]], None],
    words: str,
) -> None:
    (one,) = open_batch(repo, chantier, monkeypatch, "A")
    assert chantier("take", one, "--epoch", 1)[0] == 0
    data = record(repo)
    mutate(data)
    write_record(repo, data)
    code, _, err = chantier("order", "handover", one)
    assert code == EXIT_PRECONDITION and words.replace("CR-1", one) in err, err
    assert record(repo) == data
    code, _, err = chantier("order", "return", one)
    assert code == EXIT_PRECONDITION and "is not handed over" in err, err
    code, _, err = chantier("order", "handover", one, "--unreachable")
    assert code == EXIT_PRECONDITION and "has no open handover" in err, err
    code, _, err = chantier("order", "note", one, "--unreachable", "--note", "x")
    assert code == EXIT_USAGE and "goes with `order handover" in err, err


def refused_commands(t: Taken) -> list[tuple[object, ...]]:
    return [
        ("round", t.cr),
        ("note", t.cr, "done"),
        ("phase", t.cr, "coder"),
        ("gate", t.cr, "quick"),
        ("push", t.cr),
        ("ship", t.cr, PR),
        ("verdict", t.cr, "VERIFIED"),
        ("handback", t.cr, "blocked", "why"),
        ("msg", "steering", "note", "hello", "--cr", t.cr),
        ("lease", t.cr, "renew"),
        ("lease", t.cr, "hold"),
        ("wait", t.cr, "add", "answer", "--note", "which?"),
        ("wait", t.cr, "clear", "w1", "--epoch", 1),
        ("take", t.cr, "--epoch", 1),
        ("take", t.cr, "--reclaim", "--epoch", 1),
        ("park", t.cr, "--epoch", 1),
        ("order", "hold", t.cr),
    ]


def test_the_cr_waits_for_its_return_and_every_driver_command_records_nothing(
    taken: Taken,
) -> None:
    repo, chantier, one, _ = taken
    out = run(taken, "order", "handover", one, "--note", "mine")
    assert any("requested" in x for x in out), out
    assert any(x.startswith(f"for the steering session: [foreman→driver {one}] pause") for x in out)
    assert any(x.startswith("CLI ($CHANTIER):") for x in out), out
    assert any("help cr-handover" in x for x in out), out
    entry = cr_entry(repo)
    assert entry["status"] == "blocked" and entry["handover"]["from_status"] == "working"
    assert entry["lease"]["suspended"] and entry["handover"].get("given") is None
    oid = entry["handover"]["order"]
    assert any(f"pause handover: {oid}" in x for x in run(taken, "next", "--epoch", 1))
    assert any("handover: requested, not given yet" in x for x in run(taken, "handoff", one))
    run(taken, "order", "done", oid, "--epoch", 1)
    assert cr_entry(repo)["handover"]["given"]
    assert any("handover: given" in x for x in run(taken, "handoff", one))
    shown = json.loads((changes(repo) / entry["path"] / "STATUS.json").read_text(encoding="utf-8"))
    assert shown["state"] == "handover" and shown["blocked"] is None
    assert shown["label"].startswith("🟡 handover since") and oid in shown["label"]
    assert shown["now"] == "The user works on it."
    code, _, err = chantier("order", "handover", one)
    assert code == EXIT_PRECONDITION and f"already handed over (order {oid})" in err, err
    run(taken, "agents", "set", one, "-", "--epoch", 1)
    old = record(repo)
    old["crs"][0]["lease"]["expires"] = "2020-01-01T00:00:00Z"  # past the usual lease life
    write_record(repo, old)
    before, logged = record(repo), len(events(repo))
    text = f"{one} is handed over to the user (order {oid}, since "
    bare: Any = chantier
    for args in refused_commands(taken):
        for lease in ((), ("--lease", 1), ("--lease", 9)):
            if args[0] in ("take", "park", "order") and lease:
                continue
            code, _, err = bare.bare(*args, *lease)
            assert code == EXIT_PRECONDITION and text in err, (args, lease, code, err)
    out = run(taken, "lease", one)
    assert "suspended since" in out[0] and f"(handover {oid})" in out[0], out
    run(taken, "gate", one, "--stop")
    run(taken, "log", one)
    said = "\n".join([*run(taken, "next", "--epoch", 1), *run(taken, "status")])
    assert not any(x in said for x in ("reclaim", "Driver lost", "not confirmed", "stale")), said
    run(taken, "next", one)
    assert any("handover since" in x for x in run(taken, "status"))
    assert record(repo)["crs"] == before["crs"] and len(events(repo)) == logged


def test_return_checks_git_and_every_proof_is_owed_again(taken: Taken) -> None:
    repo, chantier, one, wt = taken
    run(taken, "gate", one, "quick")
    verified(taken)
    run(taken, "ship", one, PR)
    spec = changes(repo) / cr_entry(repo)["path"] / "03-change-spec.md"
    oid = handed(taken)

    def refused(words: str) -> None:
        code, _, err = chantier("order", "return", one)
        assert code == EXIT_PRECONDITION and words in err, err

    (wt / "half.txt").write_text("half\n", encoding="utf-8")
    refused("uncommitted work")
    (wt / "half.txt").unlink()
    commit(wt, "user.txt", push=False)
    refused("push it first")
    sh("git", "push", "-q", "origin", "HEAD", cwd=wt)
    refused("no handover note was written")
    (work_folder(repo) / NOTE).write_text("added user.txt\n", encoding="utf-8")
    out = run(taken, "order", "return", one)
    assert any("specification is unchanged" in x for x in out), out
    assert any(x.strip().endswith("user.txt") for x in out), out
    entry = cr_entry(repo)
    assert "handover" not in entry and entry["status"] == "blocked"
    assert entry["blocked_reason"].startswith("returned: order O-")
    assert entry["lease"]["ended"] and "suspended" not in entry["lease"]
    back = next(e for e in events(repo) if e["kind"] == "return")
    assert back["handover"] == oid and back["handover_note"].endswith(NOTE)
    assert back["head_after"] == sh("git", "rev-parse", "HEAD", cwd=wt)
    assert back["head_before"] != back["head_after"] and not back["spec_changed"]
    seen = run(taken, "handoff", one)
    assert "proofs: all owed again" in seen and "specification: unchanged" in seen, seen
    assert len(back["commits"]) == 1 and back["pushed"] == back["head_after"]
    assert spec.is_file()
    nxt = run(taken, "next", "--epoch", 1)
    assert any(f"resume: handover {oid} returned" in x for x in nxt), nxt


@pytest.mark.parametrize("since", ["unchanged", "rebased", "amended"])
def test_a_return_still_owes_gate_and_verdict(taken: Taken, since: str) -> None:
    repo, chantier, one, wt = taken
    run(taken, "gate", one, "quick")
    verified(taken)
    run(taken, "ship", one, PR)
    data = record(repo)
    data["crs"][0]["rounds"] = data["crs"][0]["round"] = 2
    write_record(repo, data)
    handed(taken)
    if since == "rebased":
        commit(repo, "main.txt")
        sh("git", "-c", "user.name=t", "-c", "user.email=t@e.com", "rebase", "-q", "main", cwd=wt)
        sh("git", "push", "-q", "--force-with-lease", "origin", "HEAD", cwd=wt)
        (work_folder(repo) / NOTE).write_text("rebased, no conflict\n", encoding="utf-8")
    if since == "amended":
        spec = changes(repo) / cr_entry(repo)["path"] / "03-change-spec.md"
        spec.write_text(spec.read_text(encoding="utf-8") + "\nMore.\n", encoding="utf-8")
    out = run(taken, "order", "return", one)
    back = next(e for e in events(repo) if e["kind"] == "return")
    assert back["spec_changed"] is (since == "amended")
    assert (back["head_before"] != back["head_after"]) is (since == "rebased")
    assert any(f"`order rounds {one} --note <n>`" in x for x in out), out
    assert cr_entry(repo)["round"] == data["crs"][0]["round"]
    run(taken, "take", one, "--note", "resume: handover returned", "--epoch", 1)
    if since == "rebased":
        run(taken, "ship", one, PR)  # a new head is shipped again, its proofs still owed
    code, out, err = chantier("handback", one, "ready", PR)
    assert code != 0 and "the user took the CR over and returned it" in "\n".join([*out, err]), (
        out,
        err,
    )


@pytest.mark.parametrize(
    ("mode", "source", "waived_by", "kept"),
    [
        ("parallel", "blocked", "O-1", False),  # waived before the handover: dropped
        ("stack", "working", "O-9", True),  # waived during it: it survives the return
        ("series", "working", "O-1", False),
    ],
)
def test_the_slot_is_freed_and_the_returned_cr_is_owed_a_take_before_the_queued(  # noqa: PLR0913, PLR0917
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    source: str,
    waived_by: str,
    kept: bool,
) -> None:
    one, two = open_batch(
        repo, chantier, monkeypatch, "A", "B", args=("--mode", mode, "--slots", 1)
    )
    assert chantier("take", one, "--epoch", 1)[0] == 0
    cr = cr_entry(repo)
    sh("git", "worktree", "add", "-q", "-b", cr["branch"], cr["worktree"], "HEAD", cwd=repo)
    if source == "blocked":
        why = ("question: which?", "--wait", "answer=which?")
        assert chantier("handback", one, "blocked", *why)[0] == 0
    assert chantier("order", "note", one, "--note", "O-1, before the handover")[0] == 0

    def waive() -> None:
        data = record(repo)
        data["crs"][0]["gate_waiver"] = {"order": waived_by, "scope": "cr", "note": "no gate"}
        write_record(repo, data)

    if not kept:
        waive()
    _, out, _ = chantier("order", "handover", one)
    oid = cr_entry(repo)["handover"]["order"]
    if source == "working":
        assert any("requested" in x for x in out), out
        assert chantier("order", "done", oid, "--epoch", 1)[0] == 0
    else:
        assert any("given at once" in x for x in out), out
    assert cr_entry(repo)["handover"]["given"]
    if kept:
        waive()
    _, out, _ = chantier("next", "--epoch", 1)
    assert mode != "parallel" or any(f"take {two}" in x for x in out), out
    code, out, err = chantier("order", "return", one)
    assert code == 0, err
    assert any("gate waiver of before the handover is dropped" in x for x in out) is not kept, out
    entry = cr_entry(repo)
    assert ("gate_waiver" in entry) is kept
    assert all(w["cleared_at"] for w in entry.get("waits", [])), entry["waits"]
    shown = json.loads((changes(repo) / entry["path"] / "STATUS.json").read_text(encoding="utf-8"))
    assert shown["state"] == "blocked" and shown["blocked"].startswith("returned: order O-")
    assert shown["severity"] == "yellow" and shown["label"].startswith("🟠 blocked Returned")
    assert shown["now"].startswith("Returned by the user") and "steering" in shown["next"]
    row = {"cr": one, "title": "A", "state": shown["state"], "blocked": shown["blocked"]}
    assert needs_you({"batch": {"crs": [row], "merge_order": []}}) == []
    _, out, _ = chantier("status")
    assert not any("waits for the user" in x for x in out), out
    _, out, _ = chantier("next", "--epoch", 1)
    due = "\n".join(out)
    assert f"take {one}" in due, out
    assert f"take {two}" not in due or due.index(f"take {one}") < due.index(f"take {two}"), out


@pytest.mark.parametrize("mode", ["stack", "series"])
def test_nothing_restacks_or_pushes_above_a_handed_cr_until_its_return(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    low, mid, top = open_batch(repo, chantier, monkeypatch, "A", "B", "C", args=("--mode", mode))
    data = record(repo)
    data["crs"][0].update(status="ready", pr=PR)
    data["crs"][1].update(status="blocked", blocked_reason="why", worktree=str(repo))
    data["crs"][2].update(status="ready", pr=PR.replace("/1", "/2"), stacked=True)
    write_record(repo, data)
    assert chantier("order", "handover", mid)[0] == 0
    code, _, err = chantier("push", top, "--unit", "stack")
    assert code == EXIT_PRECONDITION and f"{mid} is handed over" in err, err
    assert chantier("order", "merged", low)[0] == 0
    _, out, _ = chantier("next", "--epoch", 1)
    assert not any("restack owed" in x for x in out), out
    data = record(repo)
    data["crs"][1]["worktree"] = str(repo / "gone")
    write_record(repo, data)
    assert chantier("order", "return", mid)[0] == 0
    _, out, _ = chantier("next", "--epoch", 1)
    assert mode != "stack" or any("restack owed" in x for x in out), out


def test_an_unreachable_driver_is_marked_and_a_return_elsewhere_says_what_it_did_not_check(
    taken: Taken,
) -> None:
    repo, _, one, _ = taken
    run(taken, "order", "handover", one)
    run(taken, "order", "handover", one, "--unreachable", "--note", "no thread")
    entry = cr_entry(repo)
    assert entry["handover"]["unreachable"] == "no thread" and entry["lease"]["suspended"]
    assert any(e["kind"] == "unreachable" for e in events(repo))
    data = record(repo)
    data["crs"][0]["worktree"] = str(repo / "gone")
    write_record(repo, data)
    out = run(taken, "order", "return", one)
    assert "not checked: the worktree is not on this machine" in out, out
    back = next(e for e in events(repo) if e["kind"] == "return")
    assert back["not_checked"].startswith("not checked")


@pytest.mark.parametrize("given", [True, False])
@pytest.mark.parametrize("end", ["drop", "merged"])
def test_a_drop_or_a_merge_ends_the_handover(taken: Taken, end: str, given: bool) -> None:
    repo, chantier, one, _ = taken
    run(taken, "agents", "set", one, "agent-7", "--epoch", 1)
    if given:
        handed(taken)
    else:
        run(taken, "order", "handover", one)
    args: tuple[object, ...] = ("--note", "trash") if end == "drop" else ()
    if end == "merged":
        data = record(repo)
        data["crs"][0]["pr"] = PR
        write_record(repo, data)
    code, out, err = chantier("order", end, one, *args)
    assert code == 0, err
    assert any("stop its Driver if it still runs (agent-7)" in x for x in out), out
    for p in changes(repo).rglob("batch.json"):
        kept = p.read_text(encoding="utf-8")
        assert '"suspended"' not in kept
        assert all(o.get("done") for o in json.loads(kept)["orders"] if o["kind"] == "handover")


@pytest.mark.parametrize("heard", [True, False])
def test_both_orders_tell_the_steering_session(
    taken: Taken, monkeypatch: pytest.MonkeyPatch, heard: bool
) -> None:
    repo, _, one, _ = taken
    monkeypatch.setattr(orders_handover, "delivered", lambda *_: heard)
    said = [run(taken, "order", "handover", one), run(taken, "order", "return", one)]
    for out in said:
        assert any(x.startswith("not delivered:") for x in out) is not heard, out
        assert any(x.startswith("send by hand:") for x in out) is not heard, out
    journal = (changes(repo) / "forge-journal.jsonl").read_text(encoding="utf-8")
    assert '"kind": "handover"' in journal.replace('":"', '": "')
    assert '"kind": "return"' in journal.replace('":"', '": "')


@pytest.mark.parametrize("steering", ["foreman", "direct"])
def test_both_orders_wake_the_steering_watcher(
    taken: Taken, monkeypatch: pytest.MonkeyPatch, steering: str
) -> None:
    repo, _, one, _ = taken
    data = record(repo)
    data.update(steering=steering, foreman_transcript="seat-1")
    write_record(repo, data)
    monkeypatch.setattr(autostart, "session_key", lambda: "seat-1")
    found = Repo.find()
    name_server(found.git_dir)
    for word, said in (("handover", f"takes {one} over"), ("return", f"gives {one} back")):
        rules = Rules(stream=steering == "foreman")
        watch = Watch(found, 0, "x", rules, served(found))
        watch.poll(0.0)  # it holds its lock: the line has a subscriber
        out = run(taken, "order", word, one)
        assert not any(x.startswith("not delivered:") for x in out), out
        reason = next(r for t in range(1, 90) if (r := watch.poll(float(t))))
        assert reason == EVENTS and any(said in x for x in watch.lines(reason))
        watch.close()


@pytest.mark.parametrize("handed_below", [True, False])
def test_a_release_done_asks_no_restack_above_a_handed_cr(
    repo: Any, chantier: Chantier, handed_below: bool
) -> None:
    fields, kw = ENDS["released"]
    back = event("handback", "CR-2", HELD, result="ready")
    events_ = [back, event(cr="CR-1", t=OVER, **kw)]
    d = world("stack", fields, {"pr_draft": True, "stacked": True}, "stack-ready-to-merge")
    if handed_below:
        h = Handover(order="O-1", t=OVER, from_status="blocked")
        d.crs.insert(1, CrEntry(id="CR-3", order=1, status="blocked", handover=h))
    said = "\n".join(lines(Repo.find(repo), d, events_))
    assert ("release done: CR-1" in said) is not handed_below, said
