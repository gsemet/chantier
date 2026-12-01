"""A release PR its grant keeps a draft: `forge-stack` passes it on both forges and stops the
mergeable part under it, an abandoned release is named apart, and the user is told what they
merge."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from batch_helpers import record, write_record
from conftest import Chantier
from release_world import releases_after
from test_batch_end import patch
from test_stack_hold import FakeForge

from chantier.commands import forge_stack_gitlab as gl

GITHUB = "https://github.com/o/r/pull/{}"
GITLAB = "https://gitlab.com/o/r/-/merge_requests/{}"
BASES = {1: "main", 2: "b/1", 3: "b/2"}
HEAD = "b" * 40
TOP = 3


class DraftForge(FakeForge):
    """The forge's stack with its top PR a draft."""

    def shape(self, stack: dict[str, Any]) -> dict[str, Any]:
        found = super().shape(stack)
        for p in found["pull_requests"]:
            p["draft"] = p["number"] == TOP
        return found


def granted(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, link: str
) -> tuple[list[str], str]:
    """A stack of two CRs ready out of draft under a release ready as a draft, which its grant
    lets the steering session merge; the CR ids and what `order grant` printed."""
    (a, b), rel = releases_after(
        repo, chantier, monkeypatch, "Alpha", "Beta", args=("--mode", "stack", "--budget", 10)
    )
    data = record(repo)
    for i, c in enumerate(data["crs"], 1):
        c.update(status="ready", pr=link.format(i), pr_draft=i == TOP, pr_base=BASES[i])
        c.update(branch=f"b/{i}", stacked=True, order=i, attempts=1)
    data["crs"][1]["head"] = HEAD
    write_record(repo, data)
    code, out, err = chantier("order", "grant", rel, "--note", "releases=1")
    assert code == 0, err
    return [a, b, rel], "\n".join(out)


def told(number: int, below: str, rel: str) -> str:
    return (
        f"merge the PRs under it yourself, from {GITHUB.format(number)} ({below}); {rel}'s "
        "release PR is not yours: the grant lets the steering session merge it"
    )


def test_the_user_is_told_what_they_merge_under_a_granted_release(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a, b, rel), said = granted(repo, chantier, monkeypatch, GITHUB)
    words = told(2, b, rel)
    assert words in said
    code, out, err = chantier("status")
    assert code == 0, err
    (batch,) = [x for x in out if x.startswith("batch:")]
    assert words in batch
    (line,) = [x for x in out if x.startswith("handed back:") and rel in x]
    assert "PR in draft" in line and "do not merge: held for its grant" in line
    code, _, err = chantier("stack", "--out-of-draft", rel)
    assert code != 0 and f"{rel}: it stays a draft: it is held for its grant" in err
    patch(repo, b, status="working")  # a CR it waits for is open again: the refusal says it too
    _, out, _ = chantier("release", "go", rel, "--note", f"merge {GITHUB.format(TOP)}")
    assert f"{b} not merged" in out[0] and told(1, a, rel) in out[0]


def test_forge_stack_show_passes_a_held_release_draft_on_github(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    granted(repo, chantier, monkeypatch, GITHUB)
    forge = DraftForge(BASES, [1, 2, TOP])
    monkeypatch.setattr("chantier.commands.forge_stack.gh", forge)
    monkeypatch.setattr("chantier.commands.forge_stack_gh.gh", forge)
    code, out, err = chantier("forge-stack", "show")
    assert code == 0, "\n".join(out) + err
    assert (
        "ready to merge: open, 3 PRs in order, partial stack mergeable below bbbbbbb (#2, 2 PRs), "
        "drafts on top #3, the release on top"
    ) in out[0]


def test_forge_stack_show_passes_a_held_release_draft_on_gitlab(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    granted(repo, chantier, monkeypatch, GITLAB)
    mrs = [
        {
            "iid": n,
            "state": "opened",
            "target_branch": BASES[n],
            "source_branch": f"b/{n}",
            "draft": n == TOP,
        }
        for n in BASES
    ]

    def fake(
        path: str, host: str, method: str = "GET", fields: dict[str, str] | None = None
    ) -> Any:
        assert method == "GET"
        if path.endswith("merge_requests"):
            return [m for m in mrs if m["target_branch"] == (fields or {})["target_branch"]]
        return mrs[int(path.rsplit("/", 1)[1]) - 1]

    monkeypatch.setattr(gl, "glab", fake)
    code, out, err = chantier("forge-stack", "show")
    assert code == 0, "\n".join(out) + err
    assert (
        "ready to merge: open, 3 MRs in order, partial stack mergeable below bbbbbbb (!2, 2 MRs), "
        "drafts on top !3, the release on top"
    ) in out[0]


def test_forge_stack_names_an_abandoned_releases_pr_apart(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (_, _, rel), _ = granted(repo, chantier, monkeypatch, GITHUB)
    data = record(repo)
    data["crs"][2].update(status="abandoned")
    write_record(repo, data)
    forge = FakeForge(BASES, [1, 2, TOP])
    monkeypatch.setattr("chantier.commands.forge_stack.gh", forge)
    monkeypatch.setattr("chantier.commands.forge_stack_gh.gh", forge)
    code, out, _ = chantier("forge-stack", "show")
    assert code != 0
    assert f"check 2: dropped #3 ({rel}): close it" in "\n".join(out)
