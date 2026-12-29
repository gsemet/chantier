"""The JSON records chantier keeps, as pydantic models.

One model per record: `batch.json` (with its settings and CR entries), an `events.jsonl` line,
`seat.json`, `.long-gate.run` and `restored.json`. Every model keeps the keys it does not
declare (`extra="allow"`) and is written with the keys that were set only, so a key this version
does not know survives a read and a write, and an absent key stays absent."""

from __future__ import annotations

import contextlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import Field, ValidationError, field_validator

from chantier.core import newer_data
from chantier.core.driver_record import DriverFigures
from chantier.core.errors import ChantierError
from chantier.core.files import rel_in
from chantier.core.handover_record import Handover
from chantier.core.no_pr_record import NoPr
from chantier.core.places import Place
from chantier.core.record_base import Record
from chantier.core.release_records import Carry, ReleaseGrant

if TYPE_CHECKING:
    from chantier.store import PlanStore

DEFAULT_MAX_ROUNDS = 3
SUMMARY_FILE = "summary.json"
SUMMARY_SCHEMA = 1
TITLE_MAX = 72
SUMMARY_MAX = 300
GROUP_MAX = 60
LABEL_PATTERN = r"[a-z0-9][a-z0-9-]{0,23}"
TRACKERS = ("github", "gitlab", "jira")
ORIGIN_KINDS = ("verbal", *TRACKERS)


def _link(url: str | None) -> str | None:
    """A link only for an http(s) URL; anything else is not one."""
    return url if url and re.match(r"https?://", url) else None


class BatchSettings(Record):
    default_branch: str | None = None
    remote: str | None = None
    max_rounds: int = DEFAULT_MAX_ROUNDS


class GateWaiver(Record):
    """A long gate the user waived for a CR, as the order that recorded it says."""

    order: str
    scope: str
    note: str = ""
    follow_up: str | None = None


class Lease(Record):
    """A Driver's hold on its unit (a CR, the stack, a QA order), local to this machine: its
    number, when it was taken and last renewed, when it expires, and when it ended."""

    n: int
    taken: str
    renewed: str
    expires: str
    ended: str | None = None
    suspended: str | None = None  # since when a handover (`suspended_by`) holds it
    suspended_by: str | None = None


TRASH = "6-trash"  # where `order drop --note trash` sends a CR, and where an older drop went


class CrEntry(Record):
    """A CR of the batch, as `batch.json` lists it."""

    id: str
    title: str = ""
    kind: str = "change"
    study_pr: bool = False  # a study whose specification says `pr: yes`: it ends with a PR
    status: str = "queued"
    order: int = 0
    path: str | None = None
    specification: str = "03-change-spec.md"
    round: int = 0
    agent: str | None = None
    pr: str | None = None
    pr_draft: bool | None = None  # the forge's draft state, as whoever changed it recorded it
    # the PR's base on the forge, as `ship` last read it; None: never read, or the last read failed
    pr_base: str | None = None
    head: str | None = None
    branch: str = ""
    worktree: str = ""
    # the machine that holds the CR (absent: the main one) and, per name that held it, where
    environment: str | None = None
    environment_wait: dict[str, Any] | None = None  # `take --later`: environment, why, full
    places: dict[str, Place] = Field(default={})
    notes: list[str] = Field(default=[])
    updated: str | None = None
    after: list[str] = Field(default=[])
    fix_for: str | None = None
    blocked_reason: str | None = None
    cost_usd: float | None = None
    cost_unpriced: dict[str, int] = Field(default={})
    released: str | None = None
    drafts: list[str] = Field(default=[])
    merged_at: str | None = None
    merged_pr: str | None = None
    archive_stamp: str | None = None
    archive_seen: bool | None = None
    procedure: str | None = None
    approvals: list[str] = Field(default=[])
    rounds: int | None = None
    attempts: int = 0
    stacked: bool = False
    # the branch a CR started on at its first `take`, fixed there: in a stack batch the nearest
    # earlier CR with a PR, not seen merged on the forge, when that CR was handed back ready at
    # the first take (none for a CR with an open dependency); a taken stack CR with no live
    # `start_on` is on its highest open dependency's branch, else on the default branch, until
    # the stack driver places it; in a series batch the open series predecessor's (see
    # `start_on_for`; the series clause of `rails.out_of_order` reads it)
    start_on: str | None = None
    # the id of the `order hold` on this CR (out of the order and slots: live, or ready in a stack)
    held: str | None = None
    # the time the Foreman parked this CR (`park`): it waits on something outside the batch, in
    # `blocked`, out of the slots, the stack and the series order; None when not parked
    parked: str | None = None
    # where the CR went when `order drop` took it out of the batch: `6-trash`, `3-ready` (the next
    # batch) or `2-backlog/P<n>` (an older record may hold `1-inbox`); None for a CR never
    # dropped, and for a dropped one of an older record (read as trash)
    left_to: str | None = None
    gate_waiver: GateWaiver | None = None
    no_pr: NoPr | None = None  # handed back with `--no-pr`: the CR opens no PR
    phase: str | None = None  # the step its Driver is at (`chantier phase`)
    phase_detail: str | None = None
    phase_at: str | None = None
    lease: Lease | None = None
    handover: Handover | None = None  # set while the user has taken the CR over
    # what the CR waits for, as typed facts (`core/waits.py`); local, with the rest of the entry
    waits: list[dict[str, Any]] = Field(default=[])
    # a release CR's own grant, what it did that cannot be undone (each `go`, its merged PR, each
    # publication), and the user's words when it was abandoned; `carries` marks a CR that stands
    # on a release abandoned or leaving unmerged (`core/releases.py`)
    grant: ReleaseGrant | None = None
    release_actions: list[str] = Field(default=[])
    abandoned: str | None = None
    carries: list[Carry] = Field(default=[])

    def moved_to(self) -> str | None:
        """The folder a dropped CR went to when it is the backlog or the next batch
        (`2-backlog/P<n>`, `3-ready`; an older record may hold `1-inbox`); None for a CR not
        dropped, and for one in the trash (or dropped by an older record, with no `left_to`)."""
        if self.status == "cancelled" and self.left_to and self.left_to != TRASH:
            return self.left_to
        return None

    def shown_pr(self) -> str | None:
        """The PR to show: the open one, else the release PR `order merged` recorded, else None."""
        return _link(self.pr) or _link(self.merged_pr)

    def clear_phase(self) -> None:
        """No step: a new Driver starts, or the CR is handed back."""
        for name in ("phase", "phase_detail", "phase_at"):
            self.unset(name)


