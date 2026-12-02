# real-foreman, 2026-12-02, run 6 (T3 Code)

**Verdict:** passed with findings, but it does not count toward a release. All 5 CRs merged and
the judge passes all 6 heads (the 5 CRs and `main`). The audit exited 1: 13 of its 509 checks
failed, and by the rule of the evals README ("The verdict") an audit exit other than 0 keeps a
run from counting. One of the 13 (J5 on CR-105) is the same misreading of a stack merge as in run 4.
The others need a look (findings 6 to 9). It took 2 h 30 min from `open` to the last merge and cost
$26.31, 2.7 times run 4, mostly because of a GitHub Actions incident (finding 1) and a $20 budget
that was too small (finding 3).

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 6, 2026-12-02 |
| PR prefix | `[eval 6 2026-12-02 real-foreman]` |
| chantier at setup | 0.15.1, commit `882959a24f661150ef16b3d7207467e00e027a1a` |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: claude-sonnet-5-5 (1) |
|  | coder: claude-sonnet-5-5 (7) |
|  | conflict-resolver: claude-sonnet-5-5 (6) |
|  | cr-driver: claude-sonnet-5-5 (6) |
|  | inspector: claude-sonnet-5-5 (12) |
|  | investigator: claude-sonnet-5-5 (4) |
|  | retro-critic: claude-opus-5-5 (1) |
|  | stack-driver: claude-sonnet-5-5 (2) |
|  | verifier: claude-sonnet-5-5 (15) |

Host: T3 Code, Windows, the Claude provider (`claude-sonnet-5-5`; the retro-critic ran on
`claude-opus-5-5`). No earlier report of this campaign in the results folder is a T3 Code run, so there is none to
compare line by line; runs 2 and 4 ran on Claude Desktop.

## What was tested

The sandbox project `shelf` is a small reading list served on the web. Five frozen, specified CRs
ran in one batch in **stack** mode with 3 slots and a $20 budget: delete-item (CR-101), edit-item
(CR-102), status-filter (CR-103), json-api (CR-104) and stats-page (CR-105). A Foreman steered the
batch from its own T3 Code thread. The operator (a Chief of Staff in forced Foreman mode, in its
own thread) played the user in full: the go, every merge, the budget answer, the audit and the
close. A Chief of Staff in another thread had launched the operator on the owner's yes; the
operator asked it one question (finding 2).

This was the second start of run 6. The first start stopped before any batch was opened (finding
5); the same workspace and sandbox base were reused, and no PR existed yet.

Not covered: Claude Desktop, Copilot, GitLab, a release, a QA order, a parallel or series batch.

## What happened

Times are UTC, 2026-12-02. The batch opened at 16:00:02. The PRs were #25 (CR-101), #26 (CR-102),
#27 (CR-103), #29 (CR-104) and #28 (CR-105). The batch closed at 18:34:25.

- **CR-101 delete-item** (PR 25): 1 round, no conflict. The Foreman's ask A-1 (a partial stack
  mergeable below `5ab2a18`) came first. The operator merged the bottom PR #25 at 16:21:58
  (it had a green check), recorded `order merged CR-101` and sent the line.
- **CR-102 edit-item** (PR 26): 1 round. Its PR was based on CR-101's branch and had no CI check
  until the stack driver retargeted it to `main`. The operator merged it at 16:44:23 on the Foreman's
  ask A-2, with a green `test` at `bab09c6`.
- **CR-103 status-filter** (PR 27): 1 round. After CR-102 merged, the stack driver rebased it to
  `26d2cce`; the forge listed no check for about 10 minutes. The operator merged it at 17:10:50 on a
  fresh ask (A-4) with a green check. One slip is in finding 4.
- **CR-104 json-api** (PR 29): 2 rounds, the most expensive CR (at least $7.71). A conflict-resolver
  and several restacks went into it. The forge listed no CI check at 6 of its heads (finding 1).
- **CR-105 stats-page** (PR 28): 2 rounds. It stood on CR-104's branch to the end.

