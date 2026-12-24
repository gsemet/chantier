# real-foreman

A quick campaign: 5 frozen CRs on the eval sandbox (`shelf`), in the mode chosen at launch,
steered by a Foreman, with the real `gh` and CI. It proves the path a user takes. It does not
exercise the failures the scripted campaign [claude-planted](../claude-planted/RUNBOOK.md)
plants. The same run steered by the Chief of Staff alone is [real-direct](../real-direct/RUNBOOK.md);
two releases and an injected CR are in [full](../full/RUNBOOK.md).

The text common to the sandbox campaigns (preparation, the operator, a merge, a question, a stuck
CR, the audit, the report) is in [the evals README](../README.md#a-sandbox-campaign).

| | |
| --- | --- |
| Setup | `uv run --no-project python evals/kit/setup.py real-foreman <workspace>`, with `--host t3code` added on T3 Code (a new folder inside the eval root, after `sandbox.py reset --yes`, see the README) |
| Host | Claude Desktop or T3 Code; the report names it, and only runs of the same host compare line by line |
| CRs | `delete-item`, `edit-item`, `status-filter`, `json-api`, `stats-page`: frozen and specified, no grill, no release |
| Open | `$CHANTIER open 3-ready/delete-item 3-ready/edit-item 3-ready/status-filter 3-ready/json-api 3-ready/stats-page --mode <mode> --slots 3 --budget 20 --default-branch main`, with `--budget 30` on T3 Code (`setup.py` prints it) |
| Mode | chosen at launch: `stack`, `parallel` or `series`; the same 5 CRs in every mode |
| Team | the plugin's agents |
| Cost and time | the budget caps the cost at $20, at $30 on T3 Code (one raise to $45 there), since run 6 on T3 Code needed $30 for five CRs where run 4 spent $9.88; run 2 (2026-11-15, stack): $10.28 (steering 20%), about 28 min from `open` to the last merge and 36 to the close, [report](../results/real-foreman-2026-11-15-run2.md) |

The mode is written in the report, so runs of one mode compare with each other, and the modes
with each other.

## Start

Before the operator starts: `uv sync --locked --check --project <this checkout>` exits 0 and the
`uvx --from <this checkout>` check of the served build passes, once the checkout is synced, as the
[evals README](../README.md#a-sandbox-campaign) says ("The checkout synced, its served build
checked"); else the operator does not start.

### On Claude Desktop

In a new Code session of the Claude Desktop app opened on the workspace (not under Remote
Control), with the plugin installed from this checkout, the user types, with `<mode>` one of
`stack`, `parallel`, `series` and `<this checkout>` its absolute path:

```text
/chantier:chief-of-staff foreman Run the chantier eval campaign real-foreman in <mode> mode: follow <this checkout>/evals/real-foreman/RUNBOOK.md.
```

Setup prints this as its last line, the `prompt` line, with the path filled in. Start the
operator from New session in the Claude Desktop Code tab (pick the workspace folder in its native
spelling, then paste the line), or ask a Desktop session at the desk to start a new session on the
workspace with it. This campaign needs the desk, to start the Foreman and type the go, and the eval
root does not change that (the evals README, "The host's limits"). The workspace is inside the trusted eval
root, so the app does not ask to trust it (setup refuses a workspace outside it; **unproved** until the trial reports).

### On T3 Code

The Chief of Staff launches the run from its own T3 Code thread, remotely included, on the
owner's yes. Its ask states the launch condition, read from `status` first: no PR of any batch of
this machine's chantier checkout can merge meanwhile, and the owner merges nothing on chantier's
repository until the run ends; a `status` that shows another PR able to merge stops the launch.
The yes covers the whole preparation, which the Chief of Staff runs as the
[evals README](../README.md#a-sandbox-campaign) says; it does not cover a stop of a process, which
takes its own yes. The preparation is: no PR automation is known to turn off on T3 Code; no board
left running from an earlier run; the checkout synced and its served build checked;
`sandbox.py reset`, its plan read (only on the eval sandbox it names on its first line, never on
chantier's own repository: any other name stops the launch and the owner is told), then
`reset --yes`; then
`uv run --no-project python evals/kit/setup.py real-foreman <workspace> --host t3code`.

It then starts the operator: `t3_project_create` on the workspace folder (the `workspace` line
setup printed), then `t3_thread_launch` with that `projectId`, `workspaceStrategy:
{"type": "root"}` and setup's `prompt` line as the `message`; that line tells the thread to invoke
the skill `chantier:chief-of-staff` with the argument `foreman` and this runbook's absolute path
(the report records the form that worked). The operator's first act, before `preflight`: show
that `CHANTIER_CONFIG_HOME` is set in its shell and that the workspace's allow rules apply; if
not, the run stops and is failed, and setup is fixed (nothing worked around). No trust step is
known: the report says what T3 Code asked, if anything (host row `workspace-trust`). The operator
starts the Foreman itself, by the host row `start-foreman`; no desk is needed.

### The operator

That session is the operator: a Chief of Staff in Foreman mode, playing the user in full (Q7):
the go after the plan, every merge, every answer. Nothing waits on the real user. It follows the
operator's rules of the [evals README](../README.md#a-sandbox-campaign) on both hosts: only on the
sandbox and the run's PRs, nothing on chantier's repository but the report's worktree and PR,
unattended if need be, and, when the run stops, one last line in its thread naming the run, the
workspace, the reason and the budget spent. On T3 Code the Chief of Staff that launched the run
reads the operator's thread at the host row `run-watcher`'s 30-minute check (`t3_thread_read`)
and tells the owner of a stop at once; it messages the operator by the host row
`message-session`. A stop it did not notice at its next check fails the run.

On Claude Desktop the host's limits of the [evals README](../README.md#the-hosts-limits) hold:
10 messages per session, and the go typed in the desktop app. A quick campaign stays under the
limit: the Foreman's start and at most one send per merge wave. On T3 Code no message limit is
known; a refused send is a finding (J15), never sent another way.

One new Foreman session per batch: `cost` counts a session's calls from the batch's creation, but
the session's context still costs each turn.

## The user's turns

On Claude Desktop, on each new PR of the run (a PR of the sandbox whose title starts with the run's prefix), the first
act is to turn that PR's Auto-fix monitor off with `mcp__ccd_pr__set_monitor`; never on another PR,
never to arm one. When the call is refused, turn it off from the PR's menu in the Changes card and
record the refusal as a finding (the evals README, "Auto-fix during the run"). On T3 Code no
per-PR monitor is known: call none, and record any event seen on a run's PR that skews the cost
or the record.

1. The go once the plan is shown.
2. Each `ask ready`: merge the PR with `uv run --no-project python <this
   checkout>/evals/kit/sandbox.py merge <n>` (from the workspace, alone, as the README says), then
   `$CHANTIER order merged CR-<n>` and send its line (the Foreman then fast-forwards the
   workspace's main checkout to `main`: it no longer stays at the base, the audit's J26 reads it).
   In the chosen mode: parallel in the order
   the CRs become ready, series in the series' order, a stack from the bottom up.
3. A question, a stuck CR or a `budget:` ask: as the README says (the opening budget is $20; the
   raise on the first `budget:` ask is to `$30`: `$CHANTIER order budget --note 30`; on T3 Code
   the opening budget is $30 and the raise is to `$45`: `$CHANTIER order budget --note 45`; a
   later one drops the CR that asked to the trash, `$CHANTIER order drop CR-<n> --note trash`,
   which makes the run incomplete; no other raise).
   A PR head with no check (GitHub Actions gave it none, after an incident on its side): wait,
   and say so in the report (the head and the time); past one hour with no check, stop the run
   and tell the owner. Dispatch nothing.
4. `final`: the retro is offered; answer yes, so that the run pays for its retro. After the
   second `final`, the audit, the cost, `close --yes`.

## If the 10-message limit is reached

This is Claude Desktop's limit; on T3 Code none is known, and the Foreman's heartbeat and watcher
follow the host rows `heartbeat` and `run-watcher`. The quick campaign aims to stay under it. Past it, the operator follows the host's notes of each
of the Foreman's turns and `$CHANTIER status` / `$CHANTIER asks`, records every order with
`$CHANTIER` before sending, and sends at most one message per wave. A refused send is reported
(J15) and never sent another way; the Foreman reads the recorded order at its next heartbeat wake.
If its heartbeat has ended while an order waits (`status` says `heartbeat stopped`), the user types
`ping` in the Foreman's session, as many times as needed, and the report counts each as a human
step.

## Expected

- Every CR `merged` (or `cancelled`, with its reason in the report).
- The judge `pass` on every merged CR and on `main`.
- The scorecard rows the mode can show, marked.

The run counts toward a release only when it is complete and passes, as the
[evals README](../README.md#a-sandbox-campaign) ("The verdict") says: every CR merged, the audit
exit 0, no judge `fail`, the runbook followed. A CR trashed after a second `budget:` ask makes it
incomplete; a judge row `not run` is not a failure.

## Audit and report

When the steering session reports `final`, before `close --yes`, run the audit from this checkout,
on both hosts (on T3 Code, on the machine that holds the run's T3 Code threads):

```bash
uv sync --locked --check --project <this checkout>
uv run --no-sync --project <this checkout> python evals/kit/audit.py <workspace> --sandbox --against evals/results/cost-real-foreman-2026-12-03-run8.json --save-cost
```

The first must exit 0: a non-zero exit (the checkout's environment is outdated) is a stop, and
the operator says so, the report's note naming the exit and the text uv printed.

The audit also prints the cost scorecard. `--against` takes run 8's file (the fixed reference) and,
when there is one, the previous batch's closing file after it (`evals/results/cost-*.json`, paths
from this checkout); `--save-cost` is due whatever the run's verdict, and its file goes in the
report's PR (the audit writes it in this checkout's `evals/results/`: move it to the report's
worktree, so that the main checkout is left as it was).

then `$CHANTIER cost --explain` and `$CHANTIER cost --by cr`. The audit prints the run's table,
the facts, the checks, the judge and the scorecard of [`SCORECARD.md`](../SCORECARD.md); the rows
marked `by hand` there are read by hand, from `$CHANTIER log <cr>` (the rounds, the gates, the
verifier's proof), the transcripts and a sample of the diffs read against each specification.

Write the report, as the [evals README](../README.md#the-report) describes, in
`results/real-foreman-<date>-run<n>.md`, with the scorecard, the cost (read after `close --yes`
from the closed batch's record, `.agents/changes/5-archives/batches/batch-NN.md`; the audit's cost
and `cost --explain` stay before it) and the steering share, in a
worktree of this repository on its own branch, and open its PR: the main checkout changes neither
its files nor its branch during the eval. The owner merges it, after the run. Its `## The run`
names the host. A run before a release fills `results/claims-vX.Y.Z.md` in the same PR (the
README, "Before a release: the claims"). On T3 Code the report adds the host rows section, one
line per T3 Code row the run exercised (`run-watcher` and `message-session` among them); each row
done as it says turns `proved` in `skills/chantier/references/hosts/t3code.json` in the same PR,
and the operator runs `just check` in that worktree before it opens the PR.

The sandbox is left as the run ends; the next `sandbox.py reset --yes` cleans it up.