class OrderRecord(Record):
    """An order of the user, as `batch.json` keeps it until the Foreman ends it."""

    id: str
    kind: str
    cr: str = "-"
    note: str = ""
    sent: str | None = None
    done: str | None = None
    applied: bool | None = None
    agent: str | None = None
    fix_for: str | None = None
    follow_up: str | None = None
    release: bool = False
    lease: Lease | None = None
    driven: bool = False  # a QA driver was recorded: the next `agents set O-k <agent>` restarts


class AskRecord(Record):
    """What the Foreman had to tell the Chief of Staff."""

    id: str
    text: str = ""
    sent: str | None = None
    read: str | None = None


class ClaimRecord(Record):
    """A steering transcript, from the time it claimed the batch."""

    transcript: str
    since: str | None = None
    host: str | None = None  # the stint's host; None reads as the batch's


class BatchRecord(Record):
    """A `batch.json`."""

    id: str = ""
    version: str | None = None
    created: str | None = None
    status: str = "running"
    host: str = ""
    mode: str | None = None
    delivery: str | None = None  # a stack's: `continuous-stack` (absent reads so) or `final`
    slots: int = 4
    budget_usd: float | None = None
    spent_usd: float | None = None
    spent_at: str | None = None  # UTC time of the last write of spent_usd
    unpriced: dict[str, int] = Field(default={})
    foreman: str | None = None
    foreman_epoch: int = 0
    foreman_transcript: str | None = None
    foreman_transcripts: list[str] = Field(default=[])
    foreman_claims: list[ClaimRecord] = Field(default=[])
    steering: str | None = None
    chief_transcript: str | None = None
    chief_transcripts: list[str] = Field(default=[])
    stack_agent: str | None = None
    stack_lease: Lease | None = None
    heartbeat: str | None = None
    heartbeat_stopped: str | None = None
    settings: BatchSettings | None = None
    orders: list[OrderRecord] = Field(default=[])
    asks: list[AskRecord] = Field(default=[])
    crs: list[CrEntry] = Field(default=[])
    release: ReleaseGrant | None = None
    playbook: dict[str, Any] | None = None
    timing: dict[str, Any] | None = None
    escalation: dict[str, Any] | None = None
    effort: dict[str, Any] | None = None  # none recorded: no effort
    paused: str | None = None
    summary: list[str] = Field(default=[])
    closing: bool = False
    driver_figures: list[DriverFigures] = Field(default=[])  # of the Drivers elsewhere


class EventRecord(Record):
    """A line of `events.jsonl`. What else it says depends on its kind (`head`, `result`, `note`,
    ...): those keys read as attributes, and as None where the line does not have them."""

    t: str
    actor: str
    kind: str
    cr: str | None = None
    phase: str | None = None

    if TYPE_CHECKING:

        def __getattr__(self, name: str) -> Any: ...

    else:

        def __getattr__(self, name: str) -> Any:
            if name.startswith("_"):
                return super().__getattr__(name)
            return (self.__pydantic_extra__ or {}).get(name)


