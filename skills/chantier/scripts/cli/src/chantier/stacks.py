"""Where a CR's PR sits: the stack and the base of a PR (the word a ready CR reads: `stack_words`),
and when a `take stack` is due: two ready CRs with a PR with no stack standing, one beside a
standing stack (`stack_due`; its lines: `stack_upkeep`).

Read by the commands and by the status and board views, so it lives below both."""

from __future__ import annotations

from collections.abc import Iterable

from chantier.core.errors import EXIT_PRECONDITION, ChantierError
from chantier.core.no_pr import in_no_chain, out_of_place
from chantier.core.records import BatchRecord, CrEntry
from chantier.core.releases import (
    fix_apart,
    is_change,
    is_leaving,
    marked,
    merged_release,
    ranked,
)
from chantier.core.repo import Repo
from chantier.rails import (
    ENDED,
    apart,
    base_owner,
    is_held,
    out_of_order,
    series_predecessor,
)
from chantier.stack_apart import held_lines as held_lines  # noqa: PLC0414 - re-exported, moved out for size

FORMING = 2  # the ready CRs with a PR, not stacked yet, that make a stack due with none standing


def refuse_held(c: CrEntry) -> None:
    """`take <cr>` of a held CR: refused, it stays held until the user's `order unhold`."""
    if is_held(c):
        raise ChantierError(
            f"{c.id} is held (order {c.held}): only the user's `order unhold {c.id}` releases it",
            EXIT_PRECONDITION,
        )


def held_text(c: CrEntry) -> str:
    """What a held CR waits for: its way back, the user's `order unhold`."""
    where = {"ready": " out of the stack", "queued": ", queued, out of the order"}.get(c.status, "")
    return f"held{where} (order {c.held}): `order unhold {c.id}`"


def in_order(b_data: BatchRecord, landed: frozenset[str] = frozenset()) -> list[CrEntry]:
    """The open CRs that stand in the order of a stack or a series, bottom first
    (`releases.ranked`: each release above every CR it waits for, below every other). Outside it:
    a fix of a release that stays, a release whose PR is merged (for the order it counts as
    merged), a CR held, parked or depending on one, a study or pruning CR not placed, and
    a CR `out_of_place` (ended, of `landed`: seen merged on the forge, see
    `forge reader.journal.seen_merged`, or handed back with no PR)."""
    return [
        x
        for x in ranked(b_data.crs)
        if not out_of_place(x, landed)
        and not in_no_chain(x)
        and not fix_apart(b_data.crs, x)
        and not merged_release(x)
        and not out_of_order(b_data.crs, x, b_data.mode)
    ]


def chain(b_data: BatchRecord) -> list[CrEntry]:
    """The stack as it stands: `in_order` in a stack batch, [] otherwise. A fix CR sits outside
    it, on the default branch. What a partial merge leaves forms the next stack, so the first CR
    left stands on the default branch; a CR added by `order add` goes on top, under each release
    that waits for it."""
    return in_order(b_data) if b_data.mode == "stack" else []


def under_without(
    b_data: BatchRecord,
    c: CrEntry,
    gone: Iterable[str],
    landed: frozenset[str] = frozenset(),
) -> list[CrEntry]:
    """The CRs under `c` in the order of a stack or a series once the CRs of `gone` are out
    of it, nearest first: `in_order`'s, none of `gone`, none leaving the batch."""
    order = [x.id for x in ranked(b_data.crs)]
    under = set(order[: order.index(c.id)]) - set(gone)
    found = reversed(in_order(b_data, landed))
    return [x for x in found if x.id in under and not is_leaving(x)]


def stacked_on(b_data: BatchRecord, c: CrEntry, gone: Iterable[str]) -> str:
    """The CR, else the default branch, that `c` is restacked on without the CRs of `gone`:
    the nearest one under it that has a PR, so its branch is there to stand on."""
    below = under_without(b_data, c, gone)
    return next((x.id for x in below if x.pr), "the default branch")


def top_cr(
    b_data: BatchRecord, release: CrEntry | None = None, landed: frozenset[str] = frozenset()
) -> CrEntry | None:
    """In an ordered batch (stack, series), the highest open CR under `release` in the order: the
    branch it starts on and its PR sits on. With no release, the highest open change CR."""
    if b_data.mode not in {"stack", "series"}:
        return None
    open_ = in_order(b_data, landed)
    if release is None:
        under = [x for x in open_ if x.kind != "release"]
    else:
        order = [x.id for x in ranked(b_data.crs)]
        at = order.index(release.id) if release.id in order else len(order)
        under = [x for x in open_ if order.index(x.id) < at]
    return under[-1] if under else None


