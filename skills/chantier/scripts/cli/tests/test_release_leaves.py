"""A release that leaves its batch, comes back, or is abandoned after it did what cannot be
undone."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from batch_helpers import changes, record
from conftest import Chantier, sh
from cost_world import msg, slug
from release_world import PR, after, join, release, releases_after, untouched
from test_batch_end import cr, exists, merge, patch, started

from chantier.core.errors import EXIT_PRECONDITION

FOLDERS = {"trash": "6-trash", "ready": "3-ready", "p2": "2-backlog/P2"}
GRANT = "releases=1 fixes=on budget=5"


def steered(repo: Path, chantier: Chantier, tmp_path: Path) -> None:
    """A steering transcript with one priced call, so `close` can price the batch."""
    main = tmp_path / "claude-projects" / slug(repo) / "uuid-foreman.jsonl"
    main.parent.mkdir(parents=True, exist_ok=True)
    last = {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text"}]}
    ended = json.dumps({"type": "assistant", "message": last})
    main.write_text(msg("f0", 300) + "\n" + ended + "\n")
    ok(chantier, "foreman", "transcript", "uuid-foreman", "--epoch", record(repo)["foreman_epoch"])


def ok(chantier: Chantier, *args: object) -> list[str]:
    code, out, err = chantier(*args)
    assert code == 0, err
    return out


def acted(repo: Path, chantier: Chantier, a: str, rel: str, source: str) -> None:
    """Give the release one of the three records of what cannot be undone."""
    if source == "go":
        patch(repo, a, status="merged")
        ok(chantier, "order", "approve", rel, "--note", "tag v1")
        assert ok(chantier, "release", "go", rel, "--note", "tag v1")[0].startswith("go: tag v1")
    elif source == "merged_pr":
        patch(repo, rel, merged_pr=PR)
    else:
        patch(repo, rel, grant={"autonomous": 1, "published": 1, "fixes": False})


def test_a_working_release_with_its_pr_open_does_not_leave(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    patch(repo, rel, status="working", attempts=1, pr=PR)
    before = untouched(repo)
    for dest in FOLDERS:
        code, _, err = chantier("order", "drop", rel, "--note", dest)
        assert code == EXIT_PRECONDITION and f"is working with its release PR {PR} open" in err
    assert untouched(repo) == before


@pytest.mark.parametrize("way", ["drop", "abandon"])
def test_the_fixes_of_a_gone_release_arrive_whatever_their_order(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, way: str
) -> None:
    _, rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    other = release(repo, chantier, "Release two")
    first, _ = join(repo, chantier, "Fix one", "--fix-for", rel)
    second, _ = join(repo, chantier, "Fix two", "--fix-for", rel)
    ok(chantier, "order", "after", first, "--note", second)  # on a fix listed after it
    if way == "abandon":
        patch(repo, rel, merged_pr=PR)
    ok(chantier, "order", way, rel, "--note", "ready" if way == "drop" else "stop")
    assert {first, second} <= set(after(repo, other))


@pytest.mark.parametrize("source", ["go", "merged_pr", "published"])
def test_a_release_that_acted_is_refused_by_drop_and_cancel(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    acted(repo, chantier, a, rel, source)
    before = untouched(repo)
    for dest in FOLDERS:
        code, _, err = chantier("order", "drop", rel, "--note", dest)
        assert code == EXIT_PRECONDITION and "did what cannot be undone" in err
        assert f"order abandon {rel}" in err
    assert untouched(repo) == before
    patch(repo, rel, left_to="6-trash")
    before = untouched(repo)
    code, _, err = chantier("cancel", rel, "--epoch", 1)
    assert code == EXIT_PRECONDITION and "did what cannot be undone" in err
    assert untouched(repo) == before


@pytest.mark.parametrize(
    ("fields", "words"),
    [
        ({}, "did nothing that cannot be undone"),
        ({"status": "working", "merged_pr": PR}, "is working: abandon is taken once"),
    ],
    ids=["never-acted", "working"],
)
def test_abandon_is_refused_and_changes_nothing(
    repo: Path,
    chantier: Chantier,
    monkeypatch: pytest.MonkeyPatch,
    fields: dict[str, str],
    words: str,
) -> None:
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha")
    if fields:
        patch(repo, rel, **fields)
    before = untouched(repo)
    for target, said in ((rel, words), (a, "names a release CR")):
        code, _, err = chantier("order", "abandon", target, "--note", "stop it")
        assert code == EXIT_PRECONDITION and said in err
    assert untouched(repo) == before


def test_an_abandoned_release_keeps_what_it_did_and_the_next_one_runs(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,), first = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--budget", 10))
    second = release(repo, chantier, "Release two")
    ok(chantier, "order", "grant", first, "--note", GRANT)
    acted(repo, chantier, a, first, "go")
    fix, _ = join(repo, chantier, "Fix", "--fix-for", first)
    assert fix not in after(repo, second)
    ok(chantier, "order", "approve", first, "--note", "publish")
    out = ok(chantier, "order", "abandon", first, "--note", "the tag is wrong")
    assert any(x.startswith(f"abandoned {first}: ") for x in out) and "  go: tag v1" in out
    assert "lapsed: approval: publish" in out and any("lapsed: grant:" in x for x in out)
    c = cr(repo, first)
    assert c["status"] == "abandoned" and c["abandoned"] == "the tag is wrong"
    assert c["release_actions"] == ["go: tag v1"]
    assert not c.get("approvals") and not c.get("grant") and not record(repo).get("release")
    assert "lapsed approved: publish" in c["notes"]
    assert "abandoned: the tag is wrong" in c["notes"]
    code, _, err = chantier("release", "go", first, "--note", "tag v1")
    assert code == EXIT_PRECONDITION and f"{first} was abandoned" in err
    assert fix in after(repo, second), "its fix is an ordinary CR now"
    patch(repo, fix, status="ready", pr=PR)
    code, out, _ = chantier("release", "go", fix, "--note", f"merge {PR}")
    assert code != 0 and "no grant" in "\n".join(out)
    ok(chantier, "order", "approve", second, "--note", "tag v2")
    code, out, _ = chantier("release", "go", second, "--note", "tag v2")
    assert code == EXIT_PRECONDITION and fix in out[0]
    patch(repo, fix, status="merged")
    assert ok(chantier, "release", "go", second, "--note", "tag v2")[0].startswith("go: tag v2")


def test_an_abandoned_release_ends_the_batch_and_is_archived_by_its_word(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CHANTIER_CLAUDE_PROJECTS", str(tmp_path / "claude-projects"))
    first, last = started(repo, chantier, monkeypatch, 2, 2)
    monkeypatch.setenv("CHANTIER_BATCH", record(repo)["id"])
    steered(repo, chantier, tmp_path)
    patch(repo, last, kind="release", after=[first])
    assert merge(chantier, first)[0] == 0
    ok(chantier, "order", "approve", last, "--note", "tag v1")
    ok(chantier, "release", "go", last, "--note", "tag v1")
    patch(repo, last, status="ready", pr=PR)
    out = ok(chantier, "order", "abandon", last, "--note", "stop")
    assert f"close its PR {PR}: no branch deletion, no comment" in out
    assert record(repo)["status"] == "paused" and exists(repo, last) == (True, True)
    preview = "\n".join(ok(chantier, "close"))
    assert "kept, abandoned releases:" in preview and last in preview
    batch, kept = record(repo)["id"], cr(repo, last)
    ok(chantier, "close", "--yes")
    assert Path(kept["worktree"]).exists(), "its worktree is kept"
    assert sh("git", "branch", "--list", kept["branch"], cwd=repo), "its branch is kept"
    records = changes(repo) / "5-archives" / "batches"
    done = json.loads((records / f"{batch}.json").read_text("utf-8"))
    entry = next(c for c in done["crs"] if c["cr"] == last)
    assert entry["result"] == "abandoned"
    assert entry["abandoned"] == {"words": "stop", "actions": ["go: tag v1"]}
    text = (records / f"{batch}.md").read_text("utf-8")
    assert f'- {last} abandoned, "stop". Stays done: go: tag v1' in text


def test_a_release_that_comes_back_has_nothing_it_did_not_use(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch
) -> None:
    (a,), rel = releases_after(repo, chantier, monkeypatch, "Alpha", args=("--budget", 10))
    other = release(repo, chantier, "Release two")
    ok(chantier, "order", "grant", rel, "--note", GRANT)
    ok(chantier, "order", "approve", rel, "--note", "tag v1")
    patch(repo, a, status="merged")
    ok(chantier, "order", "confirm", rel, "--note", "run it")
    fix, _ = join(repo, chantier, "Fix", "--fix-for", rel)
    patch(repo, rel, notes=[*cr(repo, rel)["notes"], "wait: pipeline: green"])
    ok(chantier, "order", "drop", rel, "--note", "ready")
    assert fix in after(repo, other), "its fix is an ordinary CR while it is away"
    (folder,) = (changes(repo) / "3-ready").iterdir()
    code, _, err = chantier("order", "add", "--note", folder)
    assert code != 0 and "--release" in err
    ok(chantier, "order", "add", "--note", folder, "--release")
    c = cr(repo, rel)
    assert c["status"] == "queued" and c["kind"] == "release"
    assert not any(c.get(k) for k in ("approvals", "procedure")), c
    grant = c.get("grant") or {}
    assert not any(grant.get(k) for k in ("autonomous", "fixes", "published", "budget_usd"))
    assert not record(repo).get("release")
    for start in ("approved: tag v1", "procedure: run it", "wait: pipeline: green"):
        assert any(n.startswith(f"lapsed {start}") for n in c["notes"]), start
        assert not any(n.startswith(start) for n in c["notes"]), start
    assert fix not in after(repo, other), "its fix is its own again"