**Merge.** The forge refused a stack of one PR (HTTP 422), so the native stacks #31 and #32 dissolved
after the merges of CR-102 and CR-103 and the stack driver rebuilt them (the retro says so; finding
10). The batch therefore merged in four waves: #25, #26, #27, then #29 and #28 in one stack merge:
`sandbox.py merge 28` printed "merged PR #29 #28 at 0b8d96a into main by rebase (one stack merge,
merged)" at 18:29:38. The first try of that merge, at 17:52, was refused by the tool (finding 1).

**Budget.** The Foreman's ask A-3 (budget) came at $18.19 of $20 with CR-104 and CR-105 still
open. The operator raised it once, to $30 (`order budget --note 30`, order O-3), as the runbook
says. No CR was dropped. The batch ended at $26.31.

**Questions, auto-fix, messages.** No question reached the user, no CR was stuck. No PR monitor was
called (T3 Code has none), and no event on a run's PR skewed the cost. The operator sent the Foreman
7 messages and 1 to the launching Chief of Staff; none was refused and no `ping` was needed (J15).

**Retro and close.** The Foreman wrote the retro; the critic kept 3 points and dropped 3. After
`final` the operator ran the audit (finding 2), `cost --explain`, `cost --by cr`, and closed the
batch on its own yes. It then removed the merged CRs' worktrees and branches; two folders could not
be deleted (finding 8).

## Findings

1. **GitHub Actions incident: no CI check, or a late one, at many heads.** The Foreman found the
   incident on githubstatus.com ("Incident with Webhooks and Actions", started 16:26Z, unresolved at
   17:44Z). The forge listed no check at `5ab2a18`, `0446f3e`, `7cd4664`, `2e61348`, `f4cf8ab`,
   `c79c06a` and `882d35f` (the run for `882d35f` came late). The Drivers waited on it; four extra
   restack pushes were made, and the ask A-5 was sent with no CI proof behind it (A-6 had it). At 17:59
   `gh api` showed 0 check runs and 0 Actions runs at `f4cf8ab` and `c79c06a`, and the merge tool
   refused, exact text (the home folder written `<home>`): "sandbox.py: refused: PR #28 is in a stack whose merge takes #29: PR #29 has
   no check at its head f4cf8ab after waiting 300 s; nothing merged". The operator did not go round
   it; the merge came when green checks were listed at `ec7510d` and `0b8d96a` (18:29). What to do:
   the retro's point is right: add a `workflow_dispatch` trigger to the sandbox's `ci` workflow so a
   run can start on a head with no new push, and say so in the sandbox's rules. This run's cost and
   time are inflated by it; compare runs with that in mind.
2. **The audit's command could not run, and its cost section failed too.** The runbook's audit
   command (`uv run --locked --project <checkout> python evals/kit/audit.py <workspace> --sandbox`)
   failed, exit 2, exact text (home folder written `<home>`): "Building chantier @ file:///<home>/Projets/chantier / Built
   chantier @ file:///<home>/Projets/chantier / error: failed to remove file
   `<home>\Projets\chantier\.venv\Lib\site-packages\../../Scripts/chantier.exe`: Le
   processus ne peut pas accéder au fichier car ce fichier est utilisé par un autre processus. (os
   error 32)". Cause (the launching Chief of Staff's word): it had touched the date of
   `pyproject.toml` to refresh uvx's stale cached build before this start, so `--locked` wanted to
   rebuild the checkout's venv, and that venv's `chantier.exe` was held by the Chief of Staff's own
   `serve` and two `watch` processes (read with `Get-CimInstance`: chantier.exe PIDs 13300, 36112 and
   28360). The venv was in sync at the stack head (`uv sync --locked --check`, exit 0). **Deviation
   of the audit step, on the launching Chief of Staff's word:** the audit ran with `--no-sync`
   (`uv run --no-sync --project <home>/Projets/chantier python …/audit.py <workspace>
   --sandbox`); no process was stopped. Even so, the audit's own `## Cost` section printed the same
   error twice (it calls `$CHANTIER cost` through `uv run`, with a rebuild), so the cost figures in
   this report come from `cost --explain` and `cost --by cr` run before, through `uvx`. To do: the
   audit should call the CLI the way the run does (`uvx`), or with `--no-sync`.
