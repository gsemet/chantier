"""Shared helpers of the release tests: releases and CRs added to an open batch, and what the
record then says."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from batch_helpers import changes, open_batch, prepared, record
from conftest import Chantier
from test_batch_end import cr

PR = "https://github.com/o/r/pull/346"
HEAD = "abc1234" + "0" * 33


def join(
    repo: Path, chantier: Chantier, title: str, *flags: object, depends: tuple[str, ...] = ()
) -> tuple[str, list[str]]:
    """`order add` of a new prepared CR; its id and the lines printed."""
    folder = prepared(repo, chantier, title)
    if depends:
        text = json.dumps({"after": [slug_of(repo, x) for x in depends]})
        (folder / "depends.json").write_text(text, encoding="utf-8")
    code, out, err = chantier("order", "add", "--note", folder, *flags)
    assert code == 0, err
    return str(record(repo)["crs"][-1]["id"]), out


def release(repo: Path, chantier: Chantier, title: str) -> str:
    return join(repo, chantier, title, "--release")[0]


def releases_after(
    repo: Path, chantier: Chantier, monkeypatch: pytest.MonkeyPatch, *titles: str, **kw: Any
) -> tuple[list[str], str]:
    """A batch of the titled CRs, then one release that waits for them."""
    ids = open_batch(repo, chantier, monkeypatch, *titles, **kw)
    return ids, release(repo, chantier, "Release one")


def slug_of(repo: Path, cr_id: str) -> str:
    return Path(cr(repo, cr_id)["path"]).name.split("-", 1)[1]


def after(repo: Path, cr_id: str) -> list[str]:
    found: list[str] = cr(repo, cr_id).get("after", [])
    return found


def untouched(repo: Path) -> bytes:
    return (changes(repo) / "4-batch" / "batch.json").read_bytes()