def next_merge(b_data: BatchRecord) -> CrEntry | None:
    """In an ordered batch (stack, series), the CR the user merges next: the first, in order, that
    is open, a release with CRs above it included. A fix CR does not count, nor a release with no
    other CR left over it or under it. None in a parallel batch: the record names no next merge
    there."""
    if b_data.mode not in {"stack", "series"}:
        return None
    open_ = in_order(b_data)
    return open_[0] if any(x.kind != "release" for x in open_) else None


def _open_after(
    b_data: BatchRecord, c: CrEntry, landed: frozenset[str] = frozenset()
) -> list[CrEntry]:
    """The dependencies of `c` still open (not `out_of_place`), in the order of `after`."""
    found = {x.id: x for x in b_data.crs}
    return [found[i] for i in c.after if i in found and not out_of_place(found[i], landed)]


def forming(b_data: BatchRecord) -> list[CrEntry]:
    """The CRs of `chain` that a stack could take now, in order: neither a release nor a fix,
    `ready` with a PR, every open dependency `ready` too. `stack_due`'s per-CR test."""
    return [
        x
        for x in chain(b_data)
        if x.kind != "release"
        and x.status == "ready"
        and x.pr
        and all(y.status == "ready" for y in _open_after(b_data, x))
    ]


def standing(b_data: BatchRecord) -> bool:
    """A stack stands: an open CR of `chain` is `stacked` (after a partial merge too: what remains
    is the stack). A stack merged whole, or none of whose CRs is open, stands no more."""
    return any(x.stacked for x in chain(b_data))


def needed(b_data: BatchRecord) -> int:
    """The CRs of `forming`, not stacked yet, that make a `take stack` due: one beside a standing
    stack (it joins the top), `FORMING` (two) when none stands."""
    return 1 if standing(b_data) else FORMING


def stack_due(b_data: BatchRecord) -> list[CrEntry]:
    """The CRs that make a `take stack` due, in `chain` order, else []. Due, each time it holds:
    a running stack batch, no stack driver recorded, and `needed` CRs or more of `forming` (the
    chain's CRs, the release and a fix aside, `ready` with a PR and with every open dependency
    `ready` too) not placed by `stack` yet: two with no stack standing, one beside a standing
    stack. A stacked CR is already in the stack and is not named; a merged or cancelled one is not
    in `forming`, so it counts for nothing."""
    d = b_data
    if d.mode != "stack" or d.status != "running" or d.stack_agent:
        return []
    due = [x for x in forming(d) if not x.stacked]
    return due if len(due) >= needed(d) else []


def _below_with_pr(
    b_data: BatchRecord, c: CrEntry, landed: frozenset[str] = frozenset()
) -> tuple[int, CrEntry] | None:
    """The first CR with a PR (so its branch is on the remote) found walking `chain` down from
    `c`, with its place in the chain; None when no CR below `c` has one. A CR of `landed` has
    none to count."""
    order = chain(b_data)
    ids = [x.id for x in order]
    top = ids.index(c.id) if c.id in ids else 0
    return next(
        (
            (i, order[i])
            for i in range(top - 1, -1, -1)
            if order[i].pr and order[i].id not in landed
        ),
        None,
    )


def _start_candidate(
    b_data: BatchRecord, c: CrEntry, landed: frozenset[str] = frozenset()
) -> tuple[int, CrEntry] | None:
    """`_below_with_pr`'s pair when that CR is handed back `ready` and carries no changes of a CR
    that left, else None: the walk never goes further down."""
    below = _below_with_pr(b_data, c, landed)
    startable = below is not None and below[1].status == "ready" and not marked(below[1])
    return below if startable else None


def _nearest_open(
    b_data: BatchRecord, c: CrEntry, landed: frozenset[str] = frozenset()
) -> tuple[int, CrEntry] | None:
    """The open dependency of `c` that sits highest in `chain`, whatever its place in `after`,
    with that place; a dependency outside the chain (a fix CR) ranks below every CR of it (-1)."""
    ids = [x.id for x in chain(b_data)]
    open_ = [x for x in _open_after(b_data, c, landed) if not in_no_chain(x)]  # no branch of theirs
    ranked = [(ids.index(x.id) if x.id in ids else -1, x) for x in open_]
    return max(ranked, key=lambda r: r[0], default=None)


