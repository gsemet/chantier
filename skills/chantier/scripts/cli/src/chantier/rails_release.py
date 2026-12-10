"""The refusals of a release and of the grant: what lets an irreversible action go."""

from __future__ import annotations

import re
from typing import Any

from chantier.core import no_pr
from chantier.core.batch import Batch
from chantier.core.clock import now
from chantier.core.errors import EXIT_BUDGET, EXIT_PRECONDITION, EXIT_USAGE, ChantierError
from chantier.core.ids import normalize_cr
from chantier.core.records import AskRecord, BatchRecord, CrEntry, read_events
from chantier.core.release_records import ReleaseGrant
from chantier.core.releases import grant_of, over_amount, release_of, waited_open
from chantier.lifecycle.stages import done_cr
from chantier.rails import check_amount, check_budget, over_budget, pending_fixes
from chantier.stack_parts import grant_told
from chantier.stack_shape import next_step, shape_blockers
from chantier.stack_words import STACK_READINESS
from chantier.stacks import chain

MAX_GRANTED_FIXES = 3
# said with each answer that turns a Driver back, so a `release go` for one of these goes no further
NO_GO_NEEDED = (
    "; pushing the branch, opening or updating the release PR and attaching its images are not "
    "irreversible: no `release go` for them"
)


def merge_done(b: Batch, c: CrEntry) -> list[str]:
    """The PR is merged: the folder goes to `3-done`, where it stays until `close` archives it.
    Returns what the Foreman should hear (the merge, then a line per link the move could not
    remove); the end of the batch's last CR is the caller's (`endpause.end_of_batch`, once its
    locks are released). A CR whose Driver handed back (its lease ended) has its agent cleared,
    so the cleanup does not keep it for a Driver that has ended."""
    kept = done_cr(b, c)
    if c.lease is not None and c.lease.ended is not None:
        held = c.agent
        b.touch(c, status="merged", agent=None)
        if held:
            b.log("agent", c.id, agent=None)
    else:
        b.touch(c, status="merged")
    return [f"merged {c.id}: moved to 3-done", *kept]


def release_merged(b: Batch, c: CrEntry) -> None:
    """The release PR is merged: that merge is the go for the rest of the procedure (the field
    `merged_pr`), which goes on with a new Driver; the next attempt opens a PR of its own."""
    c.append("notes", f"merged: {c.pr}")
    c.append("release_actions", f"merged: {c.pr or 'the release PR'}")
    b.touch(
        c,
        status="queued",
        pr=None,
        pr_base=None,
        pr_draft=None,
        head=None,
        merged_pr=c.pr or "the release PR",
    )


def _unmerged(d: BatchRecord, c: CrEntry, open_: list[CrEntry]) -> str:
    """Why a release waits: the earlier releases not finished, the CRs not merged."""
    held = [x.id for x in open_ if x.kind == "release"]
    crs = [x.id for x in open_ if x.kind != "release"]
    why = [f"{x} is not finished: releases run one at a time" for x in held] + (
        [f"{' '.join(crs)} not merged: every irreversible step waits for their merge{NO_GO_NEEDED}"]
        if crs
        else []
    )
    told = grant_told(d, c) if crs else None
    return "; ".join([*why, *([told] if told else [])])


def release_go(b: Batch, c: CrEntry, action: str) -> tuple[str, str]:
    """Spend what allows one irreversible action: `go` and why, `budget` (the batch's, or the
    release's own amount), `fix` (a fix of this release is not merged), `merge` (the CRs this
    release waits for have not all ended, which nothing lifts, or the release PR is recorded and
    not merged, which only the grant lifts: the steering session's merge), or `ask`. While the
    release PR is recorded and not merged, the answer depends on the grant alone: with none,
    `merge`; with one, `go` on the grant's why, and no approval is read or spent. After the merge,
    the release PR's merge (or the user's word to run a procedure with no release PR) is the go; a
    `go` is for that action, in that Driver: the log and the entry's recorded actions keep it."""
    grant = grant_of(b.record, c) or ReleaseGrant()
    granted = grant.autonomous > grant.published
    granted_why = (
        f"the user allowed {grant.autonomous} releases without asking; {grant.published} published"
    )
    if over_budget(b.record) or over_amount(b.record, c):
        b.log("release-go", c.id, action=action, result="budget")
        return "budget", ""
    fixes = pending_fixes(b.record.crs, c)
    if fixes:
        b.log("release-go", c.id, action=action, result="fix", fixes=fixes)
        return "fix", " ".join(fixes)
    open_ = waited_open(b.record.crs, c)
    if open_:
        b.log("release-go", c.id, action=action, result="merge", open=[x.id for x in open_])
        return "merge", _unmerged(b.record, c, open_)
    if c.pr and not granted:
        b.log("release-go", c.id, action=action, result="merge", pr=c.pr)
        return "merge", f"the release PR {c.pr} is the user's to merge{NO_GO_NEEDED}"
    if c.pr:  # the grant alone answers for the PR's merge: an approval stays
        why = granted_why
    elif c.merged_pr:
        why = f"the release PR {c.merged_pr} was merged"
    elif c.procedure:
        why = f"the user's word to run the release procedure: {c.procedure}"
    elif c.approvals:
        why = f"the user approved: {c.approvals[0]}"
        c.approvals = c.approvals[1:]
    elif granted:
        why = granted_why
    else:
        b.log("release-go", c.id, action=action, result="ask")
        return "ask", ""
    c.append("release_actions", f"go: {action}")
    b.touch(c)
    b.log("release-go", c.id, action=action, result="go", why=why)
    return "go", why


