"""CR-683: the `environments` key, each machine's slots over the surface, `--why` and `--later` of
a `take`, what `environments`, `next` and `status` show, and the cards that say the rules."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import FROM_AGENTS_MD, host
from conftest import SKILL

from chantier.core import clock, environment_slots, environments, observation, surface_slots
from chantier.core.errors import ChantierError
from chantier.core.files import try_lock
from chantier.core.records import BatchRecord
from chantier.core.repo import Repo
from chantier.forge import watch_stack

EXAMPLE = """environments:
  - name: Battle Station
    main: yes
    tags: [windows]
    slots: 2
  - name: Mac
    tags: [mac, gpu]
    slots: 1
    about: my laptop, often closed in the evening, no CUDA
"""
BOX = "  - name: Box\n    slots: 2\n  - name: Mac"
ENVS = EXAMPLE.replace("Battle Station", "PC").replace("  - name: Mac", BOX)


@pytest.mark.parametrize(
    ("entries", "line", "said"),
    [
        ("  - slots: 1\n", 2, 'an entry has no "name"'),
        ("  - name: Mac\n    slots: 1\n  - name: mac\n    slots: 1\n", 4, "described twice"),
        ("  - name: Mac\n", 2, '"Mac" has no "slots"'),
        ("  - name: Mac\n    slots: many\n", 3, '"slots" is a whole number'),
        (
            "  - name: A\n    main: yes\n    slots: 1\n  - name: B\n    main: yes\n    slots: 1\n",
            6,
            "one entry at most",
        ),
        ("  - name: Mac\n    slots: 1\n    load: 3\n", 4, 'unknown key "load"'),
    ],
)
def test_a_wrong_form_is_refused_with_its_file_and_line(
    repo: Path, entries: str, line: int, said: str
) -> None:
    (repo / "chantier.yaml").write_text(f"environments:\n{entries}", encoding="utf-8")
    with pytest.raises(ChantierError) as refused:
        environment_slots.described(Repo.find(readonly=True))
    assert f"chantier.yaml:{line}: " in str(refused.value) and said in str(refused.value)


def test_the_example_is_read_as_written_where_the_project_plans_for_itself(repo: Path) -> None:
    (repo / "chantier.yaml").write_text(EXAMPLE, encoding="utf-8")
    station, mac = environment_slots.described(Repo.find(readonly=True))
    assert tuple(station) == ("Battle Station", 2, ("windows",), "", True)
    about = "my laptop, often closed in the evening, no CUDA"
    assert tuple(mac) == ("Mac", 1, ("mac", "gpu"), about, False)


def test_the_key_is_the_surface_roots_never_a_projects(surface: Any) -> None:
    project = str(surface.project)
    (surface.root / "chantier.yaml").write_text(EXAMPLE, encoding="utf-8")
    assert len(environment_slots.described(Repo.find(project=project, readonly=True))) == 2  # noqa: PLR2004
    (surface.root / "chantier.yaml").unlink()
    (surface.project / "chantier.yaml").write_text(EXAMPLE, encoding="utf-8")
    with pytest.raises(ChantierError, match=r"chantier\.yaml:1: environments: set in the planning"):
        environment_slots.described(Repo.find(project=project, readonly=True))


class World:
    """A surface's `demo` project: a running batch, machines described and logged in."""

    def __init__(  # noqa: PLR0913, PLR0917 - the case's state, named at the call
        self,
        surface: Any,
        chantier: Any,
        monkeypatch: pytest.MonkeyPatch,
        crs: int,
        envs: str = ENVS,
        limit: int | None = None,
        logins: tuple[str, ...] = ("Box", "Mac"),
        other: list[dict[str, Any]] | None = None,
        orders: list[dict[str, Any]] | None = None,
    ) -> None:
        host(monkeypatch, "claude")
        self.surface, self.run = surface, chantier
        self.where = ("--project", str(surface.project))
        if other is not None:
            self._other(other, orders or [])
        self.describe(envs, limit)
        folders = []
        for n in range(crs):
            _, out, _ = chantier(*self.where, "file", f"Item {n}")
            folder = surface.root / out[0].removeprefix("filed ").split(";")[0]
            (folder / "03-change-spec.md").write_text(f"# Item {n}\n\nDo it.\n", encoding="utf-8")
            folders.append(folder)
        opened = ("open", *folders, *FROM_AGENTS_MD, "--slots", 8)
        code, _, err = chantier(*self.where, *opened)
        assert code == 0, err
        self.ids = [c["id"] for c in self.record()["crs"]]
        monkeypatch.setenv("CHANTIER_BATCH", self.record()["id"])
        assert self.cli("foreman", "set", "local_foreman_t", "--epoch", 1)[0] == 0
        repo = Repo(surface.clone, surface.root / ".git", {}, surface.project, surface.root)
        for name in logins:
            paths = ("/m/demo", "/m/demo.worktrees", "uvx", "darwin", "0")
            environments.register(repo, environments.Environment(name, *paths))

    def _other(self, crs: list[dict[str, Any]], orders: list[dict[str, Any]]) -> None:
        """A second project of the surface, its batch written by hand."""
        shutil.copytree(self.surface.project, self.surface.root / "projects" / "other")
        folder = self.surface.root / "projects" / "other" / "changes" / "4-batch"
        folder.mkdir(parents=True, exist_ok=True)
        record = {
            "id": "batch-other",
            "status": "running",
            "steering": "foreman",
            "slots": 3,
            "created": "2030-01-01T08:00:00Z",
            "crs": crs,
            "orders": orders,
        }
        (folder / "batch.json").write_text(json.dumps(record), encoding="utf-8")

    def describe(self, envs: str, limit: int | None = None) -> None:
        cap = f"surface:\n  slots: {limit}\n" if limit is not None else ""
        (self.surface.root / "chantier.yaml").write_text(envs + cap, encoding="utf-8")

    def cli(self, *args: object) -> tuple[int, list[str], str]:
        return self.run(*self.where, *args)  # type: ignore[no-any-return]

    def take(self, n: int, *args: object) -> tuple[int, list[str], str]:
        return self.cli("take", self.ids[n], "--epoch", 1, *args)

    def elsewhere(self, n: int, name: str, *args: object) -> tuple[int, list[str], str]:
        return self.take(n, "--environment", name, "--why", "needs Xcode", *args)

    def hand_back(self, n: int) -> None:
        """A `handback blocked` of the CR's Driver, from the machine that holds it."""
        lease, held = self.run.leases[self.ids[n]], self.cr(n).get("environment")
        with pytest.MonkeyPatch.context() as there:
            there.setattr(observation, "environment", lambda: held)
            code, _, err = self.cli("handback", self.ids[n], "blocked", "stopped", "--lease", lease)
        assert code == 0, err

    def due(self) -> list[str]:
        code, out, err = self.cli("next", "--epoch", 1)
        assert code == 0, err
        return out

    def record(self) -> dict[str, Any]:
        path = self.surface.project / "changes" / "4-batch" / "batch.json"
        return json.loads(path.read_text("utf-8"))  # type: ignore[no-any-return]

    def cr(self, n: int) -> dict[str, Any]:
        return self.record()["crs"][n]  # type: ignore[no-any-return]


