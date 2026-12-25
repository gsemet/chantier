"""The Configuration page's surface group: a save writes the surface root's file, appends its
`config@1` line, and a raise of `surface.slots` tells the project that waits for the slot. And
every reader of the configuration with `environments` described in that file."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import host
from conftest import Chantier, Surface
from test_board_config import BAD, CONFLICT, MINE_FILE, OK, _board, _on_surface, _put_file
from test_environments import EXAMPLE

from chantier.board import griller_host
from chantier.board.projects import Projects
from chantier.core import environment_slots
from chantier.core.repo import Repo
from chantier.forge import journal as forge_journal
from chantier.forge.schemas_config import config_text
from chantier.playbook.edit_text import new_text


def _surface_save(
    call: Callable[..., Any], changes: list[dict[str, Any]], dry: bool = False
) -> Any:
    sha = call("GET")[1]["surface"]["sha256"]
    return call("PUT", {"changes": changes, "base_sha256": sha, "dry_run": dry})


def _surface_lines(root: Path, project: str, kind: str) -> list[dict[str, Any]]:
    path = root / "projects" / project / "changes" / "forge-journal.jsonl"
    lines = path.read_text("utf-8").splitlines() if path.is_file() else []
    return [e for e in map(json.loads, lines) if e["type"] == kind]


def test_the_page_shows_the_surface_keys_in_their_own_group(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    _put_file(surface.project, MINE_FILE)
    call = _on_surface(monkeypatch)
    group = call("GET")[1]["surface"]
    assert group["file"] == "chantier.yaml" and group["sha256"] is None
    assert group["slots"]["effective"] is None and group["reservation"]["effective"] == "3m"
    assert group["reservation"]["default"] is True
    assert not [o for o in call("GET")[1]["others"] if o["path"].startswith("surface")]


def test_a_surface_save_writes_the_root_file_and_its_config_line(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    _put_file(surface.project, MINE_FILE)
    call = _on_surface(monkeypatch)
    one = {"key": "surface.slots", "value": 4}
    code, answer = _surface_save(call, [one], dry=True)
    assert code == OK and not (surface.root / "chantier.yaml").exists()
    code, answer = _surface_save(call, [one])
    assert code == OK and "error" not in answer, answer
    assert (surface.root / "chantier.yaml").read_text("utf-8") == "surface:\n  slots: 4\n"
    assert (surface.project / "chantier.yaml").read_text("utf-8") == MINE_FILE  # not the project's
    assert answer["lines"][0] == "wrote chantier.yaml"
    assert "surface.slots not set -> 4: from the next take" in answer["lines"]
    assert answer["journal"][0]["text"] == "surface.slots = 4"
    assert answer["view"]["surface"]["slots"]["value"] == one["value"]
    assert answer["view"]["sha256"] == call("GET")[1]["sha256"]  # the project's file, untouched

    found = Repo.find(project="demo", readonly=True)
    (line,) = [
        e for e in forge_journal.read(found.store, found.changes)[0] if e["type"] == "config@1"
    ]
    assert (line["key"], line["old"], line["new"], line["source"]) == (
        "surface.slots",
        None,
        4,
        "board",
    )
    assert "surface.slots None -> 4; from the next take" in config_text(line)

    stale = call(
        "PUT", {"changes": [{"key": "surface.reservation", "value": "5m"}], "base_sha256": None}
    )
    assert stale[0] == CONFLICT and "changed since you read it" in stale[1]["error"]
    code, answer = _surface_save(call, [{"key": "surface.reservation", "value": "5m"}])
    assert code == OK and answer["view"]["surface"]["reservation"]["layer"] == "surface"
    text = (surface.root / "chantier.yaml").read_text("utf-8")
    assert "slots: 4" in text and "reservation: 5m" in text
    refused: list[tuple[list[dict[str, Any]], int]] = [
        ([{"key": "surface.slots", "value": 0}], CONFLICT),
        ([{"key": "surface.reservation", "value": "10s"}], CONFLICT),
        ([{"key": "surface.slots", "value": 2}, {"key": "batch.slots", "value": 2}], BAD),
    ]
    for changes, status in refused:
        assert _surface_save(call, changes)[0] == status, changes
    assert _surface_save(call, [{"key": "surface.slots", "value": None}])[0] == OK
    assert "slots" not in (surface.root / "chantier.yaml").read_text("utf-8")


def test_a_raised_surface_limit_tells_the_project_that_waits_for_the_slot(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_surface_slots import _write_batch  # noqa: PLC0415

    shutil.copytree(surface.project, surface.root / "projects" / "other")
    _write_batch(surface.root, "other", 1, 1, 3)
    (surface.root / "chantier.yaml").write_text("surface:\n  slots: 1\n", encoding="utf-8")
    call = _on_surface(monkeypatch)
    lowered = _surface_save(call, [{"key": "surface.slots", "value": 1}])  # no change: no line
    assert lowered[0] == OK and _surface_lines(surface.root, "other", "surface-slot@1") == []
    code, answer = _surface_save(call, [{"key": "surface.slots", "value": 2}])
    assert code == OK, answer
    (told,) = _surface_lines(surface.root, "other", "surface-slot@1")
    assert told["project"] == "other" and told["batch"] == "batch-other"
    assert _surface_lines(surface.root, "demo", "surface-slot@1") == []
    assert any(x.startswith("surface slot free for other") for x in answer["lines"])
    path = surface.root / ".git" / "chantier" / "surface-slots.json"
    (reserved,) = json.loads(path.read_text("utf-8"))["reservations"]
    assert reserved["project"] == "other"
    _surface_save(call, [{"key": "surface.slots", "value": 1}])  # a lowering frees nothing
    assert len(_surface_lines(surface.root, "other", "surface-slot@1")) == 1


LAB = {"name": "Lab", "slots": 3, "tags": ["linux"]}
ROOT = "# machines\nsurface:\n  slots: 4 # kept\n" + EXAMPLE.replace(
    "  - name: Mac", "  # mine\n  - name: Mac"
)


def _machines(entries: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    return [{"key": "environments", "value": entries}]


def _as_sent(view: dict[str, Any]) -> list[dict[str, Any]]:
    return [{k: v for k, v in e.items() if v} for e in view["surface"]["environments"]]


def test_the_machines_are_saved_whole_keeping_the_rest_of_the_file(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = surface.root / "chantier.yaml"
    _put_file(surface.root, ROOT)
    call = _on_surface(monkeypatch)
    held = _as_sent(call("GET")[1])
    assert [e["name"] for e in held] == ["Battle Station", "Mac"]
    wanted = [*held, LAB]
    code, answer = _surface_save(call, _machines(wanted), dry=True)
    assert code == OK and root.read_text("utf-8") == ROOT
    assert [e["name"] for e in answer["view"]["surface"]["environments"]][-1] == "Lab"
    assert _surface_save(call, _machines(held))[0] == OK  # the file's own list: nothing changes
    assert root.read_text("utf-8") == ROOT
    code, answer = _surface_save(call, _machines(wanted))
    assert code == OK and "error" not in answer, answer
    text = root.read_text("utf-8")
    assert text.startswith(ROOT) and "name: Lab" in text, text  # the untouched entries as they were
    found = Repo.find(project="demo", readonly=True)
    assert [m.name for m in environment_slots.described(found)] == ["Battle Station", "Mac", "Lab"]
    (line,) = [
        e for e in forge_journal.read(found.store, found.changes)[0] if e["type"] == "config@1"
    ]
    names = "Battle Station, Mac"
    assert (line["old"], line["new"]) == (names, f"{names}, Lab")
    assert "about" not in json.dumps(line) and "CUDA" not in json.dumps(line)
    assert f"environments {names} -> {names}, Lab; from the next take" in config_text(line)
    assert _surface_save(call, _machines(None))[0] == OK
    text = root.read_text("utf-8")
    assert "environments" not in text and "slots: 4 # kept" in text, text


@pytest.mark.parametrize(
    ("entries", "row", "said"),
    [
        ([{"slots": 1}], 0, 'no "name"'),
        ([LAB, {**LAB, "name": "lab"}], 1, "described twice"),
        ([{**LAB, "slots": "many"}], 0, "whole number"),
        ([LAB, {**LAB, "name": "A", "main": True}, {**LAB, "name": "B", "main": True}], 2, "one"),
    ],
    ids=["no-name", "same-name", "slots", "two-marks"],
)
def test_a_refused_list_names_its_row_and_writes_nothing(
    surface: Surface,
    monkeypatch: pytest.MonkeyPatch,
    entries: list[dict[str, Any]],
    row: int,
    said: str,
) -> None:
    _put_file(surface.root, ROOT)
    code, answer = _surface_save(_on_surface(monkeypatch), _machines(entries))
    assert code == CONFLICT and (surface.root / "chantier.yaml").read_text("utf-8") == ROOT
    assert any(r["row"] == row and said in r["text"] for r in answer["rows"]), answer


def test_a_list_wrong_in_the_file_is_neither_shown_nor_written(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    wrong = "environments:\n  - name: Mac\n"  # no slots
    _put_file(surface.root, wrong)
    call = _on_surface(monkeypatch)
    assert call("GET")[1]["surface"]["environments"] is None
    code, answer = _surface_save(call, _machines([LAB]))
    assert code == CONFLICT and '"Mac" has no "slots"' in answer["error"], answer
    assert (surface.root / "chantier.yaml").read_text("utf-8") == wrong


# each list with the comments around it, as a hand may indent them
AROUND = {
    "indentless": "environments:\n- name: a\n  slots: 1\n  # about a\n",
    "indentless-gap": "environments:\n\n# first\n- name: a\n  slots: 1\n\n  # about a\n\n# after\n",
    "dash-4": "environments:\n    - name: a\n      slots: 1\n    # after\n",
    "dash-2": "environments:  # machines\n  - name: a\n    slots: 1\n      # deep\n # shallow\n",
    "empty": "environments: []  # none yet\n    # after\n",
    "quoted-over-lines": 'environments:\n  - name: a\n    slots: 1\n    about: "two\nwords"\n',
}
NEXT = {"last": "", "followed": "batch:\n  slots: 2\n"}


def _set(text: str, key: str, value: object) -> str:
    changes = [{"key": key, "value": value}]
    return new_text(text.encode("utf-8"), "chantier.yaml", changes)


@pytest.mark.parametrize("after", NEXT.values(), ids=NEXT)
@pytest.mark.parametrize("listed", AROUND.values(), ids=AROUND)
def test_a_write_of_another_key_leaves_the_list_and_its_comments(listed: str, after: str) -> None:
    head = "surface:\n  slots: 4\n# above\n"
    text = head + listed + after
    once = _set(text, "surface.slots", 5)
    assert once == text.replace("slots: 4", "slots: 5")
    assert _set(once, "surface.slots", 5) == once
    # the key above emptied and removed: the comment above the list is the list's
    assert _set(text, "surface.slots", None).endswith("# above\n" + listed + after)
    # a key the file does not hold yet goes after what it holds
    assert _set(listed + after, "surface.slots", 5).startswith(listed + after)


@pytest.mark.parametrize("dash", ["", "  ", "    "], ids=["indentless", "dash-2", "dash-4"])
def test_the_comment_heading_the_list_stays_when_its_first_entry_goes(dash: str) -> None:
    a, b = (f"{dash}- name: {n}\n{dash}  slots: 1\n" for n in "ab")
    head = f"environments:\n{dash}# the machines\n"
    tail = f"{dash}# after\nbatch:\n  slots: 2\n"
    text = head + a + f"{dash}# about b\n" + b + tail
    left = _set(text, "environments", [{"name": "b", "slots": 1}])
    assert left == head + f"{dash}# about b\n" + b + tail


def test_a_surface_file_that_is_not_utf8_is_said_and_never_written(
    surface: Surface, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = surface.root / "chantier.yaml"
    held = b"# caf\xe9\n"
    root.write_bytes(held)
    call = _on_surface(monkeypatch)
    code, view = call("GET")
    assert code == OK and view["surface"]["environments"] is None, view
    assert any("UTF-8" in line for line in view["problems"]), view["problems"]
    code, answer = _surface_save(call, _machines([LAB]))
    assert code == CONFLICT and "UTF-8" in answer["error"], answer
    assert root.read_bytes() == held


@pytest.mark.parametrize("shared", [True, False], ids=["surface", "own-repository"])
def test_the_configuration_is_read_and_written_with_environments_described(
    request: pytest.FixtureRequest,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    shared: bool,
) -> None:
    at = request.getfixturevalue("surface" if shared else "repo")
    host(monkeypatch, "claude")  # after the fixture, which clears the host
    described = (at.root if shared else at) / "chantier.yaml"
    described.write_text(EXAMPLE, encoding="utf-8")
    assert chantier("models", "coder")[0] == 0
    for extra in [[], ["--surface"]] if shared else [[]]:
        sets = ("models", "set", "coder", "claude-sonnet-5", "--host", "claude", *extra)
        code, out, err = chantier(*sets)
        assert code == 0 and out[0].startswith("wrote "), err
    found = Repo.find(project="demo" if shared else None, readonly=True)
    call = _board(found, monkeypatch)
    code, view = call("GET")
    assert code == OK, view
    assert not [o for o in view["others"] if o["path"].startswith("environments")]
    one = {"host": "claude", "role": "coder", "key": "model", "value": "claude-opus-5-6"}
    code, saved = call("PUT", {"changes": [one], "base_sha256": view["sha256"]})
    assert code == OK if shared else "read-only" in saved["error"], saved
    if shared:  # the other file a save writes: the surface root's, which holds the key
        code, saved = _surface_save(call, [{"key": "surface.slots", "value": 4}])
        assert code == OK, saved
    assert described.read_text("utf-8").startswith(EXAMPLE)
    projects = Projects(found, found.surface, [])
    home = projects.get(projects.home_id)
    assert home is not None
    offered = griller_host.availability(home)
    assert offered["available"], offered["reason"]
