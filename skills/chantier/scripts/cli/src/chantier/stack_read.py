"""Three small readings of a stack batch, from the record and the events only, that the stack's
upkeep and the final delivery's predicate (`stack_final`) both use."""

from __future__ import annotations

import re
from itertools import takewhile

from chantier.core.ids import normalize_cr
from chantier.core.records import BatchRecord, CrEntry, EventRecord
from chantier.core.repo import Repo
from chantier.stack_words import READY_TO_MERGE, STACK_READINESS, ready_word
from chantier.stacks import chain

_PAIR = re.compile(r"(?:^|\s)([^\s=]+)=\S")
GAPS = re.compile(r"\bgaps: (.*)$", re.S)


def ready_at(events: list[EventRecord], cr: str) -> str | None:
    """The time of the CR's latest ready hand-back, else None."""
    found = [e.t for e in events if e.kind == "handback" and e.cr == cr and e.result == "ready"]
    return found[-1] if found else None


def mergeable(repo: Repo, d: BatchRecord) -> list[CrEntry]:
    """The longest prefix of `chain` whose CRs all read `ready to merge`, from the record."""
    return list(takewhile(lambda x: ready_word(d, x, repo) == READY_TO_MERGE, chain(d)))


def names(text: str, ids: list[str]) -> set[str]:
    """The CRs an ask names: those of its `<cr>=<link>` pairs, the one after `stack-ready-to-merge`
    (the short form) and the one after `ready-to-merge`, when it is a CR of the batch. The `merge
    <cr> <link>` words of a full stack ask name nothing of their own."""
    found = set(_PAIR.findall(text))
    words = text.split()
    cr = normalize_cr(words[1]) if len(words) > 1 else ""
    if words[:1] and words[0] in (STACK_READINESS, "ready-to-merge") and cr in ids:
        found.add(cr)
    return found


def gaps(events: list[EventRecord], c: CrEntry) -> str:
    """The text after `gaps: ` of the CR's last `handback ready` note, unchanged."""
    found = [e for e in events if e.cr == c.id and e.kind == "handback" and e.result == "ready"]
    m = GAPS.search(str(found[-1].note or "")) if found else None
    return m[1].strip() if m else ""
