"""The `main checkout: <n> behind <remote>/<default> (as of the last fetch)` line of `status` and
`status --since` (CR-550): a prepared repository behind its tracking ref of a bare remote, the CLI
called in-process; nothing printed when the lag cannot be read, in any mode, and only reads run;
and `order merged`'s `next:` line naming `help main-checkout` when the checkout is behind."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Chantier, Surface, sh
from test_leases import Led, leased  # noqa: F401 - the fixture

from chantier.commands import next_lines, orders
from chantier.core import git as git_module
from chantier.core.errors import ChantierError
from chantier.core.repo import Repo

LINE = "main checkout: 3 behind origin/main (as of the last fetch)"
COMMIT = ("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q")


def behind(checkout: Path, n: int = 3, push: bool = True) -> None:
    """The checkout's `origin` is a bare remote; its `origin/main` is `n` commits ahead of HEAD."""
    bare = checkout.parent / f"{checkout.name}-remote.git"
    sh("git", "init", "--quiet", "--bare", str(bare))
    sh("git", "remote", "set-url", "origin", str(bare), cwd=checkout)
    for k in range(n):
        sh(*COMMIT, "--allow-empty", "-m", f"ahead {k}", cwd=checkout)
    if push:
        sh("git", "push", "-q", "origin", "HEAD:main", cwd=checkout)
    sh("git", "reset", "-q", "--hard", f"HEAD~{n}", cwd=checkout)


def write_batch(remote: str = "origin") -> None:
    folder = Repo.find().changes / "4-batch"
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "id": "batch-01",
        "status": "running",
        "slots": 2,
        "settings": {"remote": remote, "default_branch": "main"},
        "crs": [{"id": "CR-1", "order": 1, "status": "working"}],
    }
    (folder / "batch.json").write_text(json.dumps(data), encoding="utf-8")
    event = {"t": "2020-01-01T00:00:00Z", "actor": "cli", "kind": "open"}
    (folder / "events.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")


def lines(chantier: Chantier) -> list[tuple[int, list[str]]]:
    """Both forms of `status`: (exit code, the lines naming the main checkout)."""
    runs = [chantier("status"), chantier("status", "--since", 0)]
    return [(code, [x for x in out if x.startswith("main checkout:")]) for code, out, _ in runs]


@pytest.mark.parametrize("dev", [False, True])
def test_a_checkout_behind_prints_the_line_in_both_forms_and_in_any_mode(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, dev: bool
) -> None:
    monkeypatch.setattr("chantier.plugin_files.is_dev_checkout", lambda: dev)
    behind(repo)
    write_batch()
    seen: list[tuple[str, ...]] = []
    real = git_module.git

    def spy(*args: str, **kw: Any) -> str:
        seen.append(args)
        return real(*args, **kw)

    monkeypatch.setattr("chantier.commands.checkout_line.git", spy)
    assert lines(chantier) == [(0, [LINE]), (0, [LINE])]
    assert {a[0] for a in seen} == {"rev-parse", "rev-list"}  # no fetch, no write


def _level(repo: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    behind(repo, 0)
    return "origin"


def _no_ref(repo: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    behind(repo, push=False)
    return "origin"


def _no_remote(repo: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    behind(repo)
    return "upstream"


def _git_fails(repo: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    behind(repo)

    def broken(*args: str, **kw: Any) -> str:
        raise ChantierError("git: no folder")

    monkeypatch.setattr("chantier.commands.checkout_line.git", broken)
    return "origin"


def _git_missing(repo: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    behind(repo)

    def missing(*args: str, **kw: Any) -> str:
        raise FileNotFoundError("git")

    monkeypatch.setattr("chantier.commands.checkout_line.git", missing)
    return "origin"


@pytest.mark.parametrize("case", [_level, _no_ref, _no_remote, _git_fails, _git_missing])
def test_nothing_is_printed_when_the_lag_is_nil_or_unreadable(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, case: Any
) -> None:
    remote = case(repo, monkeypatch)
    write_batch(remote)
    assert lines(chantier) == [(0, []), (0, [])]


@pytest.mark.parametrize("checkout", [True, False])
def test_an_external_surface_reads_the_projects_clone(
    surface: Surface, chantier: Chantier, checkout: bool
) -> None:
    """The count is the clone's (the surface's own checkout has no tracking ref); a clone folder
    that is not a checkout prints nothing."""
    behind(surface.clone)
    if not checkout:
        (surface.clone / ".git").rename(surface.clone.parent / "moved.git")
    write_batch()
    want = [LINE] if checkout else []
    assert lines(chantier) == [(0, want), (0, want)]


BEHIND = "the main checkout is 3 behind origin/main: `help main-checkout`"


# (the order's kind, its epoch, the lag read, the first due item, the `next:` lines added)
BEHIND_CASES: list[Any] = [
    ("merged", 1, (3, "origin/main"), "take CR-2", [f"next: take CR-2; {BEHIND}"]),
    ("merged", 1, (3, "origin/main"), "nothing due: wait", [f"next: {BEHIND}"]),
    ("merged", 1, None, "take CR-2", ["next: take CR-2"]),  # level or unreadable: as today
    ("merged", 1, "real", "nothing due: wait", ["next: nothing due: wait"]),  # no tracking ref
    ("done", 1, (3, "origin/main"), "take CR-2", ["next: take CR-2"]),
    ("merged", None, (3, "origin/main"), "take CR-2", []),  # a Chief of Staff's order
]


@pytest.mark.parametrize("case", BEHIND_CASES)
def test_order_merged_names_the_main_checkout_step_when_it_is_behind(
    leased: Led,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, int | None, Any, str, list[str]],
) -> None:
    kind, epoch, lag, first, want = case
    monkeypatch.setattr(orders, "order", lambda args: ["order O-1 " + kind])
    monkeypatch.setattr(next_lines, "first_due", lambda repo, d: first)
    if lag != "real":
        monkeypatch.setattr(next_lines, "main_checkout_lag", lambda repo, d: lag)
    got = next_lines.order(argparse.Namespace(kind=kind, epoch=epoch, batch=None))
    assert got == ["order O-1 " + kind, *want]
