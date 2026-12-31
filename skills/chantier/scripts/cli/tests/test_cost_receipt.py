"""The receipt's figures (`cost_receipt`, `chief_outside`) on prepared rows, and the text lines
`cost_summary` prints from the same data."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from chantier.commands.close_archive import UNREAD, Unpriceable
from chantier.commands.cost import chief as chief_mod
from chantier.commands.cost import pricing
from chantier.commands.cost.breakdown import cost_summary
from chantier.commands.cost.chief import (
    STEER_OUT,
    _Chief,
    _Part,
    chief_line,
    chief_outside,
)
from chantier.commands.cost.receipt import cost_receipt
from chantier.commands.cost.t3rows import T3Unknown
from chantier.core.errors import ChantierError
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.costs import copilot, sessions
from chantier.costs.sessions import Scope, session_costs
from chantier.costs.t3code import StoreError


def row(agent: str, kind: str, usd: float, calls: int, **fields: Any) -> dict[str, Any]:
    base = {"agent": agent, "type": kind, "usd": usd, "calls": calls, "unpriced": {}}
    return {**base, **fields}


def main(usd: float = 15.99, **fields: Any) -> dict[str, Any]:
    wake = {"wakes": 4, "wake_context": 400, "peak_context": 900, "grill": None}
    return row("main", "site-manager", usd, 10, **{**wake, **fields})


DRIVERS = [
    row("d1", "cr-driver", 10.01, 5, parent=None),
    row("d2", "cr-reviewer", 5.33, 2, parent=None),
    row("w1", "coder", 30.46, 9, parent="d1"),
]
BY_DRIVER = {"cr-driver": [14, 33.01, {}], "cr-reviewer": [2, 5.33, {}], "foreman": [10, 15.99, {}]}


def chief(*, steer: int = 3, inside: int = 0) -> _Chief:
    return _Chief(
        steer=_Part(steer, 2.5, {}),
        grill=_Part(93, 5.1, {}),
        inside_calls=inside,
        untimed=0,
    )


def record(steering: str) -> BatchRecord:
    return BatchRecord(id="batch-01", host="claude", steering=steering, budget_usd=100)


def total_cents(rows: list[dict[str, Any]]) -> int:
    total: float = sum(r["usd"] for r in rows)
    return round(total * 100)


@pytest.mark.parametrize("rows", [[main(), *DRIVERS], [main(15.994), *DRIVERS]])
def test_the_split_adds_up_in_cents_with_steering_wakes_and_drivers_by_cost(
    rows: list[dict[str, Any]],
) -> None:
    got = cost_receipt(record("direct"), rows, BY_DRIVER, chief())
    assert [p["part"] for p in got["split"]] == ["steering", "drivers", "workers"]
    assert sum(round(p["usd"] * 100) for p in got["split"]) == total_cents(rows)
    assert got["steering"]["wakes"] == 4 and got["steering"]["context_avg"] == 100  # noqa: PLR2004
    assert got["steering"]["label"] == "Site Manager, steering the batch"
    assert [d["type"] for d in got["drivers"]] == ["cr-driver", "cr-reviewer"]
    assert got["drivers"][0] == {"type": "cr-driver", "usd": 33.01, "calls": 14, "unpriced": {}}


def test_with_no_parent_link_no_driver_line_and_an_agents_part() -> None:
    agents = [main(), row("a1", "coder", 4.0, 3), row("a2", "cr-driver", 2.0, 1)]
    got = cost_receipt(record("direct"), agents, BY_DRIVER, chief())
    assert got["drivers"] == []
    assert [p["part"] for p in got["split"]] == ["steering", "drivers", "workers", "agents"]
    assert sum(round(p["usd"] * 100) for p in got["split"]) == total_cents(agents)


UNKNOWN: dict[str, Any] = {
    "usd": None,
    "calls": 0,
    "unpriced": {},
    "unknown": "calls without a time",
}
FIGURE: dict[str, Any] = {"usd": 2.5, "calls": 3, "unpriced": {}}
TWO_FIFTY = "$2.50 since the batch opened (3 calls)"


@pytest.mark.parametrize("steering", ["direct", "foreman"])
@pytest.mark.parametrize(
    ("read", "steering_part", "text"),
    [
        (chief(), FIGURE, TWO_FIFTY),  # held outside the windows, none inside
        (chief(inside=4), FIGURE, TWO_FIFTY),  # held outside, some inside
        (
            _Chief(steer=_Part(), grill=_Part(93, 5.1, {}), inside_calls=4, untimed=2),
            UNKNOWN,
            "unknown (2 calls without a time",
        ),
        (chief(inside=4, steer=0), None, None),  # nothing outside, all in the batch's spend
    ],
)
def test_the_steering_outside_the_budget_is_the_texts_whatever_the_batch_steering(
    steering: str, read: _Chief, steering_part: dict[str, Any] | None, text: str | None
) -> None:
    d = record(steering)
    got = chief_outside(read)
    assert got["outside"]["grill"] == {"usd": 5.1, "calls": 93, "unpriced": {}}
    assert got["outside"]["steering"] == steering_part
    assert "outside_unknown" not in got
    lines = [ln for ln in chief_line(cast("Repo", None), d, read) if ln.startswith(STEER_OUT)]
    if text is None:
        assert lines == []
    else:
        assert len(lines) == 1 and text in lines[0]


def test_a_site_manager_that_cannot_be_measured_is_null_with_its_cause_never_zero() -> None:
    got = cost_receipt(record("direct"), [main(), *DRIVERS], BY_DRIVER, "not measured on this host")
    assert got["outside"] is None and got["outside_unknown"] == "not measured on this host"
    assert "outside" not in str(got["steering"])


# the second: a row recorded before the Site Manager's rename, read and shown as it
@pytest.mark.parametrize("kind", ["site-manager", "chief-of-staff"])
def test_the_text_lines_are_the_ones_printed_before_the_receipt(kind: str) -> None:
    rows = [main(15.99, type=kind), *DRIVERS]
    by_cr = {"CR-1": [16, 43.0, {}], "foreman": [10, 15.99, {}]}
    lines = cost_summary(record("foreman"), rows, by_cr, BY_DRIVER, ["a chief line"])
    assert lines == [
        "Total: $61.79 of a $100 budget",
        "Site Manager, steering the batch $15.99 (26%), Drivers $15.34 (25%), workers $30.46 (49%)",
        "Most: CR-1 $43.00",
        "Site Manager, steering the batch: 4 wakes, context 100 tokens on average, 900 at its peak",
        "Driver cr-driver with its workers: $33.01 (14 calls)",
        "Driver cr-reviewer with its workers: $5.33 (2 calls)",
        "a chief line",
        "Not counted: compaction calls, which leave no record (about $0.12 each)",
    ]


@pytest.mark.parametrize("unpriced_only", [False, True])
def test_the_models_are_by_cost_add_up_in_cents_and_the_split_counts_the_priced_calls(
    unpriced_only: bool,
) -> None:
    by_model = {"a": {"calls": 3, "usd": 0.333}, "b": {"calls": 2, "usd": 0.333}}
    rows = [
        main(10.0, by_model={"m-big": {"calls": 10, "usd": 10.0}}),
        row("d1", "cr-driver", 0.666, 5, parent=None, by_model=by_model),
        row("w1", "coder", 0.0, 0, parent="d1", unpriced={"zz": 4} if unpriced_only else {}),
    ]
    got = cost_receipt(record("direct"), rows, BY_DRIVER, chief())
    models = got["models"]
    assert [m["model"] for m in models] == ["m-big", "a", "b", *(["zz"] if unpriced_only else [])]
    assert sum(round(m["usd"] * 100) for m in models) == total_cents(rows)
    assert all(set(m) == {"model", "calls", "usd", "unpriced"} for m in models)
    if unpriced_only:
        assert models[-1] == {"model": "zz", "calls": 0, "usd": 0.0, "unpriced": 4}
    assert sum(p["calls"] for p in got["split"]) == sum(r["calls"] for r in rows)


SECRET = "C:/Users/someone/.claude/projects/proj/uuid-made-up-0001"  # a path and an id, made up


def _missing(tmp: Path) -> None:
    session_costs(tmp / "uuid-made-up-0001.jsonl")


def _empty(tmp: Path) -> None:
    (tmp / "uuid-made-up-0001.jsonl").write_text("", encoding="utf-8")
    session_costs(tmp / "uuid-made-up-0001.jsonl", scope=Scope(kind="site-manager"))


def _broken(tmp: Path) -> None:
    def fail(*_: object) -> None:
        raise ChantierError(f"cannot parse {SECRET}")

    with pytest.MonkeyPatch.context() as m:
        m.setattr(sessions, "_session_costs", fail)
        session_costs(tmp / "x.jsonl")


def _usage(script: str) -> Callable[[Path], None]:
    def run(tmp: Path) -> None:
        with pytest.MonkeyPatch.context() as m:
            (tmp / "usage.py").write_text(script, encoding="utf-8")
            argv = [sys.executable, str(tmp / "usage.py")] if script else [str(tmp / "no-uv")]
            m.setenv("CHANTIER_SESSION_USAGE", subprocess.list2cmdline(argv))
            copilot.copilot_session_costs("uuid-made-up-0001")

    return run


GOOD = (
    '{"type": "assistant", "timestamp": "2026-12-01T10:00:00Z", "message": {"id": "m1", '
    '"model": "claude-opus-5-5", "usage": {"input_tokens": 10, "output_tokens": 5}}}\n'
)


def _corrupt(line: str, whose: str = "", sub: str | None = None) -> Callable[[Path], None]:
    """A transcript with one bad line: the main one, or, with `sub`, a subagent's beside a good
    main one (`sub` its agent type, `""` for a subagent with no metadata)."""

    def run(tmp: Path) -> None:
        main = tmp / "uuid-made-up-0001.jsonl"
        main.write_text(GOOD if sub is not None else line, encoding="utf-8")
        if sub is not None:
            folder = tmp / "uuid-made-up-0001" / "subagents"
            folder.mkdir(parents=True)
            (folder / "agent-uuid-made-up-0002.jsonl").write_text(line, encoding="utf-8")
            meta = folder / "agent-uuid-made-up-0002.meta.json"
            if sub:
                meta.write_text(f'{{"agentType": "{sub}"}}', encoding="utf-8")
        kind = "foreman" if not whose else "driver"
        session_costs(main, scope=Scope(kind, allow_empty=bool(whose), whose=whose))

    return run


def _yaml(_: Path) -> None:
    with pytest.MonkeyPatch.context() as m:
        m.setattr(pricing, "read_playbook", lambda *_: (None, [f"bad key in {SECRET}"]))
        pricing.price_table(cast(Repo, None), "claude")


@pytest.mark.parametrize(
    ("source", "cause"),
    [
        (_missing, "the Foreman transcript is not found"),
        (_empty, "no priced calls in the Site Manager transcript"),
        (_broken, "the Foreman transcript cannot be read"),
        (_corrupt(f"{SECRET}\n"), "the Foreman transcript has an unreadable record"),
        (_corrupt("[1]\n", "a Driver's"), "a Driver's transcript has an invalid record"),
        (_corrupt('{"type": "assistant", "message": 1}\n', "a worker's"), "a worker's transcript"),
        (
            _corrupt('{"timestamp": "' + SECRET + '"}\n', "", "chantier:coder"),
            "a chantier:coder subagent's transcript in the Foreman session has an unreadable time",
        ),
        (_corrupt("{", "a Driver's", ""), "an unnamed subagent's transcript in a Driver's session"),
        (_usage(""), "copilot-session-usage cannot run: uv is not found"),
        (_usage(f"import sys; sys.stderr.write('{SECRET}'); sys.exit(3)"), "failed on a steering"),
        (_usage(f"print('{SECRET}')"), "copilot-session-usage printed a record chantier cannot"),
        (_usage('print(\'{"model": "m"}\')'), "a call of a steering session has no price"),
        (lambda _: copilot._rows("uuid-made-up-0001", ""), "found no priced call in a steering"),
        (_yaml, "chantier.yaml is not valid, the prices cannot be read"),
        (lambda _: (_ for _ in ()).throw(T3Unknown("Foreman transcripts", "x: gone")), "x: gone"),
        (lambda _: (_ for _ in ()).throw(StoreError("T3 Code's store is locked")), "is locked"),
        (lambda _: (_ for _ in ()).throw(ChantierError(f"read {SECRET}")), UNREAD),
    ],
)
def test_every_unpriced_cause_names_what_failed_with_no_path_or_id(
    tmp_path: Path, source: Callable[[Path], None], cause: str
) -> None:
    """The cause a record, `batch-NN.md` and the `Spent:` lines keep; the refusal keeps it all."""
    with pytest.raises(ChantierError) as raised:
        source(tmp_path)
    refusal = Unpriceable("batch-01", raised.value)
    assert cause in refusal.cause, refusal.cause
    for secret in (SECRET, "uuid-made-up", str(tmp_path), tmp_path.as_posix(), "Users"):
        assert secret not in refusal.cause, refusal.cause
    assert str(raised.value) in str(refusal)  # the session's refusal keeps the full text


def _unread_meta(tmp: Path) -> None:
    _corrupt(GOOD, "", "chantier:coder")(tmp)  # a good subagent, then its metadata unreadable
    (tmp / "uuid-made-up-0001" / "subagents" / "agent-uuid-made-up-0002.meta.json").write_text(
        "{", encoding="utf-8"
    )
    session_costs(tmp / "uuid-made-up-0001.jsonl", scope=Scope("foreman"))


def _yaml_gone(_: Path) -> None:
    def fail(*_: object) -> None:
        raise OSError("denied")

    with pytest.MonkeyPatch.context() as m:
        m.setattr(pricing, "read_playbook", fail)
        pricing.price_table(cast(Repo, None), "claude")


@pytest.mark.parametrize("source", [_unread_meta, _yaml_gone])
def test_a_read_that_stopped_the_command_still_stops_it(
    tmp_path: Path, source: Callable[[Path], None]
) -> None:
    """No pricing error: as before, it stops `pause`, the budget check and `close` alike."""
    with pytest.raises((OSError, ValueError)) as raised:
        source(tmp_path)
    assert not isinstance(raised.value, ChantierError)


@pytest.mark.parametrize("public", [False, True])
def test_the_site_manager_read_keeps_a_price_table_error_outside_an_unpriced_close(
    public: bool,
) -> None:
    """Only `close --unpriced` (`public`) takes an invalid price table as a cause, with no path;
    elsewhere it stops the command, as it always did."""
    d = cast(BatchRecord, SimpleNamespace(host="claude"))
    bad = ChantierError(f"bad key in {SECRET}", public="chantier.yaml is not valid")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(chief_mod, "chief_sessions", lambda _: ["uuid-made-up-0001"])
        m.setattr(chief_mod, "price_table", lambda *_: (_ for _ in ()).throw(bad))
        if public:
            assert chief_mod.chief_read(cast(Repo, None), d, public=True) == bad.public
        else:
            with pytest.raises(ChantierError) as raised:
                chief_mod.chief_read(cast(Repo, None), d)
            assert raised.value is bad


def test_the_site_manager_cause_of_an_unpriced_close_has_no_path(tmp_path: Path) -> None:
    """A Site Manager transcript that cannot be read: its cause with no path on the unpriced
    close, the full text elsewhere."""
    d = cast(BatchRecord, SimpleNamespace(host="claude", created=""))
    repo = cast(Repo, SimpleNamespace(session_root=tmp_path / "proj"))
    with pytest.MonkeyPatch.context() as m:
        m.setattr(chief_mod, "chief_sessions", lambda _: ["uuid-made-up-0001"])
        m.setattr(chief_mod, "price_table", lambda *_: None)
        m.setattr(chief_mod, "_claimed_windows", lambda *_: None)
        public = chief_mod.chief_read(repo, d, public=True)
        assert public == "the Site Manager transcript is not found", public
        assert "uuid-made-up-0001" in str(chief_mod.chief_read(repo, d))