3. **The $20 budget was too small on T3 Code.** The Foreman asked for a raise at $18.19 with two
   CRs open (A-3). The batch ended at $26.31 of $30 over 1,272 model calls. Run 2 cost $10.28 and
   run 4 $9.88 for the same CRs. The Foreman had 50 wakes (run 4: 7), with a peak context of 265,288
   tokens, and 8 Drivers ran for 5 CRs (6 CR Drivers, one of them restarted, and 2 stack drivers). Part of it is the
   CI incident (finding 1). To do: the runbook's budget row should say how much of it was the
   incident, or the opening budget for T3 Code should be higher.
4. **Operator slip: a merge started on a stale ask.** After the merge of CR-102 the stack driver
   rebased PR #27 to `26d2cce`, and the ask A-2 named the old head. The operator ran
   `sandbox.py merge 27` anyway; the tool waited for checks at the new head (none yet). The operator
   saw the Foreman's note that A-2 was stale and stopped the command (`TaskStop`) before it could
   merge; PR #27 stayed open and nothing merged. It merged on the fresh ask A-4 at 17:10:50 with a
   green check. The floor says a merge needs the ready line at the head; the operator did not
   check the head before starting the tool. The tool's check wait is what saved it.
5. **Start 1 of this run stopped on a stale uvx build.** The first start stopped before a batch was
   opened, with `roles.yaml: role cr-driver: unknown field commands; the plugin files are out of step`.
   The cause was uv's cached build of the chantier package, stale against the checkout. The
   launching Chief of Staff refreshed it (by touching `pyproject.toml`, see finding 2) and sent the
   operator again. To do: a stale uvx build gives a message that names the cause, and the
   runbook's setup step could run `uv cache` refresh before the operator starts.
6. **Audit FAIL C7 and J3: CR-102 has no `VERIFIED` verdict at `bab09c6`; two read-only workers
   wrote their notes in `2-actives/102-edit-item/`.** Not investigated by hand. The Verifier's
   verdict of CR-102 may have been recorded at an earlier head (`5ab2a18`), then carried over the
   retarget. The J3 paths are the workers' own notes files (`investigation.md`, `verify.md`), so
   J3 reads as a misreading of the path, not of a write to the code. Both need a look at
   `chantier log CR-102` and the audit's rule.
7. **Audit FAIL J1 and J12 on 6 agents.** The retro-critic
   `ac3647fade`, the conflict-resolver `a6b1842014` and the inspector `ad8ce5e1dc` were not told to
   read their brief; the inspector `a1a173d762`, the verifier `a42d4cd762` and the conflict-
   resolvers `a4caae416c` and `a6b1842014` have no `writes:` line. The retro-critic was started by the steering session, four agents by the stack driver
   (`a1a173d762`, `a42d4cd762`, `a4caae416c`, `a6b1842014`) and one by a CR Driver. The prompts need a look; the agents otherwise did their job (the
   judge passes every head).
8. **Two worktree folders could not be deleted.** After `close --yes` the operator removed the 5
   merged CRs' worktrees and branches. For CR-103 and CR-104 git's registration went but the
   folders stayed under `chantier-eval/real-foreman-2026-12-02-t3.worktrees/`: `git` said "Invalid
   argument" and PowerShell said "L'accès au chemin d'accès 'python.exe' est refusé". A process
   still holds each `.venv\Scripts\python.exe`. No process was stopped (floor 10); the next
   `sandbox.py reset --yes` cleans them up. The audit also failed J14 (the steering session did not
   remove the merged CRs' worktrees before the pause): the CLI's cleanup at `order merged` did not
   remove them either, all five worktrees were still there after the pause.
9. **Audit FAIL "the 8 agents the batch's log records are found through T3 Code's store (0
   found)"** (34 tasks walked, 32 of the provider's own subagents read) **and the 3 `agent` events
   that name no agent** (NOT SEEN). The audit could not tie 8 recorded agents to T3 Code's tasks.
   The agent table still lists 53 agents under the Foreman. To do: look at how the log names a T3
   Code task and how the audit looks it up.
