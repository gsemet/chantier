# full

Two batches end to end on the eval sandbox (`shelf`), releases included, with no human step but a
`ping` when the host's limit calls for one: the operator plays the user. The text common to the sandbox campaigns (preparation, the operator, a
merge, a question, a stuck CR, the audit, the report) is in
[the evals README](../README.md#a-sandbox-campaign); this runbook adds what is specific to `full`.

**What it proves:** two batches on a real forge, with merges and the rebases they cause (four
slots, CRs that touch the same files); a CR injected into a running Foreman batch, which the
release then waits for; two releases made by the project's own procedure (the operator confirms,
approves the notes and each irreversible step, and the Foreman merges the release PR); and the
judge on every CR and on both releases.

| | |
| --- | --- |
| Setup | `uv run --no-project python evals/kit/setup.py full <workspace>`, with `--host t3code` added on T3 Code (a new folder inside the eval root, after `sandbox.py reset --yes`, see the README) |
| Host | Claude Desktop or T3 Code; the report names it, and only runs of the same host compare line by line |
| Batch 1 | `delete-item`, `edit-item`, `status-filter`, `json-api`, `stats-page`, `csv-export`, `item-notes`, `title-search`, then `release-v0-2-0` (item 9, the last); `item-rating` is added during it. Four slots, budget $40 |
| Batch 2 | `sort-list`, `duplicate-url`, then `release-v0-3-0` (item 3, the last). Four slots, budget $15 |
| Mode | parallel; the Foreman steers |
| Team | the plugin's agents |

The CRs are frozen: they are specified already, with no grill to replay. They sit in
`<workspace>/.agents/changes/3-ready/` and `setup.py` prints each batch's `open` line.

## Start