# each step: the CR, the machine (None: the main one), what the refusal holds (None: taken)
FILLS = [
    (0, None, None),
    (1, None, None),
    (2, None, "no slot on PC for"),
    (2, "Box", None),
    (3, "Box", None),
    (4, "Mac", None),
    (5, "Mac", "no slot on Mac for"),
    (5, "Box", "no slot on Box for"),
]
CAPPED = [*FILLS[:2], (2, "Box", None), (3, "Box", None), (4, "Mac", "no surface slot for")]


@pytest.mark.parametrize(
    ("envs", "limit", "steps"),
    [
        ("", None, [(0, "Mac", None), (1, None, None)]),
        ("", 4, [(0, "Mac", None), (1, None, None)]),
        (ENVS, None, FILLS),
        (ENVS, 4, CAPPED),
        (ENVS.replace("slots: 1", "slots: 0"), None, [(0, "Mac", "0 of 0")]),
    ],
    ids=["none", "none-capped", "described", "described-capped", "no-slot"],
)
def test_the_limits_a_take_meets(  # noqa: PLR0913, PLR0917 - fixtures and the case
    surface: Any,
    chantier: Any,
    monkeypatch: pytest.MonkeyPatch,
    envs: str,
    limit: int | None,
    steps: list[tuple[int, str | None, str | None]],
) -> None:
    world = World(surface, chantier, monkeypatch, 6, envs, limit)
    for n, name, refused in steps:
        args = ("--environment", name) if name else ()
        why = ("--why", "needs Xcode") if name and envs else ()
        before = world.record()
        code, out, err = world.take(n, *args, *why)
        if refused:
            assert code == 2 and refused in err and world.record() == before, err  # noqa: PLR2004
            continue
        assert code == 0, err
        assert world.cr(n).get("environment") == name and not world.cr(n).get("environment_wait")
        asked = f"started {world.ids[n]} -> {name}: needs Xcode"
        assert (asked in out) == bool(name and envs), out