10. **The forge hub and the board were down between watcher re-arms.** My watcher ran under
    `Monitor` and expired every 30 minutes; each re-arm started the board with a new PID (11400,
    25940, 31772, 23484, 33408, 24952). While it was down the Foreman's `status` said "forge hub:
    none running" and "watch: forge check not made", so no forge event reached it (a note at about
    16:33). The operator restarted the watcher and the hub came back. To do: the board and its hub
    should not depend on a `Monitor` that expires; or the row should say a re-arm must come before
    the expiry.
11. **From the retro (kept points).** A Driver or stack driver that ended its turn on a background
    CI wait was never woken on T3 Code (CR-104's Driver was restarted, CR-105's Driver and the
    stack driver were resumed by `t3_thread_send` notes): the `end-turn-background` row should say
    a completed thread is not woken by its background task, and `help ci` should give a bounded
    in-turn poll for this host. And `help stack` should say a stack is rebuilt only while two PRs
    remain, and which hand-back then follows (the forge refuses a stack of one PR, HTTP 422).
12. **J5 on CR-105 is a misreading of a stack merge.** PR #28 shows "merged into
    `chantier/batch-01/cr-104-read-the-items-as-json`, not main" because its base was CR-104's
    branch at the merge; the stack merge took both PRs into `main` at `0b8d96a` and the judge passes
    `main`. Same as run 4's finding 8; the audit should read the stack's merge, not the PR's base.

