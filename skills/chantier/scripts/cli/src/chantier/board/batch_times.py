"""`batch.times`: a closed batch's CRs' times, by the first source each CR has: the record's own
`times` (`record`), the archived `STATUS.json`'s dated steps (`archive`), the record's `shipped`
and `ended` (`record_dates`), or nothing (`none`). It only reads. The answer is kept with the
print of the state it was read at, so no file is read again while the planning folder does not
change.

Only times, states, step names, round numbers and a result word of a fixed list leave here: a
step's note and the rest of a `STATUS.json` (agent, paths, a gate's sentence) never do."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

from chantier.board import reads
from chantier.board.status_steps import MISSING, UNREADABLE, read_steps
from chantier.core import clock
from chantier.core.repo import RECORDS

if TYPE_CHECKING:
    from chantier.board.context import Context
    from chantier.board.projects import Project

# The words a step's verdict may be given as; the longest first, so `NOT VERIFIED` is not read as
# a word it contains.
RESULTS = (
    "NOT VERIFIED",
    "VERIFIED",
    "carried",
    "exempt",
    "stopped",
    "waived",
    "moved",
    "fail",
    "pass",
)
RECORD, ARCHIVE, DATES, NONE = "record", "archive", "record_dates", "none"
_BATCH = re.compile(r"batch-\d+")
_ROUND = re.compile(r"Round (\d+)")
_SEGMENT, _ROUNDS, _RUN, _STEP = (
    ("state", "from", "to"),
    ("n", "coder_at", "inspector_at", "study"),
    ("start", "end", "result"),
    ("kind", "round", "start"),
)


def _dated(at: Any) -> str | None:
    if not isinstance(at, str):
        return None
    try:
        clock.parse(at)
    except ValueError:
        return None
    return at


def _pick(item: Any, keys: tuple[str, ...]) -> dict[str, Any]:
    return {k: item[k] for k in keys if k in item} if isinstance(item, dict) else {}


def _list(found: Any) -> list[Any]:
    return found if isinstance(found, list) else []


def _record_times(times: dict[str, Any]) -> dict[str, Any]:
    """The record's `times` again through the whitelist: the key set is the one `close` writes."""

    def listed(key: str) -> list[Any]:
        return _list(times.get(key))

    return {
        "segments": [_pick(s, _SEGMENT) for s in listed("segments")],
        "rounds": [_pick(r, _ROUNDS) for r in listed("rounds")],
        "verifier_at": _dated(times.get("verifier_at")),
        "verdict": result_word(times.get("verdict")),
        "verdict_at": _dated(times.get("verdict_at")),
        "runs": [
            {
                **_pick(r, _RUN),
                "steps": [_pick(s, _STEP) for s in _list(r.get("steps"))],
            }
            for r in listed("runs")
            if isinstance(r, dict)
        ],
    }


def result_word(verdict: Any) -> str | None:
    """The word a step's verdict starts with, when it is one of `RESULTS`; any other text gives
    none (a gate's verdict can hold a whole sentence)."""
    text = verdict.strip() if isinstance(verdict, str) else ""
    for word in RESULTS:
        if text.startswith(word) and not text[len(word) :][:1].isalnum():
            return word
    return None


def _round_of(name: Any) -> int | None:
    found = _ROUND.fullmatch(name) if isinstance(name, str) else None
    return int(found[1]) if found else None


def dated_steps(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The dated steps that are not notes: `name`, `at`, `round` and `result` of each."""
    out = []
    for s in steps:
        at = _dated(s.get("at"))
        name = s.get("name")
        if at is None or not isinstance(name, str) or name == "Note":
            continue
        out.append(
            {
                "name": name,
                "at": at,
                "round": _round_of(name),
                "result": result_word(s.get("verdict")),
            }
        )
    return sorted(out, key=lambda s: s["at"])  # in time, whatever the file's order


def _entry(store: Any, c: dict[str, Any]) -> dict[str, Any]:
    base = {"cr": c.get("cr"), "shipped": _dated(c.get("shipped")), "ended": _dated(c.get("ended"))}
    times = c.get("times")
    if isinstance(times, dict):
        return {**base, "source": RECORD, "file": None, "times": _record_times(times)}
    steps, read = read_steps(store, c.get("archive"))
    dated = dated_steps(steps)
    if dated:
        merged = next((s["at"] for s in dated if s["name"] == "Merged"), None)
        return {
            **base,
            "source": ARCHIVE,
            "file": read,
            "ended": base["ended"] or merged,
            "steps": dated,
        }
    source = DATES if base["shipped"] or base["ended"] else NONE
    return {**base, "source": source, "file": read}


def _build(project: Project, batch: str) -> dict[str, Any] | None:
    store = project.repo.store
    rel = f"{RECORDS.as_posix()}/{batch}.json"
    with store.reading():
        try:
            if not store.is_file(rel):
                return None
            record = json.loads(store.read_text(rel))
        except (OSError, ValueError):
            return None
        if not isinstance(record, dict) or record.get("state") != "closed":
            return None
        crs = [_entry(store, c) for c in record.get("crs") or [] if isinstance(c, dict)]
    return {
        "batch": batch,
        "opened": _dated(record.get("opened")),
        "closed": _dated(record.get("closed")),
        "crs": crs,
        "files_missing": sum(c["file"] == MISSING for c in crs),
        "unreadable": sum(c["file"] == UNREADABLE for c in crs),
    }


def answer(ctx: Context, project: Project, batch: str) -> dict[str, Any] | None:
    """The batch's answer, or None for a batch that is unknown or not closed."""
    if not _BATCH.fullmatch(batch):
        return None
    _, print_ = reads.state_of(ctx, project, ask=False)
    kept = ctx.batch_times.get(project.id)
    if not kept or kept[0] != print_:
        kept = (print_, {})
        ctx.batch_times[project.id] = kept
    if batch not in kept[1]:
        found = _build(project, batch)
        if found is None:
            return None
        kept[1][batch] = found
    return {**kept[1][batch], "now": clock.now()}
