"""`open` with no CR: the batch is born paused, shown as such, joined by `order add`, set running
by the first `take`, and closed with no CR, steered or never steered."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from batch_helpers import (
    FROM_AGENTS_MD,
    changes,
    host,
    open_batch,
    prepared,
    record,
    write_record,
)
from conftest import Chantier
from cost_world import msg, slug

from chantier.core import clock
from chantier.core.errors import EXIT_PRECONDITION, EXIT_USAGE

NONE_STEERED = "none: no session steered it"
TWICE, THRICE = 2, 3


def empty(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, *args: object
) -> tuple[int, list[str], str]:
    host(monkeypatch)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "uuid-chief")
    return chantier("open", *FROM_AGENTS_MD, *args)


def events(repo: Path) -> list[dict[str, object]]:
    path = changes(repo) / "4-batch" / "events.jsonl"
    return [json.loads(x) for x in path.read_text("utf-8").splitlines()]


@pytest.mark.parametrize(
    "case",
    [
        (("--direct",), "series"),
        ((), "stack"),
        (("--budget", 9, "--slots", 2), "parallel"),
    ],
)
def test_open_with_no_cr_is_born_paused(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[tuple[object, ...], str],
) -> None:
    flags, mode = case
    code, out, err = empty(repo, chantier, monkeypatch, "--mode", mode, *flags)
    assert code == 0, err
    data = record(repo)
    assert data["status"] == "paused" and data["crs"] == [] and data["paused"]
    assert data["spent_usd"] is None and data["foreman_transcripts"] == []
    assert data["mode"] == mode and "factory" not in data
    kinds = [(e["kind"], e.get("trigger")) for e in events(repo)]
    assert kinds[-2:] == [("open", None), ("pause", "open, no CR")]
    brief = (changes(repo) / "4-batch" / "brief.md").read_text("utf-8")
    assert "none yet" in brief and "Factory" not in brief
    assert "no CR, paused" in out[0] and "factory" not in out[0]
    assert "each CR joins it by `order add --note <folder>" in out[1]
    assert (
        "start the Foreman with the output of `brief foreman --batch <b> --epoch <n>` above "
        "`=== start`, passed unchanged"
    ) in out[1]
    assert "(direct mode: steer it yourself)" in out[1]
    # a second open, with or without a CR, names the empty batch
    item = prepared(repo, chantier, "Second")
    for more in ((), (str(item),)):
        code, _, err = chantier("open", *more, *FROM_AGENTS_MD)
        assert code == EXIT_PRECONDITION
        assert data["id"] in err


@pytest.mark.parametrize(
    ("flags", "message"),
    [
        (("--release", 1), "order add --note <folder> --release"),
        (("--grant-fixes",), "need --release"),
        (("--autonomous-releases", 1, "--budget", 5), "need --release"),
    ],
)
def test_open_with_no_cr_refuses_what_needs_a_cr(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    flags: tuple[object, ...],
    message: str,
) -> None:
    code, _, err = empty(repo, chantier, monkeypatch, *flags)
    assert code == EXIT_USAGE and message in err
    assert not (changes(repo) / "4-batch" / "batch.json").exists()


def test_an_order_joins_the_empty_batch_and_the_first_take_sets_it_running(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert empty(repo, chantier, monkeypatch)[0] == 0
    batch = record(repo)["id"]
    monkeypatch.setenv("CHANTIER_BATCH", batch)
    status = chantier("status")[1]
    line = next(x for x in status if x.startswith(batch))
    assert "spent none yet" in line and line.endswith("no CR yet") and "factory" not in line
    assert f"no CR yet: `order add --note <folder> --batch {batch}` joins one" in status
    assert "unknown" not in line and "$0.00" not in line
    md = (changes(repo) / "4-batch" / "STATUS.md").read_text("utf-8")
    assert "spent none yet" in md and "- No CR yet." in md
    index = changes(repo) / "STATUS.json"
    before = json.loads(index.read_text("utf-8"))
    assert before["batches"][0]["crs_total"] == 0
    item = prepared(repo, chantier, "First CR")
    code, _out, err = chantier("order", "add", "--note", str(item), "--batch", batch)
    assert code == 0, err
    assert record(repo)["status"] == "paused" and len(record(repo)["crs"]) == 1
    after = json.loads(index.read_text("utf-8"))
    assert after["batches"][0]["crs_total"] == 1 and after["schema"] == before["schema"]
    assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    cr = record(repo)["crs"][0]["id"]
    assert chantier("take", cr, "--epoch", 1)[0] == 0
    assert record(repo)["status"] == "running"


def steer(repo: Path, chantier: Chantier, tmp_path: Path) -> None:
    """Record a steering transcript with one priced call, as the claim does."""
    projects = tmp_path / "claude-projects"
    main = projects / slug(repo) / "uuid-foreman.jsonl"
    main.parent.mkdir(parents=True)
    last = {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text"}]}
    ended = {"type": "assistant", "message": last}
    main.write_text(msg("f0", 300) + json.dumps(ended) + "\n")
    (projects / slug(repo) / "uuid-chief.jsonl").write_text(msg("c0", 300))
    assert chantier("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    assert chantier("foreman", "transcript", "uuid-foreman", "--epoch", 1)[0] == 0


@pytest.mark.parametrize("case", [(True, False), (False, False), (True, True)])
def test_close_of_a_batch_that_never_held_a_cr(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    case: tuple[bool, bool],  # (steered, an older record with a done `factory` order)
) -> None:
    steered, off = case
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(tmp_path / "claude-projects"))
    assert empty(repo, chantier, monkeypatch)[0] == 0
    batch = record(repo)["id"]
    monkeypatch.setenv("CHANTIER_BATCH", batch)
    if steered:
        steer(repo, chantier, tmp_path)
    if off:  # an older record's factory key and done `factory` order are no cause to refuse
        data = record(repo)
        order = {"id": "O-1", "kind": "factory", "note": "off", "done": data["created"]}
        write_record(repo, {**data, "factory": True, "orders": [order]})
        assert "factory" not in " ".join(chantier("status")[1])
    code, _, err = chantier("close", "--unpriced")  # priced, or nothing to price: refused
    assert code == EXIT_PRECONDITION and "with --unpriced: the flag covers only" in err, err
    code, preview, err = chantier("close")
    assert code == 0, err
    assert "0 CRs move from 3-done" in " ".join(preview)
    code, out, err = chantier("close", "--yes")
    assert code == 0, err
    assert f"closed {batch}" in out[0] and "0 CRs archived" in out[0]
    records = changes(repo) / "5-archives" / "batches"
    done = json.loads((records / f"{batch}.json").read_text("utf-8"))
    text = (records / f"{batch}.md").read_text("utf-8")
    assert done["crs"] == [] and text.count("no CR") >= TWICE  # the Completion and the Retro
    shown = "\n".join([*preview, *out, text])
    if steered:
        assert isinstance(done["cost_usd"], float) and "cost_cause" not in done
        assert NONE_STEERED not in shown
    else:
        assert done["cost_usd"] is None and done["cost_cause"] == NONE_STEERED
        assert done["cost_receipt"]["steering"]["none"] == NONE_STEERED
        assert shown.count(f"Total: {NONE_STEERED}") == THRICE  # preview, done lines, batch-NN.md
        assert "$0.00" not in shown.split("Chief of Staff")[0]


def test_a_never_steered_close_with_an_invalid_chantier_yaml_is_refused_and_writes_nothing(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Nothing to price, but the Chief of Staff's prices cannot be read: `close` stops, as it
    always did, with the configuration's error, and keeps none of it in a record."""
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(tmp_path / "claude-projects"))
    assert empty(repo, chantier, monkeypatch)[0] == 0
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    bad = "prices:\n  mystery-model:\n    input: 1\n"  # four of a price's five figures missing
    (repo / "chantier.yaml").write_text(bad, encoding="utf-8")

    def files() -> dict[Path, bytes]:
        return {p: p.read_bytes() for p in changes(repo).rglob("*") if p.is_file()}

    before = files()
    for args in (("close",), ("close", "--yes")):
        code, _, err = chantier(*args)
        assert code == EXIT_PRECONDITION and "chantier.yaml is not valid" in err, err
    assert files() == before  # nothing written: no closed record, no `batch-NN.md`


