"""The surface's slots: the refusal a `take` gets, the ranking of the projects, the reservations
and the line that wakes the entitled project, on hand-made projects of one planning surface."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import FROM_AGENTS_MD

from chantier.commands import surface_told
from chantier.core import clock, surface_slots, surface_words
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.core.surface_batches import open_record

NOW = "2030-01-01T10:00:00Z"
WORKING = {"id": "CR-1", "status": "working"}


def _crs(held: int, queued: int) -> list[dict[str, Any]]:
    held_crs = [{"id": f"CR-{i}", "status": "working", "order": i} for i in range(1, held + 1)]
    more = [
        {"id": f"CR-{i}", "status": "queued", "order": i}
        for i in range(held + 1, held + queued + 1)
    ]
    return held_crs + more


def _write_batch(root: Path, name: str, held: int, queued: int, slots: int) -> None:
    folder = root / "projects" / name / "changes" / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    record = {
        "id": f"batch-{name}",
        "status": "running",
        "steering": "foreman",
        "slots": slots,
        "created": "2030-01-01T08:00:00Z",
        "crs": _crs(held, queued),
    }
    (folder / "batch.json").write_text(json.dumps(record))


def _surface(tmp_path: Path, limit: int | None, batches: dict[str, tuple[int, int, int]]) -> Path:
    """Projects `alpha`, `beta`, `gamma`; `batches` gives per project (held, queued, slots)."""
    (tmp_path / ".git").mkdir()
    if limit is not None:
        (tmp_path / "chantier.yaml").write_text(f"surface:\n  slots: {limit}\n")
    for name in ("alpha", "beta", "gamma"):
        (tmp_path / "projects" / name / "changes" / "4-batch").mkdir(parents=True)
    for name, (held, queued, slots) in batches.items():
        _write_batch(tmp_path, name, held, queued, slots)
    return tmp_path


def _repo(root: Path, own: str) -> Repo:
    folder = root / "projects" / own
    clone = root / "projects" / own / ".repo"
    clone.mkdir(exist_ok=True)
    return Repo(clone, root / ".git", {}, folder, root)


@pytest.fixture(autouse=True)
def _clock() -> Iterator[None]:
    clock.fix(NOW)
    yield
    clock._fixed.clear()


def _reserve_for(root: Path, project: str, until: str) -> None:
    folder = root / ".git" / "chantier"
    folder.mkdir(parents=True, exist_ok=True)
    item = {"project": project, "batch": f"batch-{project}", "cr": "CR-9", "until": until}
    (folder / surface_slots.FILE).write_text(json.dumps({"schema": 1, "reservations": [item]}))


def _refusal(root: Path, own: str) -> str | None:
    d = surface_slots.view(_repo(root, own))
    assert d is None or d.limit
    record, _ = open_record(own, _repo(root, own))
    assert record is not None
    return surface_slots.refusal(_repo(root, own), record, "CR-5")


def test_no_limit_checks_nothing(tmp_path: Path) -> None:
    root = _surface(tmp_path, None, {"alpha": (3, 2, 3), "beta": (3, 2, 3)})
    assert _refusal(root, "alpha") is None
    assert surface_words.status_lines(_repo(root, "alpha"), _read(root, "alpha")) == []


def _read(root: Path, name: str) -> Any:
    record, _ = open_record(name, _repo(root, name))
    return record


@pytest.mark.parametrize(
    ("limit", "reserved_for", "expected"),
    [
        (
            4,
            None,
            "no surface slot for CR-5: the surface runs 4 of its 4 workers (alpha 2, beta 2)",
        ),
        (3, None, "no surface slot for CR-5: the surface runs 4 workers, above its limit of 3"),
        (5, "beta", "no surface slot for CR-5: the free surface slot is reserved for beta until"),
        (5, "alpha", None),
        (6, "beta", None),
    ],
)
def test_the_refusal_of_a_take(
    tmp_path: Path, limit: int, reserved_for: str | None, expected: str | None
) -> None:
    root = _surface(tmp_path, limit, {"alpha": (2, 2, 3), "beta": (2, 2, 3)})
    if reserved_for:
        _reserve_for(root, reserved_for, clock.after(120))
    got = _refusal(root, "alpha")
    assert (got is None) if expected is None else (got or "").startswith(expected)


def test_a_lapsed_reservation_is_no_refusal(tmp_path: Path) -> None:
    root = _surface(tmp_path, 5, {"alpha": (2, 2, 3), "beta": (2, 2, 3)})
    _reserve_for(root, "beta", clock.after(-1))
    assert _refusal(root, "alpha") is None


def test_the_reserved_project_takes_its_slot_and_uses_the_reservation_up(tmp_path: Path) -> None:
    root = _surface(tmp_path, 5, {"alpha": (2, 2, 3), "beta": (2, 2, 3)})
    _reserve_for(root, "beta", clock.after(120))
    assert _refusal(root, "beta") is None
    with surface_slots.locked(_repo(root, "beta")):
        surface_slots.consume(_repo(root, "beta"))
    assert _refusal(root, "alpha") is None


def test_the_reservation_goes_to_the_least_served_then_the_oldest_take(tmp_path: Path) -> None:
    root = _surface(tmp_path, 5, {"alpha": (2, 1, 3), "beta": (1, 1, 3), "gamma": (1, 1, 3)})
    events = root / "projects" / "gamma" / "changes" / "4-batch" / "events.jsonl"
    events.write_text(json.dumps({"t": "2030-01-01T08:30:00Z", "actor": "foreman", "kind": "take"}))
    beta = root / "projects" / "beta" / "changes" / "4-batch" / "events.jsonl"
    beta.write_text(json.dumps({"t": "2030-01-01T09:30:00Z", "actor": "foreman", "kind": "take"}))
    order = [x.project for x in surface_slots.ranked(surface_slots.loads(_repo(root, "alpha")))]
    assert order == ["gamma", "beta", "alpha"]


def test_a_project_with_nothing_ready_is_passed_over(tmp_path: Path) -> None:
    root = _surface(tmp_path, 5, {"alpha": (2, 1, 3), "beta": (0, 0, 3), "gamma": (3, 1, 3)})
    found = surface_slots.ranked(surface_slots.loads(_repo(root, "alpha")))
    assert [x.project for x in found] == ["alpha"]


def test_a_freed_slot_is_reserved_and_wakes_the_entitled_project_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _surface(tmp_path, 4, {"alpha": (2, 2, 3), "beta": (1, 2, 3)})
    sent: list[tuple[Repo, list[dict[str, Any]]]] = []
    monkeypatch.setattr("chantier.forge.journal.append", lambda r, e, source: sent.append((r, e)))
    monkeypatch.setattr(Repo, "find", classmethod(lambda cls, **kw: _repo(root, "beta")))
    lines = surface_told.freed(_repo(root, "alpha"), 1, "CR-3")
    assert len(lines) == 1 and sent[0][1][0]["type"] == "surface-slot@1"
    assert (
        sent[0][1][0]["project"] == "beta"
        and sent[0][0].project_dir == _repo(root, "beta").project_dir
    )
    assert len(sent) == 1
    again = surface_told.freed(_repo(root, "alpha"), 1, "CR-3")
    assert again == [] and len(sent) == 1  # one reservation per project at a time


def test_a_freed_slot_for_the_own_project_tells_nobody(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _surface(tmp_path, 4, {"alpha": (0, 2, 3), "beta": (3, 2, 3)})
    monkeypatch.setattr("chantier.forge.journal.append", lambda *a: pytest.fail("told"))
    assert surface_told.freed(_repo(root, "alpha"), 1, "CR-3") == []


def test_no_limit_makes_no_reservation(tmp_path: Path) -> None:
    root = _surface(tmp_path, None, {"alpha": (1, 2, 3), "beta": (1, 2, 3)})
    assert surface_told.freed(_repo(root, "alpha"), 1, "CR-3") == []
    assert not (root / ".git" / "chantier" / surface_slots.FILE).exists()


def test_a_limit_that_is_not_a_number_is_a_refusal(tmp_path: Path) -> None:
    root = _surface(tmp_path, None, {"alpha": (1, 2, 3)})
    (root / "chantier.yaml").write_text("surface:\n  slots: many\n")
    with pytest.raises(ChantierError, match="slots"):
        surface_slots.cap(_repo(root, "alpha"))


def test_take_on_a_surface_with_a_limit_says_the_surface_and_refuses_the_full_one(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from batch_helpers import FROM_AGENTS_MD, host  # noqa: PLC0415

    host(monkeypatch, "claude")
    (surface.root / "chantier.yaml").write_text("surface:\n  slots: 1\n")
    where = ("--project", str(surface.project))
    folders = []
    for title in ("Slot one", "Slot two"):
        _, out, _ = chantier(*where, "file", title)
        folder = surface.root / out[0].removeprefix("filed ").split(";")[0]
        (folder / "03-change-spec.md").write_text(f"# {title}\n\nDo it.\n", encoding="utf-8")
        folders.append(folder)
    code, out, err = chantier(*where, "open", *map(str, folders), *FROM_AGENTS_MD, "--slots", 3)
    assert code == 0, err
    data = json.loads((surface.project / "changes" / "4-batch" / "batch.json").read_text("utf-8"))
    one, two = (c["id"] for c in data["crs"])
    monkeypatch.setenv("CHANTIER_BATCH", data["id"])
    assert chantier(*where, "foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
    code, out, err = chantier(*where, "take", one, "--epoch", 1)
    assert code == 0, err
    assert "(1 of 3 slots held, surface 1 of 1)" in out[0]
    code, _, err = chantier(*where, "take", two, "--epoch", 1)
    assert code != 0 and f"no surface slot for {two}: the surface runs 1 of its 1 workers" in err


class Duo:
    """The `demo` project with a real open batch, and `other` with a hand-made one, on one planning
    surface; every command runs in-process through the CLI."""

    def __init__(self, surface: Any, chantier: Any, crs: int, other: tuple[int, int]) -> None:
        self.surface, self.run = surface, chantier
        self.where = ("--project", str(surface.project))
        shutil.copytree(surface.project, surface.root / "projects" / "other")
        _write_batch(surface.root, "other", other[0], other[1], 3)
        folders = []
        for n in range(crs):
            _, out, _ = chantier(*self.where, "file", f"Slot {n}")
            folder = surface.root / out[0].removeprefix("filed ").split(";")[0]
            (folder / "03-change-spec.md").write_text(f"# Slot {n}\n\nDo it.\n", encoding="utf-8")
            folders.append(folder)
        code, _, err = chantier(*self.where, "open", *map(str, folders), *FROM_AGENTS_MD)
        assert code == 0, err
        self.ids = [c["id"] for c in self.record()["crs"]]

    def start(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("CHANTIER_BATCH", self.record()["id"])
        assert self.run(*self.where, "foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0

    def cli(self, *args: object) -> tuple[int, list[str], str]:
        lease = ("--lease", self.run.leases[args[1]]) if args[0] == "handback" else ()
        return self.run(*self.where, *args, *lease)  # type: ignore[no-any-return]

    def record(self) -> dict[str, Any]:
        path = self.surface.project / "changes" / "4-batch" / "batch.json"
        return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]

    def limit(self, n: int) -> None:
        (self.surface.root / "chantier.yaml").write_text(f"surface:\n  slots: {n}\n")

    def reservations(self) -> list[dict[str, Any]]:
        path = self.surface.root / ".git" / "chantier" / surface_slots.FILE
        return json.loads(path.read_text("utf-8"))["reservations"] if path.is_file() else []

    def surface_lines(self, project: str) -> list[dict[str, Any]]:
        path = self.surface.root / "projects" / project / "changes" / "forge-journal.jsonl"
        lines = path.read_text("utf-8").splitlines() if path.is_file() else []
        return [e for e in map(json.loads, lines) if e["type"] == "surface-slot@1"]


def _duo(
    surface: Any,
    chantier: Any,
    monkeypatch: pytest.MonkeyPatch,
    crs: int = 3,
    other: tuple[int, int] = (1, 1),
) -> Duo:
    from batch_helpers import host  # noqa: PLC0415

    host(monkeypatch, "claude")
    duo = Duo(surface, chantier, crs, other)
    duo.start(monkeypatch)
    return duo


def test_every_kind_of_take_is_refused_alike_and_a_resume_is_not_checked(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    duo = _duo(surface, chantier, monkeypatch)
    one, two, three = duo.ids
    assert duo.cli("take", one, "--epoch", 1)[0] == 0
    data = duo.record()
    data["crs"][2]["kind"] = "release"
    (surface.project / "changes" / "4-batch" / "batch.json").write_text(json.dumps(data))
    duo.limit(1)
    above = "the surface runs 2 workers, above its limit of 1 (demo 1, other 1)"
    before = duo.record()
    for args, what in (
        (("take", two, "--epoch", 1), two),
        (("take", three, "--epoch", 1), three),
        (("order", "qa", "--note", "test it"), "a QA driver"),
    ):
        code, _, err = duo.cli(*args)
        assert code != 0 and f"no surface slot for {what}: {above}" in err, err
        assert duo.record() == before
    code, out, _ = duo.cli("access", "claim", two, "--epoch", 1)
    assert code == 0 and any(
        "refused" in x and f"no surface slot for {two}: {above}" in x for x in out
    )
    code, _, err = duo.cli("take", one, "--note", "resume: stuck", "--reclaim", "--epoch", 1)
    assert code == 0, err


@pytest.mark.parametrize(("who", "seconds"), [("other", -60), ("demo", 120)])
def test_a_lapsed_reservation_and_the_reserved_projects_own_take(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch, who: str, seconds: int
) -> None:
    duo = _duo(surface, chantier, monkeypatch)
    duo.limit(3)
    _reserve_for(surface.root, who, clock.after(seconds))
    code, _, err = duo.cli("take", duo.ids[0], "--epoch", 1)
    assert code == 0, err
    assert duo.reservations() == []  # used up, or dropped as lapsed: none made in its place
    assert duo.surface_lines("other") == [] and duo.surface_lines("demo") == []


@pytest.mark.parametrize(
    ("case", "told"),
    [((1, (1, 1), 2), "other"), ((2, (2, 1), 3), None)],
    ids=["another-project-is-entitled", "the-freeing-project-is-entitled"],
)
def test_a_real_hand_back_tells_the_entitled_project_once_and_never_itself(
    surface: Any,
    chantier: Any,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[int, tuple[int, int], int],
    told: str | None,
) -> None:
    """`case`: the CRs demo opens, what `other` holds and has queued, and the surface's limit."""
    crs, other, limit = case
    duo = _duo(surface, chantier, monkeypatch, crs, other)
    duo.limit(limit)
    one = duo.ids[0]
    assert duo.cli("take", one, "--epoch", 1)[0] == 0
    assert duo.surface_lines("other") == [] and duo.surface_lines("demo") == []
    code, _, err = duo.cli("handback", one, "blocked", "why")
    assert code == 0, err
    lines = duo.surface_lines("other")
    assert len(lines) == (1 if told else 0) and duo.surface_lines("demo") == []
    assert [r["project"] for r in duo.reservations()] == [told or "demo"]
    if told:
        assert lines[0]["project"] == "other" and lines[0]["cr"] == "CR-2"