def start_on_for(
    b_data: BatchRecord, c: CrEntry, landed: frozenset[str] = frozenset()
) -> str | None:
    """The branch a CR taken from `queued` is to start on, to record on it: in a stack batch, for
    a change CR with no open dependency, the branch of the nearest CR below it in `chain` that has
    a PR, when that CR is handed back `ready` (`_start_candidate`), else None (the default
    branch); in a series batch, the branch of an open `series_predecessor` (the one `start_base`'s
    series rule gives). None in a parallel batch and for any other CR; a stack CR with an open
    dependency gets none, its base follows its dependencies' places. A CR of `landed` (its PR seen
    merged on the forge) reads as ended, and no CR starts on the branch of one that carries a
    release's changes. None for a CR `in_no_chain`: it starts on the default branch."""
    if in_no_chain(c):
        return None
    if b_data.mode == "series":
        pred = series_predecessor(b_data.crs, c)
        on = pred is not None and _open_pred(pred, landed) and not marked(pred)
        return pred.branch if pred and on else None
    if b_data.mode != "stack" or not is_change(b_data.crs, c) or _open_after(b_data, c, landed):
        return None
    cand = _start_candidate(b_data, c, landed)
    return cand[1].branch if cand else None


def _open_pred(pred: CrEntry, landed: frozenset[str]) -> bool:
    """A series predecessor whose branch is still to stand on: not merged, as a CR or as a
    release whose PR is merged, nor seen merged."""
    return not (merged_release(pred) or out_of_place(pred, landed))


def _start_owner(b_data: BatchRecord, c: CrEntry, landed: frozenset[str]) -> CrEntry | None:
    """The CR that owns `c.start_on` when it is neither ended (nor in `landed`, nor a release
    whose PR is merged) nor out of order."""
    owner = next((x for x in b_data.crs if x.branch == c.start_on), None) if c.start_on else None
    live = (
        owner is not None
        and not in_no_chain(owner)
        and not out_of_place(owner, landed)
        and not merged_release(owner)
        and not out_of_order(b_data.crs, owner, b_data.mode)
    )
    return owner if live else None


def _live_start(b_data: BatchRecord, c: CrEntry, landed: frozenset[str] = frozenset()) -> bool:
    """True when `c.start_on` names the branch of a CR that is neither ended (nor in `landed`)
    nor out of order, and that sits below `c` in `chain`: an order that puts it above `c` (or out
    of the chain) ends the rule."""
    owner = _start_owner(b_data, c, landed)
    if owner is None:
        return False
    ids = [x.id for x in chain(b_data)]
    return c.id not in ids or (owner.id in ids and ids.index(owner.id) < ids.index(c.id))


def _dependent_base(b_data: BatchRecord, c: CrEntry) -> str | None:
    """The shared base rule: a dependent's base is the branch of the last out-of-order CR among
    its candidates; None for a CR that is not a dependent (or is a release or its fix)."""
    if not is_change(b_data.crs, c):
        return None
    owner = base_owner(b_data.crs, c, b_data.mode)
    return owner.branch if owner is not None else None


def _outside_base(b_data: BatchRecord, c: CrEntry, default: str) -> str | None:
    """The base of a CR out of order, before the series and stack rules: an apart CR and one
    `in_no_chain` are on the default branch, a dependent on its base owner's branch; None for
    any other CR."""
    return default if apart(c) or in_no_chain(c) else _dependent_base(b_data, c)


def stack_start(
    b_data: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str] = frozenset()
) -> str:
    """The branch a CR of a stack batch starts on, and the place the record gives it until
    `stack` places it (a CR that is neither a release nor a fix). First match wins:
    1. its `start_on`, recorded at its take, while the CR that owns that branch is open and sits
       below it in `chain` (a reorder that puts the owner above ends the rule);
    2. a CR taken, not placed, with no open dependency: the default branch (it started there, or
       its `start_on` owner has ended); but when that owner is open and now above it, the base a
       queued CR gets (rule 3a);
    3. a CR not placed: a. queued, no open dependency: the start candidate's branch (the nearest
       CR below it in `chain` with a PR, when that CR is `ready`), else the default branch;
       b. with an open dependency, queued or taken: its highest open dependency's branch
       (`_nearest_open`), no start candidate;
    4. a placed CR whose `start_on` owner has ended: the nearest CR below it in `chain` that has
       a PR (whatever its status), unless an open dependency sits higher (its branch), with none
       below the nearest open dependency's branch, else the default branch.
    A CR of `landed` (its PR seen merged on the forge) reads as ended in every rule."""
    default: str = repo.config["default_branch"]
    if _live_start(b_data, c, landed):
        return str(c.start_on)
    dep = _nearest_open(b_data, c, landed)
    if not c.stacked:
        moved = c.status != "queued" and _start_owner(b_data, c, landed) is not None
        cand = _start_candidate(b_data, c, landed) if c.status == "queued" or moved else None
        pick = dep or cand
        return pick[1].branch if pick else default
    below = _below_with_pr(b_data, c, landed)
    pick = dep if below is None or (dep is not None and dep[0] > below[0]) else below
    return pick[1].branch if pick else default


