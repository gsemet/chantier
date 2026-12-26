"""A Driver's steps, in order, and the words of each (`chantier next <cr>` and the `next:` lines):
data only, light, importable by the parser. `status/advice.py` walks them; the rails keep their
refusals. The `AT_MAXIMUM_*` words are the step of the `context:` line past the maximum; the
`STACK*` and `RELEASE_*` words are the `next:` lines of `stack` and `release`.
The fields: `{cr}`, `{n}` (the CR's lease), `{h}` (the head's 7 characters), `{pr}`,
`{worktree}`, `{gate}` and `{named}` (the long gate's name, and the names when there are several),
`{remote}`, `{branch}`, `{pushed}`, `{to}` (who hears the hand-back), `{no_gate}`, and, for a head
off the chain, `{below}`, `{below_branch}` and `{rec}` (the CR below, its branch and its recorded
head's 7 characters)."""

from __future__ import annotations

from typing import NamedTuple


class Step(NamedTuple):
    """One step: its name, its words while it is not done, its other words (a failure, or no PR
    yet) and its third words, each empty when it has none."""

    name: str
    text: str
    other: str = ""
    third: str = ""


NEW_ROUND = "a new round (`round {cr} --lease {n}`)"
GATE_CALL = "`gate {cr} {gate} --lease {n}`{named}"
NO_GATE = 'chantier.yaml names no long gate: the hand-back takes --no-gate "<the project\'s rule>"'
DRIVER_STEPS = (
    Step("round", "`round {cr} --lease {n}` before the round's Coder"),
    Step(
        "in-round",
        "the round's Coder, then its reviews; commit in {worktree}; then the long gate ("
        + GATE_CALL
        + ")",
        "the round's Coder, then its reviews; commit in {worktree}; then the hand-back: " + NO_GATE,
    ),
    Step("dirty", "commit the worktree's changes: a gate, a push and a verdict bind to a commit"),
    Step(  # the head off the chain (`ship` would refuse it): lacks, moved, unreadable
        "chain",
        "rebase onto {below_branch} (the head lacks {below}'s head {rec})",
        "wait for {below}'s ship",
        "fetch (git cannot read {below}'s head {rec})",
    ),
    Step(
        "gate",
        "the long gate at {h}: "
        + GATE_CALL
        + ", or `--no-gate \"<the project's rule>\"` on the hand-back when the project's rules "
        "exempt {cr}",
        "the long gate failed at {h}: fix it in " + NEW_ROUND,
    ),
    Step("push", "`push {cr} --lease {n}` ({remote}/{branch} is {pushed})"),
    Step(
        "ship",
        "`ship {cr} {pr} --lease {n}`",
        "open the PR, then `ship {cr} <pr link> --lease {n}`",
    ),
    Step(
        "ci",
        "CI on {pr} at {h}: green, start the Verifier at {h}; red, " + NEW_ROUND,
    ),
    Step(
        "verdict",
        'the Verifier\'s `verdict {cr} VERIFIED` (or "NOT VERIFIED") at {h}, with '
        "work/verify.md's Head: line",
        "verdict NOT VERIFIED at {h}: " + NEW_ROUND,
    ),
    Step(
        "handback",
        "stop your background tasks (`host stop-own-background-task`), then "
        "`handback {cr} ready {pr}{no_gate} --lease {n}`, then send its line to {to}",
    ),
)
HANDED_BACK = "send the hand-back line above to {to}; nothing else is due from you"
# After a writing form of `stack` (the stack's lease).
STACKED = (
    "first pass on any `send to the steering session:` line above (`host "
    "driver-messages-steering-direct`); then bring each moved CR with no live Driver onto the one "
    "below it (rebase, `push <cr> --unit stack --lease {n}`, `ship <cr> <pr link>`, bottom up; a "
    "`working` CR's branch is its Driver's), then make or rebuild the forge's stack; "
    "`help stack-restack`"
)
STACK_OUT_OF_DRAFT = "`forge-stack show`, then the hand-back; `help stack-gate`"
STACK_IN_DRAFT = (
    "restack, `push <cr> --unit stack --lease {n}` and `ship <cr> <pr link>` (not a held CR, nor a "
    "`working` one: its branch is its Driver's), then `stack --out-of-draft <cr>… --lease {n}` "
    "again, naming only CRs handed back ready that have no other draft under them, are not held "
    "or parked (nor waiting on one that is) and are not barred from merging (one carrying the "
    "changes of a dropped or abandoned CR, a release included, one a running release does not "
    "wait for, or a release PR held for its grant)"
)
# After `release start`, `go` (of a working release CR, or a merge under the grant) and `published`.
_RELEASE_GO_CALL = '`release go {cr} --note "<the action>" --lease {n}`'
RELEASE_STARTED = (
    'the procedure\'s first step; `phase {cr} release "<step>" --lease {n}` before a step no '
    "command records, " + _RELEASE_GO_CALL + " before each irreversible one"
)
RELEASE_GO = (
    "do that action and only it; then the next step, with its own "
    + _RELEASE_GO_CALL
    + " if irreversible; once published, "
    '`release published {cr} --note "<version and link>" --lease {n}`'
)
RELEASE_MERGE = "merge that PR at its judged head; `help merge-under-grant`"
RELEASE_PUBLISHED = "the rest of `help release-end`"
# What a unit does past its context maximum: a CR (its `{cr}` and lease), the stack, a QA order
# (its `{folder}`). The stack's line also reaches the steering session, so it names the driver.
AT_MAXIMUM_CR = (
    'hand back now: `note {cr} "<state>" --lease {n}` if your state is not noted yet, then '
    '`handback {cr} blocked "context: <where you stopped, what is next>" --lease {n}`'
)
AT_MAXIMUM_STACK = (
    "the stack driver sends `[stack→foreman] hand-back blocked context: <where it stopped, "
    "what is next>` (`host driver-messages-steering-direct`) and ends"
)
AT_MAXIMUM_QA = (
    "remove your worktree, stop your background tasks, then reply "
    "`[qa→foreman] qa blocked context {folder}: <where you stopped, what is next>`"
)