def test_one_sentence_says_why_the_slot_is_idle_in_status_next_and_the_board(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from chantier.board.state import project_state  # noqa: PLC0415

    duo = _duo(surface, chantier, monkeypatch, crs=2, other=(1, 1))
    state = project_state(
        "demo", Repo.find(project=str(surface.project), readonly=True), True, None
    )
    assert state["batch"]["slots"]["surface"] is None and state["batch"]["slots"]["reason"] is None
    assert [c["held_back"] for c in state["batch"]["crs"]] == [None, None]
    duo.limit(1)
    sentence = "the surface runs 1 of its 1 workers (other 1); wait for a hand-back, or the user"
    repo = Repo.find(project=str(surface.project), readonly=True)
    slots = project_state("demo", repo, True, None)["batch"]["slots"]
    assert slots["surface"] == {
        "running": 1,
        "limit": 1,
        "others": {"other": 1},
        "above": False,
        "reserved_for": None,
        "until": None,
    }
    assert sentence in slots["reason"] and slots["reason"].startswith("slots held back: ")
    rows = project_state("demo", repo, True, None)["batch"]["crs"]
    assert [c["held_back"] for c in rows] == [slots["reason"], None]  # the CR `take` would start
    for args in (("status",), ("next", "--epoch", 1)):
        code, out, err = duo.cli(*args)
        assert code == 0 and any(slots["reason"] in x for x in out), (args, out, err)
