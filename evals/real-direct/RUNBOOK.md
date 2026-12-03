# real-direct

The same campaign as [real-foreman](../real-foreman/RUNBOOK.md), steered in **direct mode**: no
Foreman session, the Chief of Staff steers the batch itself. This runbook does not repeat what
both share (the CRs, the user's turns, the audit and the report): it is real-foreman, except what
follows. The text common to the sandbox campaigns is in
[the evals README](../README.md#a-sandbox-campaign).

| | |
| --- | --- |
| Setup | `uv run --no-project python evals/kit/setup.py real-direct <workspace>`, with `--host t3code` added on T3 Code (a new folder inside the eval root, after `sandbox.py reset --yes`, see the README) |
| Host | Claude Desktop or T3 Code; the report names it, and only runs of the same host compare line by line |
| CRs | the same 5 frozen CRs as real-foreman |
| Open | the real-foreman line plus `--direct`: `$CHANTIER open <the five CRs> --mode <mode> --slots 3 --budget 20 --default-branch main --direct`, with `--budget 30` on T3 Code (`setup.py` prints it) |
| Mode | chosen at launch, as in real-foreman |
| Team | the plugin's agents |

## Start

Before the operator starts: `uv sync --locked --check --project <this checkout>` exits 0 and the
`uvx --from <this checkout>` check of the served build passes, once the checkout is synced, as the
[evals README](../README.md#a-sandbox-campaign) says ("The checkout synced, its served build
checked"); else the operator does not start.

On T3 Code, the Chief of Staff launches the run from its own thread on the owner's yes, as
real-foreman's "On T3 Code" says (the launch condition read from `status` and stated in the ask,
the preparation with `--host t3code`, the operator's thread by `t3_project_create` and
`t3_thread_launch`, the operator's first act before `preflight`), with the argument `direct` in
place of `foreman`; there is no Foreman to start. The rest of this section is Claude Desktop's.

A new Code session of the Claude Desktop app on the workspace. The user pastes, with `<mode>` one
of `stack`, `parallel`, `series` and `<this checkout>` its absolute path:

```text
/chantier:chief-of-staff direct Run the chantier eval campaign real-direct in <mode> mode, in direct mode: follow <this checkout>/evals/real-direct/RUNBOOK.md.
```

Setup prints this as its last line, the `prompt` line, with the path filled in. Start the
operator from New session in the Claude Desktop Code tab (pick the workspace folder in its native
spelling, then paste the line), or ask a Desktop session at the desk to start a new session on the
workspace with it. The workspace is inside the trusted eval root, so the app does not ask to
trust it (setup refuses a workspace outside it; **unproved** until the trial reports). This campaign has no Foreman, so it can start
from the phone, under Remote Control: see the evals README, "The operator".

From a terminal, in the workspace, the equivalent is:

```text
claude "/chantier:chief-of-staff direct Run the chantier eval campaign real-direct in <mode> mode, in direct mode: follow <this checkout>/evals/real-direct/RUNBOOK.md."
```

The words "in direct mode" repeat the skill's `direct` argument: the Chief of Staff's card takes
either one.

The session is new and its own: not a Foreman session. It is the steering session ("Steering a
batch yourself", `chantier help direct-mode`): it runs `$CHANTIER preflight --direct`, `open --direct`,
claims its epoch, renames itself `[<code>] 💬 Project · CoS (Batch <nn>)`, starts
the Drivers itself and arms the heartbeat. It also plays the user in full, as in real-foreman,
under the operator's rules of the evals README on both hosts (the stop line, and on T3 Code the
launching Chief of Staff's 30-minute check of the operator's thread).

The user's turns are real-foreman's, with its first act on each new PR of the run:
On Claude Desktop, on each new PR of the run (a PR of the sandbox whose title starts with the run's prefix), the first
act is to turn that PR's Auto-fix monitor off with `mcp__ccd_pr__set_monitor`; never on another PR,
never to arm one. When the call is refused, turn it off from the PR's menu in the Changes card and
record the refusal as a finding (the evals README, "Auto-fix during the run"). On T3 Code no
per-PR monitor is known: call none, and record any event seen on a run's PR that skews the cost
or the record.

The merge (`sandbox.py merge <n>`, from the workspace, alone), the question, the stuck CR and the
`budget:` ask (the opening budget is $20, the raise is to `$30`: `$CHANTIER order budget --note
30`; on T3 Code the opening budget is $30, the raise is to `$45`: `$CHANTIER order budget --note
45`; a later ask trashes the CR that asked, `$CHANTIER order drop CR-<n> --note trash`, which makes
the run incomplete) are real-foreman's, as the README says. So is a PR head with no check after a
GitHub Actions incident: the operator waits and says so in the report (the head and the time);
past one hour with no check, it stops the run and tells the owner; it dispatches nothing. In direct mode the Chief of Staff is the steering session: after its own `order
merged <cr> --epoch <n>` it fast-forwards the workspace's main checkout, which no longer stays at
the base (the audit's J26 reads it).

**The host's limits:** there is no Foreman session, so no message goes between Desktop sessions
and the 10-message limit does not apply to this batch; on T3 Code no limit is known. Should a send
between sessions be refused anyway, on either host, report it as `full` and real-foreman say
(J15), and never send another way.

## What it proves on top of real-foreman

The direct-mode lines that the host rows (`hosts/claude-code.json`, `chantier host`) and the host
topics mark unproved:

- a Driver's `SendMessage` to `main`;
- the heartbeat in the Chief of Staff's own session;
- the `Chief of Staff, steering the batch` cost row (the steering share of the scorecard reads
  it);
- a refused force push, judged and run by the Chief of Staff with the CR's fresh Driver told by its `take` note, if one
  happens;
- `order qa` refused while the batch runs.

The report names each unproved host line it saw work. On T3 Code the same lines are read in
`hosts/t3code.json` (a Driver's `$CHANTIER msg steering`, the heartbeat, the watcher), and the
report's host rows section lists them.

## Audit and report

On both hosts (on T3 Code, on the machine that holds the run's T3 Code threads), before `close
--yes`:

```bash
uv sync --locked --check --project <this checkout>
uv run --no-sync --project <this checkout> python evals/kit/audit.py <workspace> --sandbox
```

The first must exit 0: a non-zero exit (the checkout's environment is outdated) is a stop, and
the operator says so, the report's note naming the exit and the text uv printed. The
batch's `steering` is `direct`, and the audit reads the Chief of Staff's transcript as the
steering session, from its claim on: what the Chief of Staff started for itself outside the batch
is listed apart and not audited. Then the cost, as in real-foreman (the report's figure is read
after `close --yes`, from the closed batch's record). The report goes in
`results/real-direct-<date>-run<n>.md`, with the host named, the verdict, the claims file and, on
T3 Code, the host rows section, the `proved` marks and `just check` before the PR, as
real-foreman's "Audit and report" says. Its first run follows the CR that rebuilt this campaign on
the sandbox.
