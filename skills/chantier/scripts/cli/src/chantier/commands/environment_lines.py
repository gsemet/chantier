"""`chantier environments`, and what `next --epoch` says of the machines. Read only: the lines give
what the user described and what runs, and recommend no machine; a tag or a CR's need is never
compared."""

from __future__ import annotations

import argparse
import re
from itertools import takewhile

from chantier.core import environment_slots
from chantier.core.batch import read_batch, resolve_batch
from chantier.core.errors import ChantierError
from chantier.core.files import FRONTMATTER, HEADING_LINE, rel_in
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.repo import Repo
from chantier.lifecycle.links import unfenced

NEED_LINE = re.compile(r"machine:[ \t]*(\S.*?)\s*$")


def environments_(args: argparse.Namespace) -> list[str]:
    """One line per described environment; with none, the key to add."""
    repo = Repo.find(readonly=True)
    found = environment_slots.described(repo)
    if not found:
        return [
            "no environment described: add the key environments to "
            f"{environment_slots.where(repo)} (name, slots; `help config`)"
        ]
    try:
        d: BatchRecord | None = read_batch(repo, resolve_batch(repo, args.batch, paused=True))
    except ChantierError:
        if args.batch:
            raise
        d = None  # no batch here: the surface's other batches still count
    return environment_slots.lines(repo, d, found)


def _under_title(text: str) -> str | None:
    """The `machine:` line of the header, between the first heading and the next, outside a code
    block: one quoted in an example or written in a later section is no need."""
    body = FRONTMATTER.sub("", text.replace("\r\n", "\n"), count=1).removeprefix("\ufeff")
    rows = iter(unfenced(body))
    if not any(HEADING_LINE.match(x) for x in rows):
        return None
    header = takewhile(lambda x: not HEADING_LINE.match(x), rows)
    return next((m[1] for m in map(NEED_LINE.match, header) if m), None)


def need(repo: Repo, c: CrEntry) -> str | None:
    """The CR's `machine:` line, under its specification's title: a sentence to read."""
    if not c.path:
        return None
    path = repo.planning_path(c.path, "recorded CR path") / c.specification
    rel = rel_in(repo.store.root, path)
    if not repo.store.is_file(rel):
        return None
    return _under_title(repo.store.read_text(rel, errors="replace"))


def next_lines(repo: Repo, d: BatchRecord, takeable: list[str]) -> list[str]:
    """The end of `next --epoch`: each waiting CR that no due line names, and when a CR can be
    taken (`takeable`) and environments are described, the needs of the takeable and waiting CRs,
    then the environments."""
    waits = environment_slots.environment_waits(repo, d)
    out = [
        f"{w.cr} waits for {w.environment}: {w.why}"
        for w in waits
        if not w.check and w.cr not in takeable
    ]
    found = environment_slots.advised(repo) if takeable else []
    if not found:
        return out
    named = {*takeable, *(w.cr for w in waits)}
    for c in sorted(d.crs, key=lambda x: x.order):
        if c.id in named and (said := need(repo, c)):
            out.append(f"{c.id} machine: {said}")
    return [*out, "environments:", *environment_slots.lines(repo, d, found)]