def test_the_refusal_names_the_others_and_chooses_none(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(surface, chantier, monkeypatch, 2)
    assert world.elsewhere(0, "Mac")[0] == 0
    _, _, err = world.elsewhere(1, "mac")
    assert (
        f"no slot on Mac for {world.ids[1]}: 1 of 1 (demo 1); other environments: "
        "PC 2 of 2 free [windows], Box 2 of 2 free"
    ) in err


@pytest.mark.parametrize("held_by", ["a CR of another project", "its QA order"])
def test_one_project_gets_the_last_slot_and_it_is_checked_under_the_lock(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch, held_by: str
) -> None:
    qa = held_by == "its QA order"
    crs = [] if qa else [{"id": "CR-900", "status": "working", "environment": "Mac"}]
    orders = [{"id": "O-1", "kind": "qa"}] if qa else []
    envs = ENVS.replace("slots: 2", "slots: 1", 1)
    world = World(surface, chantier, monkeypatch, 2, envs, other=crs, orders=orders)
    locked: list[bool] = []
    real = environment_slots.check

    def check(*args: Any) -> None:
        with (surface.root / ".git" / "chantier" / surface_slots.LOCK).open("a+") as f:
            locked.append(not try_lock(f))
        real(*args)

    monkeypatch.setattr(environment_slots, "check", check)
    code, _, err = world.take(0) if qa else world.elsewhere(0, "Mac")
    name = "PC" if qa else "Mac"
    assert code == 2 and f"no slot on {name} for {world.ids[0]}: 1 of 1 (other 1)" in err, err  # noqa: PLR2004
    assert locked == [True]
    if qa:
        code, _, err = world.cli("order", "qa", "--note", "test it")
        assert code == 2 and "no slot on PC for a QA driver" in err, err  # noqa: PLR2004


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("Old", "Old is not described: add it under environments in "),
        ("Box", "Box has not logged in for demo"),
    ],
)
def test_a_name_must_be_described_and_logged_in(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch, name: str, said: str
) -> None:
    world = World(surface, chantier, monkeypatch, 1, logins=("Old",))
    code, _, err = world.elsewhere(0, name)
    assert code == 2 and said in err and world.cr(0)["status"] == "queued", err  # noqa: PLR2004


