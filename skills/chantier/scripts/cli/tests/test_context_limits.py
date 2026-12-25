"""The Drivers' context limits: the warnings W1 to W3 (never a refusal), `playbook --context`,
the `context:` summary line of `playbook`, and the warnings `open` prints after its `next:`."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Chantier, Surface
from test_limits import _as_chief, _cli, _lay, _open

from chantier.playbook.context import DRIVER_ROLES, LIMIT_SENTENCE, context_warnings

W1 = "context warning: autocompact {} is at or above maximum {}"
W2 = "context warning: autocompact {} does not reach the plugin's agent of {} (window 300000)"
W3 = "context warning: autocompact {} is outside Claude Code's range, 100000 to 1000000"
ALL = ", ".join(DRIVER_ROLES)
OWN = {"roles": {r: {"agent": f"my-{r}"} for r in DRIVER_ROLES}}
CR_OWN = {"roles": {"cr-driver": {"agent": "mine"}, "qa-driver": {"agent": "chantier:qa-driver"}}}


def _limits(auto: int | None, most: int | None) -> dict[str, Any]:
    return {"context.autocompact": {"value": auto}, "context.maximum": {"value": most}}


WARNINGS = [
    # (id, autocompact, maximum, host, resolved, plugin) -> the warnings' starts
    ("shipped", 300000, 400000, "claude", None, True, []),
    ("W1", 400000, 300000, "claude", None, True,
     [W1.format(400000, 300000), W2.format(400000, ALL)]),
    ("W2 all", 250000, 400000, "claude", None, True, [W2.format(250000, ALL)]),
    ("W2 own agents", 250000, 400000, "claude", OWN, True, []),
    ("W2 one own", 250000, 400000, "claude", CR_OWN, True,
     [W2.format(250000, "stack-driver, release-driver, qa-driver, pruning-driver")]),
    ("W2 no plugin", 250000, 400000, "claude", None, False, []),
    ("W3", 50000, 400000, "claude", OWN, True, [W3.format(50000)]),
    ("copilot", 50000, 40000, "copilot", None, True, [W1.format(50000, 40000)]),
    ("unset", None, None, "claude", None, True, []),
]  # fmt: skip


@pytest.mark.parametrize("case", WARNINGS, ids=[c[0] for c in WARNINGS])
def test_the_warnings_name_a_setting_that_looks_wrong(
    monkeypatch: pytest.MonkeyPatch, case: tuple[Any, ...]
) -> None:
    _, auto, most, host_name, resolved, plugin, expected = case
    if not plugin:
        monkeypatch.setenv("CHANTIER_PLUGIN_ROOT", "")
    found = context_warnings(_limits(auto, most), host_name, resolved)
    assert len(found) == len(expected) and all(
        f.startswith(e) for f, e in zip(found, expected, strict=True)
    ), found


def test_playbook_context_lists_the_limits_with_their_source_and_warns_never_refusing(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _as_chief(monkeypatch)
    code, out, err = _cli(chantier, "playbook", "--context")
    assert code == 0, err
    assert out == [
        "context.autocompact 300000 from config/chantier.defaults.yml",
        "context.maximum 400000 from config/chantier.defaults.yml",
        LIMIT_SENTENCE,
        "compaction: Claude Code: the Driver agent files (autoCompactWindow); "
        "Copilot: not set by chantier; T3 Code: not set by chantier",
        "driver windows (Claude Code agent files): "
        + ", ".join(f"{r} 300000" for r in DRIVER_ROLES),
        "applies from each Driver's next take",
        "measured by: round, note, phase --note, brief --note, phase release, "
        "lease O-k renew, stack",
    ]
    _lay(surface, "repository", "context:\n  maximum: 200000\n")
    code, out, err = _cli(chantier, "playbook", "--context")
    assert code == 0, err
    assert out[1].startswith("context.maximum 200000 from ") and out[1].endswith(" [repository]")
    assert out[-1].startswith(W1.format(300000, 200000))
    code, out, err = _cli(chantier, "playbook")  # the summary after `limits:`, then the warning
    assert code == 0, err
    at = next(i for i, x in enumerate(out) if x.startswith("limits:"))
    assert out[at + 1 : at + 3] == ["context: autocompact 300000, maximum 200000 [repository]",
                                    LIMIT_SENTENCE]  # fmt: skip
    assert out[at + 3].startswith(W1.format(300000, 200000))
    code, out, err = _open(chantier)  # warned after its `next:` line, never blocked
    assert code == 0, err
    assert out[1].startswith("next: ") and out[2].startswith(W1.format(300000, 200000))


def test_with_no_plugin_the_summary_says_not_set_and_warns_nothing(
    surface: Surface, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _as_chief(monkeypatch)
    monkeypatch.setenv("CHANTIER_PLUGIN_ROOT", "")
    _lay(surface, "repository", "context:\n  autocompact: 250000\n")
    code, out, err = _cli(chantier, "playbook")
    assert code == 0, err
    at = next(i for i, x in enumerate(out) if x.startswith("context:"))
    assert out[at : at + 2] == [
        "context: autocompact 250000 [repository], maximum: not set",
        LIMIT_SENTENCE,
    ]
    assert not any(x.startswith("context warning") for x in out)
