"""The surface watch's world: a surface of two projects, `alpha` and `beta`, a fake board that
serves what the real one serves for "All projects", and a watch driven by a clock."""

from __future__ import annotations

import json
from typing import Any

import pytest
from api_client import settled
from conftest import Surface
from forge_world import crs_of, write_batch
from watch_fakes import FakeBoard, entry

from chantier.board import overview
from chantier.board.context import Context
from chantier.board.key import KeyFile, key_path, load_or_create
from chantier.board.projects import open_projects
from chantier.board.seats import Seats
from chantier.clients.tui.link import Event, Linked
from chantier.core import surface as surfaces
from chantier.forge import times as forge_times
from chantier.forge.watch import EVENTS, IDLE
from chantier.forge.watch_reads import Rules
from chantier.forge.watch_surface import SurfaceWatch

T = "2026-11-20T10:00:00Z"
SESSION = "chief-1"
NOT_DUE = "stack-ready-to-merge (delivery final, not due; to come: CR-2)"
MERGE = "is ready to merge"
# as a batch records it at its opening: with none, each board read parses the shipped defaults again
TIMING = {"general": {}, "columns": {"session": {"steering_wake": {"value": 600}}}}


def batch_crs(state: str = "working", **first: Any) -> list[dict[str, Any]]:
    crs = crs_of("alpha", state)
    crs[0].update(first)
    return crs


def batch_ask(n: int, text: str, read: str | None = None) -> dict[str, Any]:
    return {"id": f"A-{n}", "text": text, "sent": T, "read": read}


class Surface2:
    """`alpha` and `beta`, their batches as each test writes them, served by one board."""

    def __init__(self, surface: Surface, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = surface.root
        for name in ("alpha", "beta"):
            (self.root / "projects" / name / "changes").mkdir(parents=True)
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SESSION)
        monkeypatch.setenv("CHANTIER_HOST", "claude")
        projects = open_projects()
        load_or_create(projects.home)
        key = KeyFile(key_path(projects.home))
        self.ctx = Context(projects, key, Seats(projects), "t", lambda: None, None)

    def batch(self, crs: list[dict[str, Any]] | None = None, **fields: Any) -> None:
        name = fields.pop("name", "alpha")
        project = self.root / "projects" / name
        write_batch(project, "running", batch_crs() if crs is None else crs)
        path = project / "changes" / "4-batch" / "batch.json"
        data = json.loads(path.read_text(encoding="utf-8")) | {"timing": TIMING} | fields
        path.write_text(json.dumps(data), encoding="utf-8")

    def close(self, *crs: str) -> None:
        """What `close` leaves of alpha: the record, and no batch folder's file."""
        changes = self.root / "projects" / "alpha" / "changes"
        (changes / "4-batch" / "batch.json").unlink()
        records = changes / "5-archives" / "batches"
        records.mkdir(parents=True, exist_ok=True)
        record = {"batch": "batch-01", "state": "closed", "crs": [{"cr": c} for c in crs]}
        (records / "batch-01.json").write_text(json.dumps(record), encoding="utf-8")

    def data(self) -> dict[str, Any]:
        settled(self.ctx)
        return overview.board_data(self.ctx)

    def watch(
        self,
        running: bool = True,
        start: bool = False,
        await_batch: tuple[str, str | None] | None = None,
        **kw: Any,
    ) -> SurfaceWatch:
        board = SurfaceBoardFake(self, entry() if running else None, **kw)
        home = surfaces.home(self.root)
        w = SurfaceWatch(home, Rules([], 0.0, None, False), board, start, await_batch)
        self.board = board
        return w


class SurfaceFeed:
    def __init__(self, surface: Surface2, pid: int) -> None:
        self.surface, self.sent, self.linked, self.pid = surface, "", False, pid

    def drain(self) -> list[Any]:
        out: list[Any] = [] if self.linked else [Linked("ws", pid=self.pid)]
        self.linked = True
        data = self.surface.data()
        seen = json.dumps(data["projects"], sort_keys=True, default=str)
        if seen != self.sent:
            self.sent = seen
            out.append(Event("board", "board", data, None))
        return out

    def close(self) -> None:
        pass


class SurfaceBoardFake(FakeBoard):
    def __init__(self, surface: Surface2, running: Any, **kw: Any) -> None:
        super().__init__(surfaces.home(surface.root), running, **kw)
        self.surface = surface

    def link(self, entry: dict[str, Any], key: str, project: str, after: int) -> Any:
        return SurfaceFeed(self.surface, entry["pid"])


class Run:
    """A started watch driven by a clock; `told()` is the next block's event lines."""

    def __init__(self, w: SurfaceWatch) -> None:
        self.w, self.now = w, 0.0
        self.start = w.start()

    def told(self) -> list[str]:
        quiet = forge_times.quiet_s()
        self.now += quiet + 1
        first = self.w.poll(self.now)
        self.now += quiet + 1
        reason = first or self.w.poll(self.now)
        if reason not in (EVENTS, IDLE):  # `IDLE`: told as the watch ends, no work left open
            assert reason is None, (reason, self.w.end and self.w.end.line)
            return []
        return (self.w.tell(self.now) if reason == EVENTS else self.w.lines(reason))[:-1]