def start_base(
    b_data: BatchRecord, c: CrEntry, repo: Repo, landed: frozenset[str] = frozenset()
) -> str:
    """The branch a CR starts on. A release in an ordered batch: the branch of the highest open CR
    under it, with none or once its PR is merged the default branch. A series batch: the previous
    CR's branch. A stack batch, for a change CR: `stack_start`. Otherwise (a parallel batch, a
    release's fix): the branch of its last open dependency in the order of `after`, else the
    default branch. One `in_no_chain` has the default branch, and no CR has its. `landed`: CRs
    seen merged on the forge, read as ended."""
    default: str = repo.config["default_branch"]
    if c.kind == "release":
        top = None if merged_release(c) else top_cr(b_data, c, landed)
        return top.branch if top else default
    if (outside := _outside_base(b_data, c, default)) is not None:
        return outside
    if b_data.mode == "series":
        pred = series_predecessor(b_data.crs, c)
        return pred.branch if pred and _open_pred(pred, landed) else default
    apart_fix = fix_apart(b_data.crs, c)
    stackable = b_data.mode == "stack" and not apart_fix
    owner = next((x for x in b_data.crs if x.branch == c.start_on), None) if c.start_on else None
    held_owner = (
        owner is not None
        and owner.status not in ENDED
        and out_of_order(b_data.crs, owner, b_data.mode)
    )
    if stackable and not held_owner and (not c.stacked or c.start_on):  # an owner out of order
        return stack_start(b_data, c, repo, landed)
    if c.after and not apart_fix:
        open_ = [x for x in _open_after(b_data, c, landed) if not in_no_chain(x)]
        if open_:
            return open_[-1].branch
    return default


def stack_base(
    b_data: BatchRecord,
    c: CrEntry,
    repo: Repo,
    planned: bool = False,
    *,
    landed: frozenset[str] = frozenset(),
) -> str:
    """The base its PR has. A CR placed by `stack` sits on the one below it in the chain (the
    first on the default branch), whatever its `after`. A change CR not placed yet has
    `stack_start`'s base, for either value of `planned`. A release sits on the highest open CR
    under it; a release's fix keeps `start_base`'s result (`planned` only matters for that fix's
    place, the default branch). `landed`: the CRs seen merged on the forge, read as ended (the
    stacked rule skips them, `stack_start` and `start_base` take them as they are)."""
    default: str = repo.config["default_branch"]
    if c.kind == "release" or in_no_chain(c):
        return start_base(b_data, c, repo, landed)
    if (outside := _outside_base(b_data, c, default)) is not None:
        return outside
    if not c.stacked:
        if not fix_apart(b_data.crs, c):
            return stack_start(b_data, c, repo, landed)
        if not planned:
            return start_base(b_data, c, repo, landed)
    order = chain(b_data)
    i = next((n for n, x in enumerate(order) if x.id == c.id), 0)
    # a change not placed and with no PR (a repair CR just added) has no branch yet
    under = [x for x in order[:i] if x.stacked or x.pr or x.kind == "release"]
    return next((x.branch for x in reversed(under) if x.id not in landed), default)


def off_place(d: BatchRecord, c: CrEntry, repo: Repo) -> tuple[str, str] | None:
    """For a working CR whose PR is not on its place in the stack: the base its PR is on (as
    `ship` last read it) and the CR (else the branch) it is to be stacked on. None otherwise,
    and for a CR with no `pr_base` recorded (no forge read to doubt it)."""
    if c.status != "working" or not c.pr or not c.pr_base or d.mode != "stack":
        return None
    planned = stack_base(d, c, repo, planned=True)
    if c.pr_base == planned:
        return None
    below = next((x.id for x in d.crs if x.branch == planned), planned)
    return c.pr_base, below


def to_come(d: BatchRecord, c: CrEntry, repo: Repo) -> bool:
    """True when `c` is not in the stack as it stands: it has no PR, or its working PR is off its
    place, or it is working and not placed by the stack driver yet (`stack <cr>...` has not named
    its PR)."""
    return (
        not c.pr or off_place(d, c, repo) is not None or (c.status == "working" and not c.stacked)
    )