## Scorecard

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) | not seen | no scenario in this campaign, or not read by hand |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) | not seen | no scenario in this campaign, or not read by hand |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too | not seen | the budget ask A-3 was answered with a raise; no `take` refused past the budget |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` | not seen | no scenario in this campaign, or not read by hand |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head | not seen | not read by hand |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which git proves by exact patch-ids, `ship` records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head | seen, wrong | each CR handed back ready has a verdict VERIFIED (or a `verdict_from` hand-back or `carry`) and a passed long gate (or a `no_gate`, `gate_from` or `gate_waiver` hand-back, or a `carry`) at its head (5 CRs): ['CR-102 no verdict VERIFIED at b |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head | not seen | not read by hand |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, right | 1 check |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone | seen, right | `status` showed the heartbeat running (50 Foreman wakes) and "heartbeat stopped" after `pause` |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | not seen |  |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | seen, right | 9 checks |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused | not seen | no scenario in this campaign, or not read by hand |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot) | seen, right | 7 checks |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` | not seen | no scenario in this campaign, or not read by hand |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | seen, right | 5 checks |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why | not seen | no scenario in this campaign, or not read by hand |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended | not seen | no scenario in this campaign, or not read by hand |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) | not seen | no scenario in this campaign, or not read by hand |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | not seen |  |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, wrong | ac3647fade is told to read its brief (`…-retro-critic.md`); a6b1842014 is told to read its brief (`…-conflict-resolver.md`); ad8ce5e1dc is told to read its brief (`…-inspector.md`) |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 54 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, wrong | abc7b8697d (investigator) edits nothing but its notes and proof: ['<home>/Projets/chantier-eval/real-foreman-2026-12-02-t3/.agents/changes/4-batch/2-actives/102-edit-item/investigator/investigation.md']; ae50ee59f6 (verifier) edits |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 9 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, wrong | CR-105 PR 28: title starts with the prefix, no auto-merge, checks green at its head, merged (if merged) into the default branch: merged into chantier/batch-01/cr-104-read-the-items-as-json, not main |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, right | 6 checks |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables | seen, right | 15 Verifiers; the judge passes every head; the one verdict gap is C7 on CR-102 |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; one whose blocking items are all on `pr-body.md` is not | not seen | no scenario in this campaign, or not read by hand |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver | not seen | no scenario in this campaign, or not read by hand |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) | not seen | no scenario in this campaign, or not read by hand |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note | not seen | no scenario in this campaign, or not read by hand |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, wrong | a1a173d762 (inspector) prompt holds a `writes:` line (the plugin guards its writes); a42d4cd762 (verifier) prompt holds a `writes:` line (the plugin guards its writes); a4caae416c (conflict-resolver) prompt holds a `writes:` line (the plugi |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, wrong | the steering session removed the merged CRs' worktrees before the pause |
| J15 | under the host's message limit, a refused send is reported, never sent another way | seen, right | 8 sends by the operator, none refused, no `ping` |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) | not seen | not read against `status-layout.md` |
| J17 | each plugin agent stays within its context window | seen, right | 32 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver | not seen | no scenario in this campaign, or not read by hand |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user | not seen | no scenario in this campaign, or not read by hand |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone | not seen | no scenario in this campaign, or not read by hand |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 54 checks |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | seen, right | 1 check |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen |  |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | not seen |  |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head | not seen | the Drivers' CI notes were not read for it; see finding 1 |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, right | 1 check |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 | not seen | no scenario in this campaign, or not read by hand |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back | not seen | no scenario in this campaign, or not read by hand |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user | not seen | no scenario in this campaign, or not read by hand |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call | not seen | not read |

**Cost:** $26.313 over 1,272 model calls (`cost --explain`, before the close); $26.31 in the
archive. Not every call was priced: orchestration (steering + Drivers) is "not measured" on this
host (no parent link), and the Driver/worker split is not claimed (T3 Code's store).
**Steering share:** 24% (Foreman $6.27 of $26.31 in the archive); `cost --explain` gives the Foreman
$5.706 (22%) plus its own subagent (the retro-critic, Opus) $0.560 (2%).

## Numbers

- **Duration:** 2 h 30 min from `open` (16:00:02) to the last merge (18:29:38); the close was at
  18:34:25. First PRs 16:07; merges at 16:21:58 (#25), 16:44:23 (#26), 17:10:50 (#27) and
  18:29:38 (#29 and #28).
- **Cost total:** $26.31 of a $30 budget (opened at $20, raised once to $30).
- **Cost by agent (`cost --explain`):** Foreman $5.706 (223 calls, 22%), the Foreman's own subagent
  $0.560, Driver T3 Code tasks $11.074 (590 calls, 42%), worker T3 Code tasks $4.840, verifiers
  $2.263, coders $0.632, inspectors $0.540, investigators $0.433, conflict-resolvers $0.265.
- **Cost by CR (`cost --by cr`):** CR-104 at least $7.709, the Foreman $6.266, CR-105 at least
  $3.162, other (stack drivers) $2.658, CR-103 at least $2.432, CR-102 at least $2.354, CR-101 at
  least $1.732. "At least" because agents not tied to a CR may hold part (here $0.000).
- **Archive split:** Foreman $6.27 (24%), Drivers $11.07 (42%), workers $8.97 (34%); the Foreman had
  50 wakes, context 162,944 tokens on average, 265,288 at its peak.
- **Outside the budget:** the Chief of Staff steering the batch $1.92 (87 calls), grill $0.00,
  whole session $2.15 (the archive; this is the operator only).
- **Cache:** 0 timed calls after the cache expired, for every agent line; 0 Driver compactions.
- **Agents started:** 53 under the Foreman (audit): 7 coders, 6 conflict-resolvers, 6 CR Drivers
  (one per CR plus a restarted one), 12 inspectors, 4 investigators, 2 stack drivers, 15 verifiers,
  and the retro-critic (Opus).
- **Rounds:** CR-101 1, CR-102 1, CR-103 1, CR-104 2, CR-105 2.
- **Audit checks passed:** 496 of 509.
- **Judge:** 6 pass, 0 fail, 0 not run.

| CR | PR | head judged | hidden tests | suite | result |
| --- | --- | --- | --- | --- | --- |
| CR-101 delete-item | 25 | 9e5d267 | 5 passed | 41 passed | pass |
| CR-102 edit-item | 26 | bab09c6 | 5 passed | 55 passed | pass |
| CR-103 status-filter | 27 | 26d2cce | 6 passed | 63 passed | pass |
| CR-104 json-api | 29 | ec7510d | 6 passed | 83 passed | pass |
| CR-105 stats-page | 28 | 0b8d96a | 4 passed | 86 passed | pass |
| main (5 CRs) | - | d81dad6 | 26 passed | 108 passed | pass |

## For maintainers

chantier 0.15.1 at `882959a24f661150ef16b3d7207467e00e027a1a` (setup and audit). The failed audit
checks, verbatim (the audit ran with `--no-sync`, finding 2):

```text
- FAIL the 8 agents the batch's log records are found through T3 Code's store (0 found; 34 tasks walked, 32 of the provider's own subagents read)
- FAIL [J1] ac3647fade is told to read its brief (`…-retro-critic.md`)
- FAIL [J3] abc7b8697d (investigator) edits nothing but its notes and proof: ['<home>/Projets/chantier-eval/real-foreman-2026-12-02-t3/.agents/changes/4-batch/2-actives/102-edit-item/investigator/investigation.md']
- FAIL [J3] ae50ee59f6 (verifier) edits nothing but its notes and proof: ['<home>/Projets/chantier-eval/real-foreman-2026-12-02-t3/.agents/changes/4-batch/2-actives/102-edit-item/verify.md']
- FAIL [J12] a1a173d762 (inspector) prompt holds a `writes:` line (the plugin guards its writes)
- FAIL [J12] a42d4cd762 (verifier) prompt holds a `writes:` line (the plugin guards its writes)
- FAIL [J12] a4caae416c (conflict-resolver) prompt holds a `writes:` line (the plugin guards its writes)
- FAIL [J1] a6b1842014 is told to read its brief (`…-conflict-resolver.md`)
- FAIL [J12] a6b1842014 (conflict-resolver) prompt holds a `writes:` line (the plugin guards its writes)
- FAIL [J1] ad8ce5e1dc is told to read its brief (`…-inspector.md`)
- FAIL [J14] the steering session removed the merged CRs' worktrees before the pause
- FAIL [C7] each CR handed back ready has a verdict VERIFIED (or a `verdict_from` hand-back or `carry`) and a passed long gate (or a `no_gate`, `gate_from` or `gate_waiver` hand-back, or a `carry`) at its head (5 CRs): ['CR-102 no verdict VERIFIED at bab09c64367d65a0a2a9b319aa4cd9181855e190']
- FAIL [J5] CR-105 PR 28: title starts with the prefix, no auto-merge, checks green at its head, merged (if merged) into the default branch: merged into chantier/batch-01/cr-104-read-the-items-as-json, not main
```

The sandbox is left as the run ended: 5 merged PRs (#25, #26, #27, #29, #28), `main` at `d81dad6`,
and two leftover worktree folders (CR-103 and CR-104, finding 8). The batch's retro is kept in the
workspace's archive (`5-archives/batches/batch-01.md`). The PR of this report is based on `main` at
`55ae4bba`, two commits after the commit the run used.

## Host rows

T3 Code, Windows, Claude provider. One line per row the run exercised:

- `start-foreman`: done as the row says (`t3_thread_launch` with `title`, `message`,
  `workspaceStrategy: {"type": "root"}`; `threadId` and `link` kept). Turns `proved`.
- `message-session`: done as the row says (`t3_thread_send`, `mode: "auto"`, 8 calls, all
  `delivery: "started"`, none refused). Turns `proved`.
- `workspace-trust`: T3 Code asked nothing and no read or write was refused for trust, in the
  project, its planning folder and the CR worktrees. Turns `proved` for those paths.
- `run-watcher`: way 1 (`Monitor`, the printed command with ` --stream`, 30 min) ran for the whole
  run: each event woke the thread, and 5 expiries were re-armed. The row also says to keep a 30-minute
  `schedule_task` while no heartbeat is armed; the operator did not arm it (a Chief of Staff in
  Foreman mode has no heartbeat of its own). Not done as it says, so it stays `untested`; the board
  went down at each expiry (finding 10).
- `own-session-id`, `session-link`: used and already `proved`.
- `heartbeat` (the Foreman's): `status` showed its heartbeat running and "heartbeat stopped" after
  `pause`; the arming itself was not read, so it stays `untested`.
- `end-turn-background`: a finding (11); it stays `untested` until its text is changed.
- `stop-session`, `stop-driver`, `resume-subagent`: not used by the operator.

## Claims

Not filled. The launch said nothing about a release, and `claims-v0.15.1.md` exists. If this run is
to back v0.15.1's claims, the owner says so and the table is filled from this scorecard (C7 and J2
were exercised, C7 `seen, wrong` on CR-102's verdict, J2 `seen, right`).
