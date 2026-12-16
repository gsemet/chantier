"""The watcher's net (CR-535): when the forge reader may have missed a merge, the watcher asks the
server it links to for one read of its batch's PRs (`prs.get`, through `Board.prs`, project = this
project, no batch id, a wait of `WAIT_S`, no retry) and prints what it shows: one `FORGE_CHECK`
line per PR merged on the forge that the record does not hold, of a CR it holds open, that no
line this run received or a check of this run printed; one `FORGE_NOT_MADE` line when the read
cannot be made, its forge read failed, or a PR's link no connector reads (the other rows still
told); nothing else (an answer's `skipped:` error, events the server set aside, still tells its
rows). It reads no forge and no journal file,
appends nothing and records nothing (the server's own read leaves its `merged@1` line, as the
PRs page's does).

When: always at the `IDLE` end; at a `--stream` telling and at an `events.wake_every` wake only
while the forge reader is idle or its last read of the project is absent or stale
(`lines.stale_at`), and
no sooner than `events.wake_every` (at least the stale bound) after the watcher's start (its first
poll) or its last check, so a forge reader the watcher's own link wakes has its cycles to read
first."""

from __future__ import annotations

from typing import Any

from chantier import connectors
from chantier.core.ended import ENDED
from chantier.core.no_pr import holds_no_place
from chantier.core.repo import Repo
from chantier.forge import autostart, journal
from chantier.forge import times as forge_times
from chantier.forge.feed import Board
from chantier.forge.lines import STALE_CYCLES, merged_then, stale_at
from chantier.forge.watch_lines import FORGE_CHECK, FORGE_NOT_MADE

WAIT_S = 30.0  # the server answers within this, else the check is not made (taken for the owner)
OK = 200
EPOCH = " --epoch <n>"
UNREAD = connectors.UNCLAIMED.split("{link}", 1)[0]  # a link no connector reads
ROW = frozenset({"cr", "pr", "why", "merged_at", "merged_into", "landed_with"})  # what it reads


class Net:
    """One watcher's checks: when the last was made, the merges this run already told, and the
    lines held for the next block or end line."""

    def __init__(self) -> None:
        self.at: float | None = None  # the last check, else none yet: the watcher's start
        self.told: set[tuple[str, str]] = set()  # (cr, pr) of the merges told in this run
        self.held: list[str] = []  # merges found, printed with the next block or end line
        self.failed: str | None = None  # the last `not made` line, held the same way

    def saw(self, lines: list[dict[str, Any]]) -> None:
        """The `merged@1` lines this watcher tells: a check does not tell them again."""
        for e in lines:
            if e.get("type") == "merged@1" and isinstance(e.get("cr"), str):
                self.told.add((e["cr"], str(e.get("pr"))))

    def due(
        self, board: Board, repo: Repo, now: float, every: float, started: float | None
    ) -> bool:
        """At a telling or a wake: the forge reader idle or its read of this project absent or
        stale, and
        no check, nor the watcher's start (`started`, its first poll), within `every` (at least
        the stale bound)."""
        spacing = max(every, STALE_CYCLES * forge_times.cycle_s())
        since = self.at if self.at is not None else started
        if since is not None and now - since < spacing:
            return False
        return stale_at(repo, board.reader(repo.git_dir)) is not None

    def ask(self, board: Board, repo: Repo, project: str, now: float) -> None:
        """One check; its lines are held (`take`)."""
        self.at = now
        found = board.recorded(repo.git_dir)
        if found is None:
            self.failed = FORGE_NOT_MADE.format(why="no live recorded server")
            return
        entry, key = found
        where = f"{entry.get('host')}:{entry.get('port')}"
        try:
            status, body = board.prs(entry, key, project, WAIT_S)
        except TimeoutError:
            self.failed = FORGE_NOT_MADE.format(why=f"the server at {where} did not answer in 30 s")
            return
        except (OSError, ValueError) as e:
            said = " ".join(str(e).split()) or type(e).__name__
            self.failed = FORGE_NOT_MADE.format(why=f"the server at {where} did not answer: {said}")
            return
        why, rows = _rows(status, body)
        self.failed = FORGE_NOT_MADE.format(why=why) if why is not None else None
        self.held += self._merges(repo, rows)

    def _merges(self, repo: Repo, data: dict[str, Any]) -> list[str]:
        """The lines of the answer's rows `why: merged`, of CRs the record holds open, not told."""
        d = autostart.open_record(repo)
        crs = d.crs if d is not None else []
        ended = {c.id for c in crs if c.status in ENDED or holds_no_place(c)}
        out: list[str] = []
        if not data.get("rows"):
            return out
        for e in journal.merged_events(str(data["batch"]), data["rows"]):
            mark = (str(e["cr"]), str(e["pr"]))
            if mark in self.told or e["cr"] in ended:
                continue
            self.told.add(mark)
            at = e.get("merged_at") or "an unknown time"
            then = merged_then(e, EPOCH)
            into = merged_into(e)
            out.append(FORGE_CHECK.format(cr=e["cr"], pr=e["pr"], at=at, into=into, then=then))
        return out

    def take(self) -> list[str]:
        """The lines held, emptied."""
        out = [*self.held, *([self.failed] if self.failed else [])]
        self.held, self.failed = [], None
        return out

    def waiting(self) -> bool:
        return bool(self.held or self.failed)


def merged_into(e: dict[str, Any]) -> str:
    """Where a `merged@1` event's PR went, as `schemas.merged_text` words it: `into <base>`, or
    `into <cr>'s branch`, with `, landed with <cr> at <t>` once that branch landed."""
    if e.get("into_cr") and e.get("landed_with"):
        return (
            f"into {e['into_cr']}'s branch, landed with {e['landed_with']} at {e.get('landed_at')}"
        )
    if e.get("into_cr"):
        return f"into {e['into_cr']}'s branch"
    return f"into {e.get('into')}"


def _rows(status: int, body: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """Why the check is not made, or not for every PR (a refusal, the forge read failed, a link
    no connector reads), else None; and the rows it can tell. A batch it does not show (none in
    `4-batch/`, or a closed one) gives no rows; a refusal or a failed forge read none either (its
    rows are the last good read's). `prs.answer`'s `error` is one of: the forge read's error,
    `connectors.UNCLAIMED` (the other rows read) or `journal.skipped`'s (events set aside, the
    rows read): the last two keep their rows, and a `skipped:` error is no check not made."""
    if status != OK or not body.get("ok"):
        said = body.get("error") or f"HTTP {status}"
        return f"the server refused: {' '.join(str(said).split())}", {}
    found = body.get("data")
    data: dict[str, Any] = found if isinstance(found, dict) else {}
    if not data.get("batch") or data.get("closed"):
        return None, {"batch": None, "rows": []}
    error = " ".join(str(data.get("error") or "").split())
    rows = [r for r in data.get("rows") or [] if isinstance(r, dict) and r.keys() >= ROW]
    told = {"batch": data["batch"], "rows": rows}
    if not error or error.startswith(journal.SKIPPED):
        return None, told
    if error.startswith(UNREAD):
        return error, told
    return f"the forge read failed: {error}", {}
