"""The Configuration page's logic, run for real under Node (`web_config.mjs`) on the view the board
answers for a prepared surface, as `test_web_triage.py` runs Triage. A machine with no Node skips.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from conftest import Surface
from test_board_config import _on_surface, _put_file

HERE = Path(__file__).resolve().parent
WEB = HERE.parent / "src" / "chantier" / "clients" / "web"
NODE = shutil.which("node")
USER = """hosts:
  claude:
    roles:
      coder:
        model: [sonnet]
      inspector:
        model: [newest-opus, sonnet]
  t3code:
    roles:
      spec-critic:
        model: [newest-opus, gemini-4-neon, gpt-6.2-astra]
      coder:
        model: [sol, gpt-6.1-sol]
  copilot:
    roles:
      coder:
        model: [newest-sonnet]
"""


@pytest.fixture
def probe(surface: Surface, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Run one act of the page on the view of the user's file `USER`."""
    if NODE is None:
        pytest.skip("no node")
    _put_file(surface.project, USER)
    view = _on_surface(monkeypatch)("GET")[1]

    def run(act: str) -> dict[str, Any]:
        done = subprocess.run(
            [str(NODE), str(HERE / "web_config.mjs"), str(WEB)],
            input=json.dumps({"act": act, "view": view}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=60,
        )
        assert done.returncode == 0, done.stderr
        read: dict[str, Any] = json.loads(done.stdout)
        return read

    return run


def test_every_role_has_one_card_and_a_role_no_flow_names_stands_outside(probe: Any) -> None:
    drawn = probe("draw")
    for host, one in drawn.items():
        cards = [role for flow in one["cards"].values() for role in flow]
        assert sorted(cards) == sorted(one["roles"]), host
        assert "newcomer" in one["cards"]["outside"], host
    # a Copilot card says a generic start; a shipped model's card does not
    generic = drawn["copilot"]["generic"]
    assert "coder" in generic and "inspector" not in generic, generic


def test_everywhere_replace_reads_each_word_by_its_meaning_and_keeps_an_alias(probe: Any) -> None:
    done = probe("change")
    # a bare `sonnet` is offered as the model it starts, and that choice replaces it
    assert "claude-sonnet-5-6" in done["offered"], done["offered"]
    assert done["claude"]["coder.model"] == ["newest-opus"]
    assert done["claude"]["inspector.model"] == ["newest-opus"]  # named twice: the first place
    assert done["t3code"]["spec-critic.model"] == ["newest-opus", "gemini-4-neon"]
    # the alias stays as written through a reorder, a removal, an addition and a replacement
    assert done["moved"] == ["gemini-4-neon", "newest-opus", "gpt-6.2-astra"]
    assert done["removed"] == ["newest-opus", "gpt-6.2-astra"]
    assert done["added"] == ["newest-opus", "gemini-4-neon", "gpt-6.2-astra", "gpt-6.1-sol"]
    assert done["replaced"] == ["newest-opus", "gpt-6.1-sol", "gpt-6.2-astra"]
    # a bare family word means the newest one on Claude Code alone: T3 Code starts what is typed
    assert done["bare"]["newest"] and not done["literal"]["newest"], done


def test_a_save_whose_surface_write_is_refused_says_the_project_file_was_saved(probe: Any) -> None:
    done = probe("save")
    assert done["held"] == [1, 1]
    assert done["saved"] == ["project written", done["said"]], done
    assert done["lines"] == ["surface refused"] and not done["pending"], done
    assert done["surface"] == [{"key": "surface.slots", "value": 5}], done


def test_a_save_over_a_file_another_writer_changed_says_so_and_drops_nothing_unsaid(
    probe: Any,
) -> None:
    done = probe("stale")
    # the surface's file moved: the project's is written and said, the surface's change waits
    assert done["surface"] == {
        "saved": ["project written", done["said"]],
        "lines": ["surface moved"],
        "pending": 0,
        "surface": 1,
        "writes": ["project"],
        "next": ["project", "surface"],
    }, done["surface"]
    # the project's file moved: its change goes as a lone stale save does, the surface's waits
    assert done["project"] == {
        "saved": [],
        "lines": ["project moved"],
        "pending": 0,
        "surface": 1,
        "writes": [],
        "next": ["surface"],
    }, done["project"]
    # both moved: both are said before a second Save writes the surface's value
    assert done["both"]["lines"] == ["project moved", "surface moved"], done["both"]
    assert (done["both"]["writes"], done["both"]["surface"]) == ([], 1), done["both"]


def test_a_refused_list_of_machines_stays_on_its_rows_and_is_not_saved(probe: Any) -> None:
    done = probe("machines")
    lab = {"name": "Lab", "tags": ["a", "b"], "slots": 2, "main": True}
    assert done["accepted"] == [lab], done  # the wholly empty row is not a machine
    assert done["refused"] == {"rows": {"n3": ["no name"]}, "held": ["surface.slots"]}, done
    assert done["saveOff"] and done["said"] and not done["writes"], done
    assert done["marks"] == ["n1", "n2"], done  # no Remove on the machine that runs the Board
    assert done["fields"] and not done["none"], done  # read-only disables all; no surface, nothing
    assert done["after"] == {"rows": [], "refused": None, "held": []}, done


def test_another_writers_machines_are_shown_before_the_list_is_written_over(probe: Any) -> None:
    done = probe("moved")
    assert done["shown"] == ["A", "C", "ByHand"] and not done["unwritten"], done
    assert [(e["name"], e["slots"]) for e in done["written"]] == [("A", 1), ("C", 2), ("ByHand", 1)]
    assert done["written"][0]["tags"] == ["big, fast"], done  # an untouched tag stays one tag
    assert done["emptied"] == {"rows": [["empty"]], "names": ["A", "", "ByHand"]}, done
    assert done["failed"] == {"named": True, "off": False} and done["retried"] == [3], done


def test_what_is_done_to_the_machines_while_a_save_is_out_stays(probe: Any) -> None:
    done = probe("flight")
    assert not done["lost"], done
