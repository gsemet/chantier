"""`ship`'s refusal of an out-of-draft PR on the default branch whose head carries other CRs'
commits. Read-only git."""

from __future__ import annotations

from pathlib import Path

from chantier.commands.carry import _ancestor
from chantier.commands.crs import short_head
from chantier.core import no_pr
from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.git import git
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import merged_release
from chantier.core.repo import Repo
from chantier.stacks import chain


def foreign_crs(repo: Repo, d: BatchRecord, c: CrEntry, wt: Path, head: str) -> list[CrEntry]:
    """The other CRs whose commits the head carries: not merged (a release: its PR), a PR recorded
    and not handed back with no PR, their recorded head or remote tip an ancestor of the head and
    not of the remote default branch. Read-only git."""
    remote = repo.config["remote"]
    main = git(
        "rev-parse", "--verify", "--quiet", f"{remote}/{repo.config['default_branch']}",
        cwd=wt, check=False,
    )  # fmt: skip
    found = []
    for o in (x for x in d.crs if not no_pr.holds_no_place(x)):  # its hand-back named who holds it
        if o.id == c.id or o.status == "merged" or merged_release(o) or not o.pr:
            continue
        refs = [o.head] if o.head else []
        tip = git("rev-parse", "--verify", "--quiet", f"{remote}/{o.branch}", cwd=wt, check=False)
        if tip:
            refs.append(tip)
        if any(_ancestor(wt, r, head) and not (main and _ancestor(wt, r, main)) for r in refs):
            found.append(o)
    return found


def refuse_foreign(
    d: BatchRecord, foreign: list[CrEntry], c: CrEntry, on: tuple[str, str | None], head: str
) -> None:
    """Refuse a PR on the default branch, out of draft, whose head carries other CRs' commits.
    When the stack driver placed the CR and all of them sit below it in the stack, the message
    gives the stack's way out."""
    if not foreign:
        return
    pr, base = on  # the PR shipped and its base on the forge
    order = chain(d)
    ids = [x.id for x in order]
    under = order[: ids.index(c.id)] if c.stacked and c.id in ids else []
    if all(o.id in [x.id for x in under] for o in foreign):
        way = (
            f"They are below {c.id} in the stack: first put the PR back to draft on the forge, "
            f"`stack --draft {c.id}`, and ship again; then `forge-stack rebuild` (`create` when "
            f"no stack stands) puts it on {under[-1].id}'s branch ({under[-1].branch})"
        )
    else:
        way = (
            "First put the PR back to draft and ship again (it then reads PR in draft); then, "
            f"if it is to stay on {base}, rebase it onto {base} without their commits, push, "
            "and ship again"
        )
    raise ChantierError(
        f"{c.id}: {pr} is on {base} and out of draft, but its head {short_head(head)} carries "
        + ", ".join(f"{o.id} ({o.pr})" for o in foreign)
        + f": merging it would merge them too. {way}. If "
        + ", ".join(o.id for o in foreign)
        + " is already merged on the forge, ship again once `status` shows it merged",
        EXIT_PRECONDITION,
    )