def fix_go(b: Batch, c: CrEntry, action: str) -> tuple[str, str]:
    """The Foreman merges a ready fix of a release under that release's grant, within the budget
    and the release's own amount: `go`, `budget`, or `ask` (the user merges it). A fix handed back
    with no PR has nothing to merge: its end is the user's `order accept`."""
    if no_pr.holds_no_place(c):
        raise ChantierError(
            f"no: {c.id} was handed back with no PR: there is nothing to merge; the user's word "
            f'that accepts it is `order accept {c.id} --note "<words>"`',
            EXIT_PRECONDITION,
        )
    if c.status != "ready":
        raise ChantierError(f"{c.id} is {c.status}: only a ready fix merges")
    rel = release_of(b.record.crs, c)
    grant = grant_of(b.record, rel) if rel is not None else None
    over = over_budget(b.record) or over_amount(b.record, c) is not None
    result = "budget" if over else "go" if grant is not None and grant.fixes else "ask"
    b.log("release-go", c.id, action=action, result=result)
    return result, "the user granted the release's fixes"


def check_granted_fix(b: Batch, c: CrEntry) -> None:
    """The Foreman starts a fix of release `c` only under its grant, within the budget and its
    own amount, and up to MAX_GRANTED_FIXES; past that, a fix is the user's go."""
    grant = grant_of(b.record, c)
    if grant is None or not grant.fixes:
        raise ChantierError(
            "no grant for the release's fixes: the user's go comes as `order add --fix-for`"
        )
    check_budget(b.record)
    check_amount(b.record, c)
    if sum(x.fix_for == c.id for x in b.record.crs) >= MAX_GRANTED_FIXES:
        raise ChantierError(
            f"{MAX_GRANTED_FIXES} fixes under the grant: another one is the user's go "
            f"(`order add --fix-for {c.id}`)",
            EXIT_BUDGET,
        )


GRANT = "releases=<n> fixes=<on|off> budget=<usd>"


def parse_grant(text: str) -> dict[str, Any]:
    """What the user allows without asking: a number of releases, the release's fixes started
    and merged by the Foreman, and the budget they run within. Any of the three."""
    grant: dict[str, Any] = {}
    for word in text.split():
        key, _, value = word.partition("=")
        if key == "releases" and value.isdigit():
            grant["autonomous"] = int(value)
        elif key == "fixes" and value in ("on", "off"):
            grant["fixes"] = value == "on"
        elif key == "budget" and re.fullmatch(r"\d+(\.\d+)?", value) and float(value) > 0:
            grant["budget_usd"] = float(value)
        else:
            raise ChantierError(
                f"grant: `{GRANT}`, any of them; not {word!r}; "
                '`order grant <release-cr> --note "<them>"` sets them',
                EXIT_USAGE,
            )
    if not grant:
        raise ChantierError(
            f'grant: `{GRANT}`, any of them; `order grant <release-cr> --note "<them>"` sets them',
            EXIT_USAGE,
        )
    return grant


def check_grant(grant: ReleaseGrant, budget: float | None) -> None:
    """Autonomy is always bounded by a budget: the release's own amount, or the batch's."""
    if (grant.autonomous or grant.fixes) and not (grant.budget_usd or budget):
        raise ChantierError(
            "a release grant needs a budget: its own amount (`order grant <release-cr> --note "
            '"budget=<usd>"`) or the batch budget (`open --budget`, `order budget`)',
            EXIT_USAGE,
        )


CR_READINESS = ("ready-to-merge", "pr-in-draft", "ready-locally", "findings-ready")


def readiness_key(text: str, crs: list[str]) -> tuple[str, str] | None:
    """The family and key of a readiness ask: `("cr", "CR-261")` for a per-CR word naming a CR
    of the batch, `("stack", "")` for the stack's; None for any other ask."""
    words = text.split()
    if words and words[0] == STACK_READINESS:
        return ("stack", "")
    if len(words) > 1 and words[0] in CR_READINESS:
        cr = normalize_cr(words[1])
        if cr in crs:
            return ("cr", cr)
    return None


