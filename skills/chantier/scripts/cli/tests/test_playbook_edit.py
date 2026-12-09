"""The surface file edit the Configuration page uses: comments kept, emptied maps removed."""

from __future__ import annotations

import hashlib

import pytest
from conftest import Surface

from chantier.core.errors import ChantierError
from chantier.core.repo import Repo
from chantier.playbook import edit, edit_write

COPILOT_HEAD = "hosts:\n  copilot:\n    roles:\n      coder:\n"
A = "        "  # a role's key

COMMENTED = "# top\nboard:\n  port: 8123 # port\n"
HELD = COPILOT_HEAD + A + "model: default\n" + A + "agent: mine # mine\n"
LIST = (
    "# top\nhosts:\n  copilot:\n    roles:\n"
    "      cr-driver:\n        model: [gpt-6.1-sol, mine-9] # mine\n"
)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (COMMENTED + COPILOT_HEAD + A + "model: gpt-6.1-terra\n", COMMENTED),  # the maps go
        (HELD, COPILOT_HEAD + A + "agent: mine # mine\n"),  # a held reset goes with the key
        (COPILOT_HEAD + A + "model: ~\n", ""),
        (LIST + "      coder:\n" + A + "model: gpt-6.1-terra\n", LIST),  # a list is kept
    ],
)
def test_the_surface_file_edit_keeps_comments_and_removes_what_it_empties(
    surface: Surface, start: str, end: str
) -> None:
    path = surface.project / "chantier.yaml"
    path.write_text(start, encoding="utf-8", newline="\n")
    repo = Repo.find(project="demo", readonly=True)
    view = edit.config_view(repo)
    change = [{"host": "copilot", "role": "coder", "key": "model", "value": None}]
    edit_write.edit_surface_file(repo, change, view["sha256"], False)
    assert path.read_text(encoding="utf-8") == end


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"])
def test_the_surface_file_edit_writes_lf_onto_a_crlf_file(surface: Surface, bom: bytes) -> None:
    path = surface.project / "chantier.yaml"
    path.write_bytes(bom + COMMENTED.replace("\n", "\r\n").encode("utf-8"))
    repo = Repo.find(project="demo", readonly=True)
    view = edit.config_view(repo)
    set_model = [{"host": "copilot", "role": "coder", "key": "model", "value": "gpt-6.1-terra"}]
    view = edit_write.edit_surface_file(repo, set_model, view["sha256"], False)
    data = path.read_bytes()
    assert b"\r" not in data
    assert data.startswith(bom)
    text = data.decode("utf-8-sig")
    assert "# top" in text
    assert "port: 8123 # port" in text
    assert "model: gpt-6.1-terra" in text
    assert view["sha256"] == hashlib.sha256(data).hexdigest()
    reset = [{"host": "copilot", "role": "coder", "key": "model", "value": None}]
    edit_write.edit_surface_file(repo, reset, view["sha256"], False)  # the new hash is the disk's
    assert "model:" not in path.read_text(encoding="utf-8")


def test_the_config_view_carries_the_escalation_of_a_role_that_has_one_and_writes_it(
    surface: Surface,
) -> None:
    path = surface.project / "chantier.yaml"
    repo = Repo.find(project="demo", readonly=True)
    view = edit.config_view(repo)
    rows = {r["role"]: r for r in view["hosts"]["claude"]["roles"]}
    assert rows["coder"]["escalation"]["allowed"] and not rows["inspector"]["escalation"]["allowed"]
    assert rows["coder"]["escalation"]["effective"]["id"] == "claude-opus-5-5"
    assert rows["coder"]["escalation"]["layer"] == "defaults"
    change = [{"host": "claude", "role": "coder", "key": "escalation", "value": "sonnet"}]
    view = edit_write.edit_surface_file(repo, change, view["sha256"], False)
    assert "escalation: sonnet" in path.read_text(encoding="utf-8")
    row = next(r for r in view["hosts"]["claude"]["roles"] if r["role"] == "coder")
    assert row["escalation"]["effective"]["id"] == "claude-sonnet-5-5"
    assert row["escalation"]["layer"] == "surface project"
    bad = [{"host": "claude", "role": "inspector", "key": "escalation", "value": "opus"}]
    with pytest.raises(ChantierError, match="set only on a role whose shipped defaults"):
        edit_write.edit_surface_file(repo, bad, view["sha256"], False)


def test_the_view_shows_a_list_in_order_and_a_save_judges_it_and_refuses_a_fallback(
    surface: Surface,
) -> None:
    path = surface.project / "chantier.yaml"
    head = "hosts:\n  claude:\n    roles:\n      inspector:\n        model: "
    path.write_text(head + "[haiku, opus]\n", "utf-8", newline="\n")
    repo = Repo.find(project="demo", readonly=True)
    view = edit.config_view(repo)
    host = view["hosts"]["claude"]
    held = next(r for r in host["roles"] if r["role"] == "inspector")["model"]
    ids = [m["id"] for m in held["list"]]
    assert ids == ["claude-haiku-5-5", "claude-opus-5-5"]
    assert held["effective"] == held["list"][0] and held["layer"] == "surface project"
    assert held["layers"]["surface project"] == ["haiku", "opus"]
    assert host["fallback"]["effective"] == [] and host["fallback"]["layer"] is None
    gone = [{"host": "claude", "key": "fallback", "value": ["opus"]}]
    with pytest.raises(ChantierError, match=r"^hosts\.claude\.fallback is gone: write each role"):
        edit_write.edit_surface_file(repo, gone, view["sha256"], False)
    path.write_text(head + "[sonnet, sonnet]\n", "utf-8", newline="\n")
    before, view = path.read_bytes(), edit.config_view(repo)
    change = [{"host": "claude", "role": "coder", "key": "model", "value": "haiku"}]
    with pytest.raises(
        ChantierError, match=r':5: role "inspector": "model" names the model .* twice'
    ):
        edit_write.edit_surface_file(repo, change, view["sha256"], False)
    assert path.read_bytes() == before