def _done_and_paused(repo: Path, figures: list[float | None]) -> None:
    """Every CR of the batch merged in `3-done`, each with its recorded figure, the batch
    paused."""
    data = record(repo)
    done = changes(repo) / "4-batch" / "3-done"
    done.mkdir(exist_ok=True)
    for entry, usd in zip(data["crs"], figures, strict=True):
        folder = changes(repo) / entry["path"]
        folder.rename(done / folder.name)
        entry.update(status="merged", path=f"4-batch/3-done/{folder.name}", cost_usd=usd)
    write_record(repo, {**data, "status": "paused", "stack_agent": None})


def _gone_replaced_foreman(repo: Path, tmp_path: Path) -> None:
    """A replaced Foreman whose transcript is gone; the current one ended, with a priced call."""
    folder = tmp_path / "claude-projects" / slug(repo)
    folder.mkdir(parents=True)
    last = {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text"}]}
    text = msg("f0", 300) + json.dumps({"type": "assistant", "message": last}) + "\n"
    (folder / "uuid-now.jsonl").write_text(text, encoding="utf-8")
    data = record(repo)
    claims = [{"transcript": "uuid-gone", "since": data["created"]}]
    claims.append({"transcript": "uuid-now", "since": "2999-01-01T00:00:00Z"})
    data.update(foreman_transcripts=["uuid-gone", "uuid-now"], foreman_claims=claims)
    write_record(repo, data)


@pytest.mark.parametrize(
    "case",  # (a replaced Foreman's transcript is gone, the cause kept)
    [
        (False, "no Foreman transcript recorded"),
        (True, "the Foreman transcript is not found"),
    ],
)
def test_close_refuses_a_claude_batch_it_cannot_price_and_unpriced_closes_it_unknown(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    case: tuple[bool, str],
) -> None:
    gone, cause = case
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(tmp_path / "claude-projects"))
    # An archive's name holds the time of the close: pin one where `1102-101-` also holds `102-`.
    monkeypatch.setattr(clock, "_fixed", [])
    clock.fix("2026-12-31T11:02:00Z")
    open_batch(repo, chantier, monkeypatch, "Held", "Bare", seat=False)
    if gone:
        _gone_replaced_foreman(repo, tmp_path)
    _done_and_paused(repo, [0.5, None])
    for args in (("close",), ("close", "--yes")):
        code, _, err = chantier(*args)
        assert code == EXIT_PRECONDITION and "cannot be priced" in err and "--unpriced" in err
    code, out, err = chantier("close", "--unpriced", "--yes")
    assert code == 0, err
    records = changes(repo) / "5-archives" / "batches"
    data = json.loads((records / "batch-01.json").read_text("utf-8"))
    text = (records / "batch-01.md").read_text("utf-8")
    assert data["closed_unpriced"]["cause"].startswith(cause), data["closed_unpriced"]
    kept = (records / "batch-01.json").read_text("utf-8") + text  # the whole files, as published
    where = str(tmp_path)
    for secret in (where, json.dumps(where)[1:-1], tmp_path.as_posix(), "claude-projects"):
        assert secret not in kept and secret not in out[-1], secret
    for session in ("uuid-gone", "uuid-now"):  # no session id of the batch, the current one too
        assert session not in kept and session not in out[-1], session
    (first,) = (changes(repo) / "5-archives").glob("*-101-*")
    (second,) = (changes(repo) / "5-archives").glob("*-102-*")
    archived = [first, second]
    figure, bare = (json.loads((a / "STATUS.json").read_text("utf-8")) for a in archived)
    assert figure["final_cost"] is False and figure["final_cost_unknown"] is True
    page = (archived[0] / "STATUS.md").read_text("utf-8")
    assert "$0.50, the last figure recorded, not final: the final cost is unknown." in page
    page = (archived[1] / "STATUS.md").read_text("utf-8")
    assert (
        "The final cost is unknown; no figure was recorded." in page and bare["final_cost_unknown"]
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_the_board_words_of_a_batch_with_no_cr_are_shipped(language: str) -> None:
    web = Path(__file__).resolve().parents[1] / "src" / "chantier" / "clients" / "web" / "js"
    words = (web / "i18n" / f"{language}-batch.js").read_text("utf-8")
    assert "'batch.no_cr_yet'" in words and "'batch.spent_none_yet'" in words
    assert "batch.no_cr_yet_factory" not in words and "batch.factory_on" not in words
    assert "steeringFactoryWord" not in (web / "model" / "semantics.js").read_text("utf-8")
    for view in ("batch.js", "home-batch.js"):
        text = (web / "views" / view).read_text("utf-8")
        assert "noCrYet(" in text and "'batch.no_cr_yet'" in text and "factory" not in text
