"""The record of a CR that ends with no PR: what its hand-back saw, and the user's acceptance."""

from __future__ import annotations

from pydantic import Field

from chantier.core.record_base import Record


class NoPr(Record):
    """What `handback ready --no-pr` saw, and the user's acceptance: a CR that ends with no PR.
    Set while the CR is findings ready, and kept once it is done."""

    head: str = ""  # the head the hand-back checked (`CrEntry.head` is only what `ship` recorded)
    findings: str = ""  # the hand-back note: where the result is
    verdict: str = "no verdict"  # `VERIFIED`, `NOT VERIFIED` or `no verdict`, at `head`; study: ""
    verified: str | None = None  # with no verdict at `head`, the head of an older `VERIFIED`
    commits: list[str] = Field(default=[])  # the branch's own commits: `<short SHA> <subject>`
    uncounted: bool = False  # the own commits could not be counted: the branch is kept
    above: list[str] = Field(default=[])  # the CRs whose head or branch holds one of them
    pr: str | None = None  # a PR recorded on the CR, never closed by chantier
    warnings: list[str] = Field(default=[])
    note: str | None = None  # the user's words (`order accept --note`)
    accepted: str | None = None  # when the user accepted it
