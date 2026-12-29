"""CR-705: what the user sees of another machine: the Board's row names it, the Batch Kanban's card
shows it (its shipped `crCard` runs under Node, `web_kanban_card.mjs`; a machine with no Node
skips), and the guide takes the user through adding one."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from test_environments import World

from chantier.board.crs import cr_rows
from chantier.commands.help import load_topics
from chantier.core.batch import read_batch
from chantier.core.repo import Repo

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
REFERENCES = HERE.parents[2] / "references"
NODE = shutil.which("node")


def card(state: str = "working", **more: Any) -> dict[str, Any]:
    base = {"cr": "CR-1", "title": "cr 1", "folder": "changes/2-actives/CR-1-one", "state": state}
    return base | {"round": 1, "round_limit": 3, "cost_usd": 2, "open_waits": [], **more}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_card_names_its_other_machine_last_in_its_band() -> None:
    assert NODE
    said = {"en": "Runs on", "fr": "Tourne sur"}
    cases = {
        f"{lang}-{state}": {"lang": lang, "card": card(state, environment="Farm"), "tiny": False}
        for lang in said
        for state in ("working", "merged")
    }
    cases["here"] = {"lang": "en", "card": card(environment=None), "tiny": False}
    cases["odd"] = {"lang": "en", "card": card(environment="a<b&c"), "tiny": False}
    cases["tiny"] = {"lang": "en", "card": card(environment="Farm"), "tiny": True}
    run = subprocess.run(
        [NODE, str(HERE / "web_kanban_card.mjs"), str(WEB)],
        input=json.dumps(cases),
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert run.returncode == 0, run.stderr
    out: dict[str, str] = json.loads(run.stdout)
    for lang, words in said.items():
        for state in ("working", "merged"):
            drawn = out[f"{lang}-{state}"]
            # the span closes the band's end, which closes the band
            last = f'$2.00<span class="machine" title="{words} Farm">Farm</span></span></div>'
            assert last in drawn and drawn.count('class="machine"') == 1, drawn
            assert 'class="card-end"' in drawn
    assert "machine" not in out["here"] and 'class="place"' not in out["here"], out["here"]
    assert 'title="Runs on a&lt;b&amp;c">a&lt;b&amp;c</span>' in out["odd"], out["odd"]
    assert "Farm" not in out["tiny"], out["tiny"]


def test_a_board_row_names_the_other_machine_its_cr_runs_or_ran_on(
    surface: Any, chantier: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = World(surface, chantier, monkeypatch, 4)
    assert world.elsewhere(0, "Mac")[0] == 0
    path = surface.project / "changes" / "4-batch" / "batch.json"
    record = world.record()
    record["crs"][0]["status"] = "merged"  # finished: the name stays
    path.write_text(json.dumps(record), encoding="utf-8")
    assert world.elsewhere(2, "Box")[0] == 0
    world.hand_back(2)
    code, _, err = world.take(2, "--environment", "PC", "--note", "its answer is here")
    assert code == 0, err  # back on the main machine
    assert world.elsewhere(3, "Mac", "--later")[0] == 0  # only waits for it
    repo = Repo.find(project=str(surface.project), readonly=True)
    rows = cr_rows(repo, read_batch(repo, world.record()["id"]), [])
    named = {r["cr"]: r["environment"] for r in rows}
    assert [named[cr] for cr in world.ids] == ["Mac", None, None, None]
    assert "/m/demo" not in json.dumps(rows)  # the machine's name, none of its places


def test_the_add_machine_guide_is_the_steering_roles_and_names_what_it_must() -> None:
    assert set(load_topics()["add-machine"].roles) == {"chief-of-staff", "foreman"}
    guide = (REFERENCES / "topics" / "add-machine-t3code.md").read_text(encoding="utf-8")
    pages = ("install", "cli", "remote-access", "providers-claude")
    login = "chantier login <private link> --environment <name> --project <id>"
    named = ("t3 pair", '"Command"', "git 2.39", "`node`", login)
    for said in (*(f"https://t3.codes/docs/{page}" for page in pages), *named):
        assert said in guide, said