def shape_refusal(d: BatchRecord, text: str) -> tuple[str, list[CrEntry]] | None:
    """The CR and its blockers when `text` is a per-CR `ready-to-merge` that a stack batch refuses:
    its CR is in the stack's chain and another CR of the chain has a PR or a stacked CR is open.
    None for any other ask."""
    words = text.split()
    if d.mode != "stack" or words[:1] != ["ready-to-merge"] or len(words) == 1:
        return None
    cr = normalize_cr(words[1])
    if cr not in [x.id for x in chain(d)]:
        return None
    blockers = shape_blockers(d, cr)
    return (cr, blockers) if blockers else None


def check_shape(d: BatchRecord, text: str, outside_stack: str | None) -> str | None:
    """The stack guard of `asks`: refuses (exit 2, nothing recorded) a per-CR `ready-to-merge`
    that would leave another PR of the stack behind main. With `outside_stack`, a reason
    `O-<k>: <why>` naming an open order on that CR (not a `shape:` note), lets it through and
    returns the reason; the flag on an ask the guard does not refuse is a usage error."""
    hit = shape_refusal(d, text)
    if outside_stack is not None:
        if hit is None:
            raise ChantierError(
                "--outside-stack is only for a per-CR ready-to-merge ask that the stack guard "
                'refuses; without it: `asks "<text>"`',
                EXIT_USAGE,
            )
        m = re.match(r"(O-\d+): \S", outside_stack)
        order = next((o for o in d.orders if m and o.id == m.group(1)), None)
        if (
            order is None
            or order.done
            or order.cr != hit[0]
            or order.note.lstrip().startswith("shape:")
        ):
            raise ChantierError(
                f'--outside-stack needs a reason "O-<k>: <why>" naming an open order on '
                f"{hit[0]} that carries the user's word: "
                f'`asks "ready-to-merge {hit[0]}" --outside-stack "O-<k>: <why>"`',
                EXIT_USAGE,
            )
        return outside_stack
    if hit is not None:
        cr, blockers = hit
        names = ", ".join(x.id + (" (stacked)" if x.stacked else "") for x in blockers)
        raise ChantierError(
            f"refused: {d.id} is a stack and {cr} is not alone (open: {names}): its readiness "
            f"goes up with the stack's (next: {next_step(d)}; then the stack driver's hand-back "
            'and `asks "stack-ready-to-merge …"`); a CR not in the stack\'s chain asks alone; '
            f'`--outside-stack "O-<k>: <why>"` records this ask on an open order on {cr} that '
            "carries the user's word",
            EXIT_PRECONDITION,
        )
    return None


def _marked(b: Batch, text: str) -> str:
    """Under the `final` delivery, a stack's ask (or a CR's own `ready-to-merge`, for a CR of the
    chain) sent while the one ask is not due ends with a mark saying so: recorded, not refused."""
    from chantier.stack_final import holds, mark  # noqa: PLC0415 - it reads this module
    from chantier.stack_words import is_final  # noqa: PLC0415 - it reads this module

    d = b.record
    key = readiness_key(text, [c.id for c in d.crs])
    ready_word = text.split()[:1] == ["ready-to-merge"]
    in_chain = key is not None and key[0] == "cr" and key[1] in [c.id for c in chain(d)]
    if not is_final(d) or not (key == ("stack", "") or (ready_word and in_chain)):
        return text
    events = read_events(b.repo.store, b.repo.batch_dir(b.id))
    if holds(d, events):
        return text
    return f"{text} {mark([c.id for c in chain(d) if c.status != 'ready'])}"


def not_due_line(b: Batch, aid: str) -> list[str]:
    """The line `asks` prints after an ask recorded with the `final` mark."""
    from chantier.stack_final import SEND_ONLY, marked_not_due  # noqa: PLC0415 - as above

    ask = next((a for a in b.record.asks if a.id == aid), None)
    return [SEND_ONLY] if ask is not None and marked_not_due(ask.text) else []


def record_ask(b: Batch, text: str, outside_stack: str | None = None) -> tuple[str, list[str]]:
    """What the Chief of Staff must hear stays in the state until it has read it, whatever
    becomes of the message. A readiness ask marks the earlier unread one of the same CR (of the
    stack) read. In a stack batch, `check_shape` refuses a per-CR ready ask that is not alone.
    Returns the ask's id and the ids it superseded."""
    reason = check_shape(b.record, text, outside_stack)
    text = f"{text} outside the stack: {reason}" if reason else _marked(b, text)
    aid = f"A-{len(b.record.asks) + 1}"
    crs = [c.id for c in b.record.crs]
    key = readiness_key(text, crs)
    old = [a for a in b.record.asks if key and not a.read and readiness_key(a.text, crs) == key]
    for a in old:
        a.read = now()
    cr = key[1] or None if key else None
    b.record.append("asks", AskRecord(id=aid, text=text, sent=now(), read=None))
    extra = {"outside_stack": reason} if reason else {}
    b.log("ask", cr, ask=aid, text=text, **extra)
    if old:
        b.log("asks-read", cr, asks=[a.id for a in old], superseded_by=aid)
    return aid, [a.id for a in old]