def test_environments_and_next_show_what_is_described_and_recommend_nothing(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(surface, chantier, monkeypatch, 2, logins=("Mac",))
    spec = surface.project / "changes" / world.cr(1)["path"] / "03-change-spec.md"
    spec.write_text("# Item 1\n\nShort name: x\nmachine: gpu\n\nDo it.\n", encoding="utf-8")
    quoted = surface.project / "changes" / world.cr(0)["path"] / "03-change-spec.md"
    quoted.write_text("# Item 0\n\n```\nmachine: a\n```\n## B\nmachine: b\n", encoding="utf-8")
    lines = [
        "PC [windows]: 0 of 2 held, 2 free; the main machine",
        "Box: 0 of 2 held, 2 free; not logged in",
        "Mac [mac, gpu]: 0 of 1 held, 1 free; logged in; "
        "my laptop, often closed in the evening, no CUDA",
    ]
    assert world.cli("environments")[1] == lines
    out = world.due()
    assert out[-5:] == [f"{world.ids[1]} machine: gpu", "environments:", *lines]
    assert not any(x.startswith(f"{world.ids[0]} machine:") for x in out), out
    take = next(x for x in out if x.startswith("due: a free slot"))
    assert f"{world.ids[0]}, {world.ids[1]} (" in take  # a tag and a need of one word
    world.describe("")
    assert world.cli("environments")[1][0].startswith("no environment described: add the key")
    assert not any("environments" in x for x in world.due())


def test_a_reason_is_asked_for_elsewhere_only(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(surface, chantier, monkeypatch, 2)
    code, _, err = world.take(0, "--environment", "Mac")
    assert code == 1 and "a take elsewhere gives its reason: `take <cr>" in err, err
    assert world.cr(0)["status"] == "queued"
    code, out, err = world.take(0, "--environment", "pc")
    assert code == 0 and not any(x.startswith("started ") for x in out), err
    assert world.cr(0).get("environment") is None
    code, _, err = world.take(1, "--later", "--environment", "Mac")
    assert code == 1 and "--later goes with a CR, its machine and why" in err, err


def test_a_cr_waits_is_named_again_or_checked_until_a_take(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(surface, chantier, monkeypatch, 4)
    _, two, three, four = world.ids
    assert world.elsewhere(0, "Mac")[0] == 0
    for n, name in ((1, "Mac"), (2, "Box")):  # Mac is full, Box free: it is off
        code, out, err = world.elsewhere(n, name, "--later")
        assert (code, out) == (0, [f"{world.ids[n]} waits for {name}: needs Xcode"]), err
    assert [c["status"] for c in world.record()["crs"]] == ["working", *["queued"] * 3]
    out = world.due()
    take = next(x for x in out if x.startswith("due: a free slot"))
    assert four in take and two not in take and three not in take
    assert f"{two} waits for Mac: needs Xcode" in out
    assert any(x.startswith(f"due: {three} waits for Box") and "Check that" in x for x in out)
    assert any("waits for Mac: needs Xcode" in x for x in world.cli("status")[1])
    world.describe(ENVS.replace("name: Box", "name: Den"))
    gone = next(x for x in world.due() if x.startswith(f"due: {three} waits for Box"))
    assert "Box is not described any more" in gone and "--environment Box" not in gone
    world.describe(ENVS)
    assert world.take(3)[0] == 0  # then the freed CR alone can raise the slot-idle alarm
    world.hand_back(0)
    take = next(x for x in world.due() if x.startswith("due: a free slot"))
    assert f"{two} (a slot freed on Mac)" in take and "--environment Mac --why" in take
    monkeypatch.setattr(clock, "_fixed", [])
    look, start = watch_stack.Look(), clock.now()
    for minutes in (0, 21):  # timed from when the watcher first saw the slot free
        clock.fix(clock.after(minutes * 60, start))
        look.read(Repo.find(project=str(surface.project), readonly=True), minutes * 60.0, True)
    assert [x for x in look.held if f"{two} takeable" in x], look.held
    for n, name in ((1, "Mac"), (2, "Box")):
        code, _, err = world.elsewhere(n, name)
        assert code == 0 and not world.cr(n).get("environment_wait"), err


def test_a_wait_something_else_holds_asks_for_no_check() -> None:
    handed = {"id": "h1", "order": "O-1", "t": "x", "from_status": "queued"}
    kept: list[dict[str, Any]] = [{}, {"held": "O-1"}, {"after": ["CR-1"]}]
    kept += [{"status": "blocked", "handover": handed}]
    kept += [{"status": "blocked", "waits": [{"id": "w1", "type": "answer"}]}]
    wait = {"environment": "Mac", "why": "needs Xcode", "full": False}
    crs: list[dict[str, Any]] = [{"id": "CR-1", "status": "working"}]
    for n, more in enumerate(kept, 2):
        crs.append({"id": f"CR-{n}", "status": "queued", "environment_wait": wait} | more)
    d = BatchRecord.model_validate({"id": "batch-01", "status": "running", "crs": crs})
    assert [c.id for c in environment_slots.waiting(d, frozenset())] == ["CR-2"]


def test_a_waiting_cr_keeps_no_other_project_from_a_freed_surface_slot(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    queued = [{"id": "CR-900", "status": "queued", "order": 1}]
    world = World(surface, chantier, monkeypatch, 2, limit=1, other=queued)
    assert world.take(0)[0] == 0
    assert world.elsewhere(1, "Mac", "--later")[0] == 0
    world.hand_back(0)
    journal = surface.root / "projects" / "other" / "changes" / "forge-journal.jsonl"
    told = [json.loads(x) for x in journal.read_text("utf-8").splitlines()]
    assert [e["type"] for e in told] == ["surface-slot@1"]


def test_slots_lowered_under_what_runs_stop_nobody_and_refuse_the_next(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(surface, chantier, monkeypatch, 3)
    assert world.take(0)[0] == 0 and world.take(1)[0] == 0
    world.describe("environments:\n  - name: PC\n    main: yes\n    slots: 1\n")
    code, _, err = world.take(2)
    assert code == 2 and "2 of 1 (demo 2)" in err, err  # noqa: PLR2004
    out = world.due()  # no machine has a slot: said in place of the `take` line
    assert not any(x.startswith("due: a free slot") for x in out), out
    assert any("no environment has a free slot (PC 0 of 1 free)" in x for x in out), out
    assert [c["status"] for c in world.record()["crs"]] == ["working", "working", "queued"]
    code, _, err = world.take(0, "--note", "resume: stuck", "--reclaim")
    assert code == 0, err


@pytest.mark.parametrize(
    ("card", "phrase"),
    [
        ("foreman.md", "choose each CR's by what it needs (`machine:`), the tags, sentences"),
        ("foreman.md", "a Driver elsewhere gives its reason in one line"),
        ("foreman.md", "the only machine that fits off or full: the same take with `--later`"),
        ("foreman.md", "a hold, a park or a wait for an environment in the record keeps a CR back"),
        ("topics/remote-driver.md", "try no machine that does not fit"),
        ("griller.md", "write that need in the CR in plain words, naming no tag"),
        ("griller-skill.md", "write that need in the CR in plain words (a GPU, Xcode)"),
        ("spec-writer.md", "one line `machine: <the need in plain words>`"),
        ("topics/config.md", "put no address, path or personal detail in it"),
    ],
)
def test_the_cards_say_the_rules(card: str, phrase: str) -> None:
    text = " ".join((SKILL / "references" / card).read_text(encoding="utf-8").split())
    assert phrase in text