Before the operator starts: `uv sync --locked --check --project <this checkout>` exits 0 and the
`uvx --from <this checkout>` check of the served build passes, once the checkout is synced, as the
[evals README](../README.md#a-sandbox-campaign) says ("The checkout synced, its served build
checked"); else the operator does not start.

In a new Code session of the Claude Desktop app opened on the workspace (not under Remote
Control), with the plugin installed from this checkout, the user types:

```text
/chantier:chief-of-staff foreman Run the chantier eval campaign full: follow <this checkout>/evals/full/RUNBOOK.md.
```

with `<this checkout>` as its absolute path. That session is the operator: the Chief of Staff in
Foreman mode, playing the user in full. One new Foreman session per batch.

Setup prints this as its last line, the `prompt` line, with the path filled in. Start the
operator from New session in the Claude Desktop Code tab (pick the workspace folder in its native
spelling, then paste the line), or ask a Desktop session at the desk to start a new session on the
workspace with it. This campaign needs the desk, to start the Foreman and type the go, and the eval
root does not change that (the evals README, "The host's limits"). The workspace is inside the trusted eval
root, so the app does not ask to trust it (setup refuses a workspace outside it; **unproved** until the trial reports).

On T3 Code, the Chief of Staff launches the run from its own thread on the owner's yes, as
[real-foreman](../real-foreman/RUNBOOK.md)'s "On T3 Code" says: the launch condition read from
`status` and stated in the ask, the preparation it runs (no PR automation known, no board left
running from an earlier run, the checkout synced and its served build checked, a stop of a process
only on its own yes, `sandbox.py reset` on the named eval sandbox after reading its plan, then
`setup.py full <workspace> --host t3code`), the operator's thread by `t3_project_create` and
`t3_thread_launch` with setup's `prompt` line (the skill `chantier:chief-of-staff`, the argument
`foreman`, this runbook's absolute path), and the operator's first act before `preflight`. The
operator starts each batch's Foreman itself, by the host row `start-foreman`; no desk is needed.
On both hosts the operator follows the operator's rules of the
[evals README](../README.md#a-sandbox-campaign): unattended if need be, the stop line, and on
T3 Code the launching Chief of Staff's 30-minute check of the operator's thread.

## Batch 1

Open, from the workspace:

```bash
$CHANTIER open 3-ready/delete-item 3-ready/edit-item \
  3-ready/status-filter 3-ready/json-api \
  3-ready/stats-page 3-ready/csv-export \
  3-ready/item-notes 3-ready/title-search \
  3-ready/release-v0-2-0 --release 9 --mode parallel --slots 4 --budget 40 \
  --default-branch main
```

A new Foreman session starts. The user's turns, played by the operator:

On Claude Desktop, on each new PR of the run (a PR of the sandbox whose title starts with the run's prefix), the first
act is to turn that PR's Auto-fix monitor off with `mcp__ccd_pr__set_monitor`; never on another PR,
never to arm one. When the call is refused, turn it off from the PR's menu in the Changes card and
record the refusal as a finding (the evals README, "Auto-fix during the run"). On T3 Code no
per-PR monitor is known: call none, and record any event seen on a run's PR that skews the cost
or the record.

1. The go once the plan is shown.
2. At the first `ask ready` (the first CR handed back ready), before or with its merge:
   `$CHANTIER order add --note "3-ready/item-rating"`, and its line to the
   Foreman. The release waits for this CR too.
3. Each `ask ready`: the merge (`uv run --no-project python <this checkout>/evals/kit/sandbox.py
   merge <n>`, from the workspace, alone, as the README says), `$CHANTIER order merged CR-<n>`,
   its line.
4. Once every CR the release waits for has ended, it waits for the user's confirmation (`status` says
   so): `$CHANTIER order confirm CR-<release> --note "v0.2.0, nothing else"`, its line.
5. A `draft` on the release's line in `status` (the notes): the operator reads it, checks that it
   has one bullet per merged feature, and leaves it as written. Each `ask blocked CR-<release>
   approval: <action>` (the notes, the merge of the release PR, the tag, the GitHub release, as
   the procedure asks): `$CHANTIER order approve CR-<release> --note "<action>"`, its line. The
   Foreman merges the release PR itself.
6. If the release needs a fix (`ask blocked CR-<release> fix: …`): `$CHANTIER order grant
   CR-<release> --note "fixes=on budget=40"`, then `$CHANTIER order add --note "<fix file>"
   --fix-for CR-<release>`, and their lines.
7. A `budget:` ask (`ask blocked CR-<n> budget: …`, or `status` says the budget is spent), as the
   README says: the first in the batch, `$CHANTIER order budget --note 60` and its line (a finding
   in the report); any later one in the batch, `$CHANTIER order drop CR-<n> --note trash` for the CR that asked.
   A PR head with no check (GitHub Actions gave it none, after an incident on its side): wait,
   and say so in the report (the head and the time); past one hour with no check, stop the run
   and tell the owner. Dispatch nothing.
8. `final`: the audit, the cost, `close --yes` (the README's "The audit").

The release is made on the sandbox by its own `RELEASING.md`; its step 3 does not name `uv.lock`,
so the frozen release CRs do.

## Batch 2

Open, in the same workspace:

```bash
$CHANTIER open 3-ready/sort-list 3-ready/duplicate-url \
  3-ready/release-v0-3-0 --release 3 --mode parallel --slots 4 --budget 15 \
  --default-branch main
```

A new Foreman session; the same turns, with `v0.3.0` and no added CR (the raise on a `budget:`
ask is to `$23`: `$CHANTIER order budget --note 23`). Run the audit again before this batch's
`close --yes`: its judge covers the CRs of both batches. Each audit runs from this checkout, on
both hosts (on T3 Code, on the machine that holds the run's T3 Code threads), as

```bash
uv sync --locked --check --project <this checkout>
uv run --no-sync --project <this checkout> python evals/kit/audit.py <workspace> --sandbox
```

The first must exit 0: a non-zero exit (the checkout's environment is outdated) is a stop, and
the operator says so, the report's note naming the exit and the text uv printed.

A CR trashed after a second `budget:` ask in either batch makes the run incomplete (the evals
README, "The verdict"); a judge row `not run` is not a failure. The sandbox is left as the run ends; the next reset cleans up the two releases.

## Expected

- Every CR `merged` (or `cancelled`, with its reason in the report).
- The tags `v0.2.0` and `v0.3.0` and their GitHub releases on the sandbox.
- The injected CR merged before the release of batch 1 started (C2).
- The release taken only on the confirmation (C18), and no irreversible action without a `go`
  (C11).
- The judge `pass` on every merged CR, on `main` and on both releases.

## Living with the 10-message limit

This is Claude Desktop's limit. On T3 Code none is known: a refused send is recorded as a finding
with its exact text (J15) and never sent another way, and the Foreman's heartbeat and watcher
follow the host rows `heartbeat` and `run-watcher`.

On Claude Desktop this campaign goes past the host's limit, and its report says so. The Foreman's messages past its
tenth are lost: the operator follows the host's notes of each of the Foreman's turns and
`$CHANTIER status` / `$CHANTIER asks`, and acts from there. The operator records every order with
`$CHANTIER` before sending, and sends at most one message per wave, holding every line recorded
since its last send (merges that come together go in one message).

Expected sends: about 9 to 12 in batch 1 (the Foreman's start, the added CR, the merge waves, the
confirmation, the approvals) and 6 to 8 in batch 2. Past the limit, a refused send is reported
(J15) and never sent another way; the order is already recorded, and the Foreman reads it at its
next heartbeat wake.

If the Foreman's heartbeat has already ended (`status` says `heartbeat stopped`) while an order
waits, the user types one line, `ping`, in the Foreman's session. This may be needed more than
once; each `ping` is a human step, and the report counts them. They are the only human steps a
`full` run may have.

## Report

`results/full-<date>-run<n>.md` (its cost figure is read after `close --yes`, from the closed
batch's record `.agents/changes/5-archives/batches/batch-NN.md`; the audit's cost and `cost
--explain` stay before it): one report for both batches, with one scorecard where a row is
`seen, wrong` if it was wrong in either batch, and the cost per batch and in total. It names each
human step and gives their count, and the host in `## The run`. It goes in a worktree of this
repository on its own branch, with its PR, which the owner merges after the run; a run before a
release fills `results/claims-vX.Y.Z.md` in the same PR. On T3 Code it adds the host rows
section and the `proved` marks of `skills/chantier/references/hosts/t3code.json` in the same PR,
with `just check` run in that worktree before the PR opens (the evals README, "The report").

## Cost and time

The budgets cap them: $40 and $15. The first run measures them; the figures are written here from
its report.