class SeatRecord(Record):
    """`seat.json`: the Chief of Staff session of the repository."""

    session: str | None = None
    transcript: str | None = None
    env: str | None = None
    title: str | None = None
    link: str | None = None
    build: str | None = None  # the dev mode's build (`state.build_source()`) of the session's CLI


class RunRecord(Record):
    """`.long-gate.run`: what the running long gate is."""

    cr: str = ""
    run: str = ""
    head: str = ""
    log: str = ""
    command: str = ""
    name: str | None = None  # the long gate's name in chantier.yaml, when the command has one
    pg: int | None = None
    base: str | None = None


class RestoredRecord(Record):
    """`restored.json`: the highest number `restore` took off a folder."""

    last_number: int


class Origin(Record):
    """Where a CR's request came from: a tracker's issue, or a verbal request in the chat."""

    kind: str
    ref: str | None = None
    url: str | None = None

    @field_validator("kind")
    @classmethod
    def _known_kind(cls, value: str) -> str:
        if value not in ORIGIN_KINDS:
            raise ValueError(f"origin kind {value!r} is not one of {', '.join(ORIGIN_KINDS)}")
        return value


class CrSummary(Record):
    """A CR's `summary.json`: the condensed fields an agent keeps, and the checksums of the
    covered Markdown files at the time it did. `schema` is read through `schema_version`, a
    name that does not shadow pydantic's own."""

    schema_version: int = Field(default=SUMMARY_SCHEMA, alias="schema")
    title: str | None = None
    summary: str | None = None
    origin: Origin | None = None
    labels: list[str] = Field(default=[])
    group: str | None = None
    sources: dict[str, str] = Field(default={})
    summarized: str | None = None

    def to_data(self) -> dict[str, Any]:
        """The record as JSON data, `schema` under its own name."""
        return self.model_dump(mode="json", exclude_unset=True, by_alias=True)


def read_batch_json(store: PlanStore, path: Path) -> BatchRecord:
    """A `batch.json`, in today's words. Nothing is written here; the next write through
    `Batch` stores the new words."""
    try:
        text = store.read_text(rel_in(store.root, path))
    except OSError as e:  # named, never read as "no batch"
        raise ChantierError(f"{path} cannot be read: {e}") from e
    try:
        data = json.loads(text)
    except ValueError as e:  # named, never read as "no batch"
        raise ChantierError(f"{path} is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        return BatchRecord()
    newer_data.note_version(data.get("version"), "batch.json was written by chantier")
    try:
        return BatchRecord.model_validate(data)
    except ValidationError as e:
        if any(err["loc"][:1] == ("settings",) for err in e.errors()):
            raise ChantierError("invalid batch settings; refusing to run") from e
        raise ChantierError(f"{path} is not a valid batch record: {e}") from e


# The statuses a live Driver owns; the others are queued, ready, blocked, cancelled, merged.
# A batch is running or paused (a closed batch has no folder).
LIVE = {"working"}


def chief_sessions(d: BatchRecord) -> list[str]:
    """Every session that was the batch's Chief of Staff, the current one last; an old batch has
    only `chief_transcript`."""
    return list(d.chief_transcripts or ([d.chief_transcript] if d.chief_transcript else []))


def round_limit(d: BatchRecord, c: CrEntry) -> int:
    """The batch's limit, or the one the user granted this CR (`order rounds`)."""
    return c.rounds or (d.settings or BatchSettings()).max_rounds


def read_restored_number(store: PlanStore, path: Path) -> int:
    """What `restore` last took off a folder; 0 when there is none or it cannot be read."""
    try:
        return RestoredRecord.model_validate_json(
            store.read_text(rel_in(store.root, path))
        ).last_number
    except (OSError, ValueError):
        return 0


def restored_bytes(number: int) -> bytes:
    """`restored.json`'s bytes, LF line ending, as `restore` and `order drop` write them."""
    return (json.dumps(RestoredRecord(last_number=number).to_data()) + "\n").encode("utf-8")


def read_events(store: PlanStore, folder: Path) -> list[EventRecord]:
    """The batch's `events.jsonl`, in order; a half-written last line is skipped."""
    return [e for _, e in numbered_events(store, folder)[0]]


def numbered_events(store: PlanStore, folder: Path) -> tuple[list[tuple[int, EventRecord]], int]:
    """The events by line number from 1 (the event sequence); a half-written line is skipped."""
    rel = rel_in(store.root, folder / "events.jsonl")
    lines = store.read_text(rel).splitlines() if store.exists(rel) else []
    out = []
    for n, line in enumerate(lines, start=1):
        with contextlib.suppress(ValueError):
            out.append((n, EventRecord.model_validate_json(line)))
    return out, len(lines)
