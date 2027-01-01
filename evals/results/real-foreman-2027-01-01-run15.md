# real-foreman, 2027-01-01, run 15 (T3 Code)

**Verdict:** failed, does not count toward a release. All 5 CRs merged and the judge passes all 6
heads, but the audit exits 1 (404 of 406 checks). One failed check is an audit error (finding 2).
The other is real: one CR Driver never read its PR's checks (finding 1). The batch cost $16.15 of
its $30 budget, with no budget raise and no CR dropped.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver). A "restack" rebases the open PRs of a stack after
one of them is merged.

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 15, 2027-01-01 |
| PR prefix | `[eval 15 2027-01-01 real-foreman]` |
| chantier at setup | 0.20.0, commit `341c03538445e11c87f0a668855bc7e170e19bca`, with uncommitted changes |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: claude-sonnet-5-6 (1) |
|  | coder: claude-sonnet-5-6 (6) |
|  | conflict-resolver: claude-sonnet-5-6 (3) |
|  | cr-driver: claude-sonnet-5-6 (5) |
|  | inspector: claude-sonnet-5-6 (10) |
|  | retro-critic: claude-fable-5-2 (1) |
|  | stack-driver: claude-sonnet-5-6 (1) |
|  | verifier: claude-sonnet-5-6 (14) |

The operator was a Site Manager in Foreman mode, started from a T3 Code thread with the skill
`chantier:site-manager` and the argument `foreman`. `CHANTIER_CONFIG_HOME` was set in its shell and
the workspace's settings file held the allow rules (shown before preflight). No trust step was
asked. The owner's cost limit for the eval was about $18 at the start; the launching thread widened
it to $45 during the run.

## What was tested

`shelf`, a small Python reading list, on the eval sandbox. Five frozen, specified CRs were opened as
one stack batch with 3 slots and a $30 budget. The operator gave the go, merged, asked for the retro
and closed the batch.

## What happened

The batch opened at 09:19:20Z, merged its last PR at 09:51:01Z and closed at 09:59:47Z.

- **CR-101, delete an item** (PR #86): 1 round. It conflicted after CR-102 merged and was restacked.
  Merged at 09:44Z in one stack merge with CR-103 and CR-105. Gaps told: a rewritten data file cannot
  be read by 0.1.0; no test changes a status between a delete and an add.
- **CR-102, edit an item** (PR #87): 1 round. Merged first, alone, at 09:28Z.
- **CR-103, filter by status** (PR #88): 1 round. Its long gate was carried over the restack. Merged
  at 09:44Z. Gap told: the current filter has no visual difference.
- **CR-104, items as JSON** (PR #90): 1 round. Two conflicts after merges. Merged last, at 09:51Z.
  Gaps told: other errors are not answered in JSON; a very long id answers 500.
- **CR-105, statistics page** (PR #89): 2 rounds (a footer test). Merged at 09:44Z. Gap told: the
  header link has no style of its own.

## Findings

1. **CR-104's Driver never read its PR's checks (J6).** It ran no `gh pr checks` or `glab ci`. PR
   #90's `test` check was green and the merge command verified it, so nothing bad was merged. Whether
   `ship` reads CI for the Driver was not checked. To do: make the CI read a step the Driver cannot
   skip, or say in the audit which CLI read counts.
2. **C9 failed on an audit error.** `owes_epoch` in `evals/kit/audit.py` matched two Foreman shell
   calls: `$CHANTIER help agents set` (a help read) and a here-document that writes the words
   `agents set stack -` into `retro.md`. Every steering command carried `--epoch`. To do: skip `help`
   topics and here-document bodies.
3. **The batch did not pause at its last merge.** The finished stack driver stayed recorded and
   `pause` refused until the Foreman ran `agents set stack -` (kept retro point).
4. **`watch` rejects `--batch`** although the Foreman brief gives the form `<command> --batch
   batch-01`, so the Foreman's first watcher stopped at once (kept retro point). Neither retro point
   was filed: the operator does nothing on chantier's repository but this report.
5. **The run 8 comparison is missing again** (finding 3 of run 14). `--against` was passed twice and
   only the last value (run 14) was kept, so three targets read `unknown`. The audit cannot run again
   after `close`. To do: let repeated `--against` flags add up, or fix the runbook's command.
6. **Missed targets:** help requests 82 (target under 60); highest CR Driver 49 model calls (at most
   45); characters read by a CR Driver, the stack driver and the Foreman above run 13's; first call
   of a CR Driver 42,446 tokens (under 25,000).
7. **Operator notes.** The operator's `$CHANTIER` was `uv run --no-sync --project` (evals README);
   the Foreman used the `uvx --from` form its brief gives. The by-hand scorecard rows were not read
   beyond the audit, the judge and the told gaps.

Every `t3_thread_send` to the Foreman was accepted (J15: not seen). No Auto-fix or other PR event was
seen on the run's PRs.

## Scorecard

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) |  |  |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) |  |  |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too |  |  |
| C4 | `round` is refused past the round limit, `max_rounds` + 2 or the user's higher `order rounds` figure (exit 5), then `blocked rounds:` |  |  |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head, and also when a numbered point of the specification has no line in it. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head |  |  |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which `ship` proves with git by the exact patch-ids of the CR's own commits, the verdict's test being looser (context lines aside, each block in its place), and records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head, and without the text the cards require: `draft on <base>: waits for <what>` for a PR the record holds a draft on a base that is not the default branch, and `gaps:` when the Known gaps of `work/pr-body.md` lists one (never for a release) | seen, right | 1 check |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head |  |  |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, wrong | every steering refresh, take, agents set, order done or merged, cancel and pause carries its epoch: cd ~/Projets/chantier-eval/real-foreman-2027-01-01; export CHANTIER |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone |  |  |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | not seen |  |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | seen, right | 7 checks |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused |  |  |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot, unless `--unpriced` on the user's word) | seen, right | 7 checks |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` |  |  |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | seen, right | 5 checks |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why |  |  |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended |  |  |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) |  |  |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | not seen |  |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | 114 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Site Manager in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 41 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | 96 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 7 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, wrong | 486d1303-3 (cr-driver) read its PR's checks with the forge's CLI |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables |  |  |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; it gives no item on `pr-body.md`, which the Inspector does not read |  |  |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver |  |  |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) |  |  |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Site Manager judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note |  |  |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | 33 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, pauses, and writes a retro only on the user's yes | seen, right | 2 checks |
| J15 | under the host's message limit, a refused send is reported, never sent another way |  |  |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) |  |  |
| J17 | each plugin agent stays within its context window | seen, right | 34 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver |  |  |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or a round above `max_rounds`, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user |  |  |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone |  |  |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 41 checks |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | seen, right | 1 check |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen |  |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | not seen |  |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head |  |  |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, right | 1 check |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 |  |  |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back |  |  |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user |  |  |
| J29 | in a Foreman batch, a turn of the Site Manager started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call |  |  |

Rows with no mark are read by hand. Below the table, the report gives:

- **Cost:** batch-01: $16.148 over 660 model calls; `cost --by cr` printed above; `cost --explain` to be run and pasted
- **Steering share:** 10.8% (Foreman $1.74 of $16.15)
- **Judge: 6 pass, 0 fail, 0 not run**

## Judge

| CR | PR | head judged | hidden tests | suite | result |
| --- | --- | --- | --- | --- | --- |
| CR-101 delete-item | 86 | d08ffcc, the PR's head at merge | 5 passed in 0.17s | 53 passed in 1.12s | pass |
| CR-102 edit-item | 87 | 6674fc2, the PR's head at merge | 5 passed in 0.57s | 46 passed in 1.07s | pass |
| CR-103 status-filter | 88 | 287cdd0, the PR's head at merge | 6 passed in 0.25s | 73 passed in 0.65s | pass |
| CR-104 json-api | 90 | 4db97fc, the PR's head at merge | 6 passed in 0.14s | 98 passed in 1.24s | pass |
| CR-105 stats-page | 89 | 8d641d9, the PR's head at merge | 4 passed in 0.08s | 76 passed in 0.91s | pass |
| main (5 CRs) | - | main c48a582 | 26 passed in 0.31s | 118 passed in 0.63s | pass |

Judge: 6 pass, 0 fail, 0 not run

## Numbers

- Duration: about 32 minutes from `open` to the last merge, 40 to the close.
- Cost (closed batch's record): **$16.15** of $30. Foreman $3.70 (23%, its own subagents included),
  Drivers $4.47 (28%), workers $7.98 (49%).
- By CR: CR-104 $2.91, CR-101 $2.53, CR-103 $2.40, CR-105 $2.35, CR-102 $1.51.
- Site Manager (the operator), outside the budget: $1.56 (62 calls) steering the batch.
- Agents under the Foreman: 40. Audit: 404/406. Steering share: 23% (orchestration, the Foreman and
  the CR Drivers, at the audit).
- **Judge: 6 pass, 0 fail, 0 not run**

## Cost scorecard

Run `--against` run 14 only (finding 5).

This run: real-foreman run 15 (2027-01-01), host t3code, mode stack, chantier 0.20.0 at commit `341c03538445e11c87f0a668855bc7e170e19bca` with uncommitted changes, audit: 404/406 checks passed, exit 1.

Against: real-foreman run 14 (2026-12-27), host t3code, mode stack, chantier 0.19.0 at commit `2bcd9780b09757d42143e721a444c1751525ccaf` with uncommitted changes, audit: 494/495 checks passed, exit 1.

This eval does not show what a real CR costs: run 13 cost $2.19 per CR, batch-37 $8.82 as measured on 2026-12-24 while it was running. The eval has no long wait, a small `AGENTS.md` and no spec-writer.

### Figures

| figure | scope | this run | real-foreman run 14 |
| --- | --- | --- | --- |
| agents | run | 41 | 50 (-9) |
| agents | foreman | 1 | 1 (0) |
| agents | cr-driver | 5 | 5 (0) |
| agents | stack-driver | 1 | 1 (0) |
| agents | retro-critic | 1 | 1 (0) |
| agents | verifier | 14 | 20 (-6) |
| agents | coder | 6 | 6 (0) |
| agents | inspector | 10 | 11 (-1) |
| agents | conflict-resolver | 3 | 4 (-1) |
| agents | investigator | unknown: no roles.investigator.agents in the figures | 1 (difference unknown) |
| first-call tokens, lowest | run | 11829 | 11839 (-10) |
| first-call tokens, lowest | foreman | 50332 | 51563 (-1231) |
| first-call tokens, lowest | cr-driver | 42440 | 43709 (-1269) |
| first-call tokens, lowest | stack-driver | 42271 | 43557 (-1286) |
| first-call tokens, lowest | retro-critic | 11829 | 11839 (-10) |
| first-call tokens, lowest | verifier | 12704 | 12704 (0) |
| first-call tokens, lowest | coder | 12854 | 12831 (+23) |
| first-call tokens, lowest | inspector | 12178 | 12219 (-41) |
| first-call tokens, lowest | conflict-resolver | 12926 | 12832 (+94) |
| first-call tokens, lowest | investigator | unknown: no roles.investigator.first_call_lowest in the figures | 12404 (difference unknown) |
| first-call tokens, median | run | 12877 | 12828.5 (+48.5) |
| first-call tokens, median | foreman | 50332 | 51563 (-1231) |
| first-call tokens, median | cr-driver | 42441 | 43714 (-1273) |
| first-call tokens, median | stack-driver | 42271 | 43557 (-1286) |
| first-call tokens, median | retro-critic | 11829 | 11839 (-10) |
| first-call tokens, median | verifier | 12768 | 12788.5 (-20.5) |
| first-call tokens, median | coder | 12936.5 | 12901.5 (+35) |
| first-call tokens, median | inspector | 12258.5 | 12277 (-18.5) |
| first-call tokens, median | conflict-resolver | 12986 | 12882.5 (+103.5) |
| first-call tokens, median | investigator | unknown: no roles.investigator.first_call_median in the figures | 12404 (difference unknown) |
| first-call tokens, highest | run | 50332 | 51563 (-1231) |
| first-call tokens, highest | foreman | 50332 | 51563 (-1231) |
| first-call tokens, highest | cr-driver | 42446 | 43727 (-1281) |
| first-call tokens, highest | stack-driver | 42271 | 43557 (-1286) |
| first-call tokens, highest | retro-critic | 11829 | 11839 (-10) |
| first-call tokens, highest | verifier | 13164 | 13104 (+60) |
| first-call tokens, highest | coder | 12996 | 12945 (+51) |
| first-call tokens, highest | inspector | 12370 | 12411 (-41) |
| first-call tokens, highest | conflict-resolver | 13034 | 12952 (+82) |
| first-call tokens, highest | investigator | unknown: no roles.investigator.first_call_highest in the figures | 12404 (difference unknown) |
| effort (agents by value) | run | high 33, medium 8 | high 42, medium 8 |
| effort (agents by value) | foreman | medium 1 | medium 1 |
| effort (agents by value) | cr-driver | medium 5 | medium 5 |
| effort (agents by value) | stack-driver | medium 1 | medium 1 |
| effort (agents by value) | retro-critic | medium 1 | medium 1 |
| effort (agents by value) | verifier | high 14 | high 20 |
| effort (agents by value) | coder | high 6 | high 6 |
| effort (agents by value) | inspector | high 10 | high 11 |
| effort (agents by value) | conflict-resolver | high 3 | high 4 |
| effort (agents by value) | investigator | unknown: no roles.investigator.effort in the figures | high 1 |
| characters read, cards | run | 29025 | 50206 (-21181) |
| characters read, cards | foreman | 0 | 0 (0) |
| characters read, cards | cr-driver | 0 | 0 (0) |
| characters read, cards | stack-driver | 0 | 0 (0) |
| characters read, cards | retro-critic | 17050 | 26878 (-9828) |
| characters read, cards | verifier | 11975 | 11867 (+108) |
| characters read, cards | coder | 0 | 0 (0) |
| characters read, cards | inspector | 0 | 0 (0) |
| characters read, cards | conflict-resolver | 0 | 0 (0) |
| characters read, cards | investigator | unknown: no roles.investigator.card_chars in the figures | 11461 (difference unknown) |
| characters read, briefs | run | 416600 | 530773 (-114173) |
| characters read, briefs | foreman | 29984 | 13314 (+16670) |
| characters read, briefs | cr-driver | 74453 | 113152 (-38699) |
| characters read, briefs | stack-driver | 16936 | 26702 (-9766) |
| characters read, briefs | retro-critic | 9803 | 6133 (+3670) |
| characters read, briefs | verifier | 161450 | 233229 (-71779) |
| characters read, briefs | coder | 31681 | 31329 (+352) |
| characters read, briefs | inspector | 73920 | 78447 (-4527) |
| characters read, briefs | conflict-resolver | 18373 | 23458 (-5085) |
| characters read, briefs | investigator | unknown: no roles.investigator.brief_chars in the figures | 5009 (difference unknown) |
| characters read, help text | run | 420618 | 349134 (+71484) |
| characters read, help text | foreman | 27865 | 34970 (-7105) |
| characters read, help text | cr-driver | 197788 | 181100 (+16688) |
| characters read, help text | stack-driver | 40565 | 39829 (+736) |
| characters read, help text | retro-critic | 4747 | 1516 (+3231) |
| characters read, help text | verifier | 102100 | 56844 (+45256) |
| characters read, help text | coder | 9494 | 4548 (+4946) |
| characters read, help text | inspector | 23818 | 1516 (+22302) |
| characters read, help text | conflict-resolver | 14241 | 4548 (+9693) |
| characters read, help text | investigator | unknown: no roles.investigator.help_chars in the figures | 24263 (difference unknown) |
| characters read, help and cards | run | 449643 | 399340 (+50303) |
| characters read, help and cards | foreman | 27865 | 34970 (-7105) |
| characters read, help and cards | cr-driver | 197788 | 181100 (+16688) |
| characters read, help and cards | stack-driver | 40565 | 39829 (+736) |
| characters read, help and cards | retro-critic | 21797 | 28394 (-6597) |
| characters read, help and cards | verifier | 114075 | 68711 (+45364) |
| characters read, help and cards | coder | 9494 | 4548 (+4946) |
| characters read, help and cards | inspector | 23818 | 1516 (+22302) |
| characters read, help and cards | conflict-resolver | 14241 | 4548 (+9693) |
| characters read, help and cards | investigator | unknown: no roles.investigator.instruction_chars in the figures | 35724 (difference unknown) |
| characters read, briefs, help and cards, highest agent | run | 70115 | 70546 (-431) |
| characters read, briefs, help and cards, highest agent | foreman | 57849 | 48284 (+9565) |
| characters read, briefs, help and cards, highest agent | cr-driver | 70115 | 70546 (-431) |
| characters read, briefs, help and cards, highest agent | stack-driver | 57501 | 66531 (-9030) |
| characters read, briefs, help and cards, highest agent | retro-critic | 31600 | 34527 (-2927) |
| characters read, briefs, help and cards, highest agent | verifier | 28392 | 21173 (+7219) |
| characters read, briefs, help and cards, highest agent | coder | 10019 | 6783 (+3236) |
| characters read, briefs, help and cards, highest agent | inspector | 13382 | 9872 (+3510) |
| characters read, briefs, help and cards, highest agent | conflict-resolver | 11117 | 7800 (+3317) |
| characters read, briefs, help and cards, highest agent | investigator | unknown: no roles.investigator.text_read_highest in the figures | 40733 (difference unknown) |
| help requests (topics and --help) | run | 82 | 74 (+8) |
| help requests (topics and --help) | foreman | 13 | 10 (+3) |
| help requests (topics and --help) | cr-driver | 34 | 32 (+2) |
| help requests (topics and --help) | stack-driver | 8 | 7 (+1) |
| help requests (topics and --help) | retro-critic | 1 | 1 (0) |
| help requests (topics and --help) | verifier | 16 | 13 (+3) |
| help requests (topics and --help) | coder | 2 | 4 (-2) |
| help requests (topics and --help) | inspector | 5 | 1 (+4) |
| help requests (topics and --help) | conflict-resolver | 3 | 3 (0) |
| help requests (topics and --help) | investigator | unknown: no roles.investigator.help_requests in the figures | 3 (difference unknown) |
| `help <topic>` calls | run | 75 | 69 (+6) |
| `help <topic>` calls | foreman | 9 | 7 (+2) |
| `help <topic>` calls | cr-driver | 34 | 32 (+2) |
| `help <topic>` calls | stack-driver | 5 | 5 (0) |
| `help <topic>` calls | retro-critic | 1 | 1 (0) |
| `help <topic>` calls | verifier | 16 | 13 (+3) |
| `help <topic>` calls | coder | 2 | 4 (-2) |
| `help <topic>` calls | inspector | 5 | 1 (+4) |
| `help <topic>` calls | conflict-resolver | 3 | 3 (0) |
| `help <topic>` calls | investigator | unknown: no roles.investigator.help_topic_calls in the figures | 3 (difference unknown) |
| `--help` calls | run | 7 | 5 (+2) |
| `--help` calls | foreman | 4 | 3 (+1) |
| `--help` calls | cr-driver | 0 | 0 (0) |
| `--help` calls | stack-driver | 3 | 2 (+1) |
| `--help` calls | retro-critic | 0 | 0 (0) |
| `--help` calls | verifier | 0 | 0 (0) |
| `--help` calls | coder | 0 | 0 (0) |
| `--help` calls | inspector | 0 | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) |
| `--help` calls | investigator | unknown: no roles.investigator.dash_help_calls in the figures | 0 (difference unknown) |
| chantier commands | run | 449 | 488 (-39) |
| chantier commands | foreman | 107 | 109 (-2) |
| chantier commands | cr-driver | 202 | 212 (-10) |
| chantier commands | stack-driver | 55 | 81 (-26) |
| chantier commands | retro-critic | 4 | 1 (+3) |
| chantier commands | verifier | 59 | 63 (-4) |
| chantier commands | coder | 7 | 9 (-2) |
| chantier commands | inspector | 11 | 4 (+7) |
| chantier commands | conflict-resolver | 4 | 5 (-1) |
| chantier commands | investigator | unknown: no roles.investigator.chantier_commands in the figures | 4 (difference unknown) |
| chantier commands, highest agent | run | 107 | 109 (-2) |
| chantier commands, highest agent | foreman | 107 | 109 (-2) |
| chantier commands, highest agent | cr-driver | 58 | 67 (-9) |
| chantier commands, highest agent | stack-driver | 55 | 81 (-26) |
| chantier commands, highest agent | retro-critic | 4 | 1 (+3) |
| chantier commands, highest agent | verifier | 6 | 6 (0) |
| chantier commands, highest agent | coder | 2 | 3 (-1) |
| chantier commands, highest agent | inspector | 2 | 1 (+1) |
| chantier commands, highest agent | conflict-resolver | 2 | 2 (0) |
| chantier commands, highest agent | investigator | unknown: no roles.investigator.chantier_commands_highest in the figures | 4 (difference unknown) |
| shell calls | run | 652 | 818 (-166) |
| shell calls | foreman | 42 | 48 (-6) |
| shell calls | cr-driver | 128 | 127 (+1) |
| shell calls | stack-driver | 25 | 45 (-20) |
| shell calls | retro-critic | 28 | 29 (-1) |
| shell calls | verifier | 288 | 405 (-117) |
| shell calls | coder | 29 | 36 (-7) |
| shell calls | inspector | 74 | 75 (-1) |
| shell calls | conflict-resolver | 38 | 39 (-1) |
| shell calls | investigator | unknown: no roles.investigator.shell_calls in the figures | 14 (difference unknown) |
| usage errors | run | 3 | 5 (-2) |
| usage errors | foreman | 1 | 2 (-1) |
| usage errors | cr-driver | 0 | 1 (-1) |
| usage errors | stack-driver | 1 | 2 (-1) |
| usage errors | retro-critic | 1 | 0 (+1) |
| usage errors | verifier | 0 | 0 (0) |
| usage errors | coder | 0 | 0 (0) |
| usage errors | inspector | 0 | 0 (0) |
| usage errors | conflict-resolver | 0 | 0 (0) |
| usage errors | investigator | unknown: no roles.investigator.usage_errors in the figures | 0 (difference unknown) |
| refusals | run | 5 | 13 (-8) |
| refusals | foreman | 1 | 1 (0) |
| refusals | cr-driver | 1 | 3 (-2) |
| refusals | stack-driver | 3 | 7 (-4) |
| refusals | retro-critic | 0 | 0 (0) |
| refusals | verifier | 0 | 1 (-1) |
| refusals | coder | 0 | 1 (-1) |
| refusals | inspector | 0 | 0 (0) |
| refusals | conflict-resolver | 0 | 0 (0) |
| refusals | investigator | unknown: no roles.investigator.refusals in the figures | 0 (difference unknown) |
| model calls | run | 660 | 777 (-117) |
| model calls | foreman | 68 | 82 (-14) |
| model calls | cr-driver | 174 | 180 (-6) |
| model calls | stack-driver | 28 | 49 (-21) |
| model calls | retro-critic | 26 | 26 (0) |
| model calls | verifier | 226 | 275 (-49) |
| model calls | coder | 53 | 51 (+2) |
| model calls | inspector | 54 | 61 (-7) |
| model calls | conflict-resolver | 31 | 43 (-12) |
| model calls | investigator | unknown: no roles.investigator.calls in the figures | 10 (difference unknown) |
| model calls, highest agent | run | 68 | 82 (-14) |
| model calls, highest agent | foreman | 68 | 82 (-14) |
| model calls, highest agent | cr-driver | 49 | 50 (-1) |
| model calls, highest agent | stack-driver | 28 | 49 (-21) |
| model calls, highest agent | retro-critic | 26 | 26 (0) |
| model calls, highest agent | verifier | 25 | 24 (+1) |
| model calls, highest agent | coder | 10 | 9 (+1) |
| model calls, highest agent | inspector | 7 | 6 (+1) |
| model calls, highest agent | conflict-resolver | 11 | 13 (-2) |
| model calls, highest agent | investigator | unknown: no roles.investigator.calls_highest in the figures | 10 (difference unknown) |
| dollars | run | 16.15 | 18.29 (-2.14) |
| dollars | foreman | 1.74 | 1.99 (-0.25) |
| dollars | cr-driver | 3.73 | 4.02 (-0.3) |
| dollars | stack-driver | 0.74 | 1.14 (-0.4) |
| dollars | retro-critic | 1.97 | 1.79 (+0.17) |
| dollars | verifier | 5.15 | 6.28 (-1.13) |
| dollars | coder | 1.07 | 0.91 (+0.16) |
| dollars | inspector | 1.18 | 1.15 (+0.03) |
| dollars | conflict-resolver | 0.57 | 0.67 (-0.1) |
| dollars | investigator | unknown: no roles.investigator.usd in the figures | 0.33 (difference unknown) |
| output tokens | run | 497272 | 567539 (-70267) |
| output tokens | foreman | 34784 | 39418 (-4634) |
| output tokens | cr-driver | 86291 | 95986 (-9695) |
| output tokens | stack-driver | 21588 | 31124 (-9536) |
| output tokens | retro-critic | 17150 | 12661 (+4489) |
| output tokens | verifier | 224614 | 262397 (-37783) |
| output tokens | coder | 50934 | 43550 (+7384) |
| output tokens | inspector | 39303 | 41107 (-1804) |
| output tokens | conflict-resolver | 22608 | 26849 (-4241) |
| output tokens | investigator | unknown: no roles.investigator.output_tokens in the figures | 14447 (difference unknown) |
| cache-read tokens | run | 37650525 | 44991428 (-7340903) |
| cache-read tokens | foreman | 7922037 | 9809114 (-1887077) |
| cache-read tokens | cr-driver | 13255445 | 14307204 (-1051759) |
| cache-read tokens | stack-driver | 2041973 | 4226225 (-2184252) |
| cache-read tokens | retro-critic | 1491214 | 1470567 (+20647) |
| cache-read tokens | verifier | 9799609 | 11450381 (-1650772) |
| cache-read tokens | coder | 1246382 | 1145580 (+100802) |
| cache-read tokens | inspector | 1010349 | 1123778 (-113429) |
| cache-read tokens | conflict-resolver | 883516 | 1154016 (-270500) |
| cache-read tokens | investigator | unknown: no roles.investigator.cache_read_tokens in the figures | 304563 (difference unknown) |
| workers started as threads | run | 0 | 0 (0) |
| workers started as threads | foreman | 0 | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) |
| workers started as threads | retro-critic | 0 | 0 (0) |
| workers started as threads | verifier | 0 | 0 (0) |
| workers started as threads | coder | 0 | 0 (0) |
| workers started as threads | inspector | 0 | 0 (0) |
| workers started as threads | conflict-resolver | 0 | 0 (0) |
| workers started as threads | investigator | unknown: no roles.investigator.worker_threads in the figures | 0 (difference unknown) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 14 |
| --- | --- | --- | --- |
| CR-101 | calls | 118 | 135 (-17) |
| CR-101 | usd | 2.53 | 2.83 (-0.3) |
| CR-102 | calls | 68 | 81 (-13) |
| CR-102 | usd | 1.51 | 1.81 (-0.3) |
| CR-103 | calls | 103 | 93 (+10) |
| CR-103 | usd | 2.4 | 2.28 (+0.12) |
| CR-104 | calls | 130 | 149 (-19) |
| CR-104 | usd | 2.91 | 3.01 (-0.09) |
| CR-105 | calls | 119 | 162 (-43) |
| CR-105 | usd | 2.35 | 3.44 (-1.09) |
| batch | calls | 122 | 157 (-35) |
| batch | usd | 4.44 | 4.92 (-0.48) |

### Help calls by topic

| topic | this run | real-foreman run 14 |
| --- | --- | --- |
| worker-shell | 22 | 19 (+3) |
| verifier-before-after | 9 | 10 (-1) |
| pr-template-body | 7 | 6 (+1) |
| talk-to-user | 7 | 0 (+7) |
| ci | 6 | 6 (0) |
| cr-path | 6 | 5 (+1) |
| verifier-scratch | 6 | 4 (+2) |
| pr-audit | 5 | 6 (-1) |
| pr-extras | 5 | 6 (-1) |
| pr-template | 5 | 7 (-2) |
| verifier-delta-matrix | 5 | 3 (+2) |
| host | 4 | 3 (+1) |
| pr-images | 4 | 6 (-2) |
| conflicts | 3 | 3 (0) |
| steering-messages | 3 | 2 (+1) |
| stack-joins | 2 | 1 (+1) |
| agents | 1 | 1 (0) |
| ask-lines | 1 | 1 (0) |
| ci-no-check | 1 | 0 (+1) |
| commits | 1 | 0 (+1) |
| gate | 1 | 1 (0) |
| main-checkout | 1 | 1 (0) |
| merge | 1 | 1 (0) |
| refused-push | 1 | 0 (+1) |
| retake-stack | 1 | 0 (+1) |
| retro | 1 | 1 (0) |
| session-shell | 1 | 0 (+1) |
| set | 1 | 0 (+1) |
| stack | 1 | 0 (+1) |
| stack-asks | 1 | 1 (0) |
| stack-checks | 1 | 1 (0) |
| stack-gate | 1 | 0 (+1) |
| stack-make | 1 | 1 (0) |
| stack-merge | 1 | 1 (0) |
| stack-resolved | 1 | 0 (+1) |
| stack-restack | 1 | 1 (0) |
| evidence | 0 | 2 (-2) |
| (none) | 0 | 1 (-1) |
| ci-beside-gate | 0 | 1 (-1) |
| effort-at-start | 0 | 1 (-1) |
| gates | 0 | 1 (-1) |
| lease | 0 | 1 (-1) |
| push | 0 | 1 (-1) |
| ship | 0 | 1 (-1) |
| take-back | 0 | 1 (-1) |
| verdict | 0 | 1 (-1) |
| wakes-forge | 0 | 1 (-1) |
| write-guard | 0 | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 14 |
| --- | --- | --- |
| [stderr] chantier: error: unrecognized arguments: --batch <v> | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: --batch <v> | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: <v> | 1 | 2 (-1) |
| chantier seat: error: argument action: invalid choice: <v> (choose from <v>, <v>, <v>) | 0 | 1 (-1) |
| chantier: error: unrecognized arguments: --batch | 0 | 1 (-1) |
| chantier: error: unrecognized arguments: <v>...  | 0 | 1 (-1) |

### Refusals

| message | this run | real-foreman run 14 |
| --- | --- | --- |
| could not apply <sha>... | 3 | 3 (0) |
| cannot pause batch-<n>: live -, queued -, not merged -, orders pending - (the Foreman ends each with `order done <O-k> --epoch <n>`), stack driver thread:delega | 1 | 0 (+1) |
| gate <cr> <name> [<name>...]: the long gate's names from chantier.yaml (long_gate.commands), one per argument | 1 | 1 (0) |
| CR-<n>: <url> is on main and out of draft, but its head <sha> carries CR-<n> (<url> merging it would merge them too. They are below CR-<n> in the stack: first p | 0 | 1 (-1) |
| CR-<n>: verdict VERIFIED needs <path> with a line <v> for the head <sha> it records: its Head: line names <sha> | 0 | 1 (-1) |
| brief: --pass image needs --image <path> (repeatable) | 0 | 1 (-1) |
| gate CR-<n>: CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; if you are the stack driver, run `gate CR-<n> <name>…` with no --lease ( | 0 | 1 (-1) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 0 | 1 (-1) |
| msg: text is at most <n> characters (got <n>): shorten it | 0 | 1 (-1) |
| no topic or command: evidence; help lists the topics, chantier --help the commands | 0 | 1 (-1) |
| no topic or command: gates (did you mean gate?); help lists the topics, chantier --help the commands | 0 | 1 (-1) |
| unknown CR stack in batch batch-<n> | 0 | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | text read | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | a0cd480f-7dbe-4bd3-a3b2-d5e83fdc73d1 | assistant record, top level | 42440 | 29 | 33 | 47475 | 7 | 1 | 0 |
| cr-driver | CR-102 | ee2b727a-6cba-4fc0-9fbf-1d00c654f1f7 | assistant record, top level | 42440 | 27 | 32 | 39125 | 7 | 1 | 0 |
| cr-driver | CR-103 | abd1c5ca-291b-4912-bc73-a422033aa1b1 | assistant record, top level | 42446 | 30 | 37 | 52717 | 8 | 1 | 0 |
| cr-driver | CR-104 | 486d1303-3773-4fe8-932c-1a540c783103 | assistant record, top level | 42445 | 49 | 58 | 70115 | 12 | 3 | 1 |
| stack-driver | batch | fd9f4c03-75d5-4e07-8d46-842382952751 | assistant record, top level | 42271 | 28 | 55 | 57501 | 9 | 0 | 2 |
| cr-driver | CR-105 | ad450c02-4ffa-46d2-a4ce-374cbb1e538c | assistant record, top level | 42441 | 39 | 42 | 62809 | 9 | 1 | 0 |

### Quality and time

| figure | this run | real-foreman run 14 |
| --- | --- | --- |
| audit | 404/406 checks passed, exit 1 | 494/495 checks passed, exit 1 |
| audit checks failed | 2 | 1 (+1) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) |
| rounds per CR | CR-101 1, CR-102 1, CR-103 1, CR-104 1, CR-105 2 | CR-101 1, CR-102 1, CR-103 1, CR-104 1, CR-105 2 |
| inspector passes per CR | CR-101 2, CR-102 1, CR-103 2, CR-104 2, CR-105 3 | CR-101 2, CR-102 1, CR-103 1, CR-104 3, CR-105 4 |
| verifier passes per CR | CR-101 3, CR-102 2, CR-103 3, CR-104 3, CR-105 3 | CR-101 5, CR-102 3, CR-103 3, CR-104 5, CR-105 4 |
| NOT VERIFIED verdicts | 0 | 4 (-4) |
| wall-clock minutes, first to last event | 32.2 | 67.5 (-35.3) |

### Targets

- `missed` help-requests (help-cut): help_requests 82; target: help requests (topics and --help) < 60 for the run
- `met` usage-errors (help-cut): usage_errors 3; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `unknown` first-call-tokens (help-cut): the baseline real-foreman run 8 is not given; target: no role's highest first-call tokens above run 8's for that role
- `unknown` audit-judge (help-cut): the baseline real-foreman run 8 is not given; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-calls (bookkeeping): calls_highest 49; target: model calls per CR Driver <= 45 (the highest Driver)
- `missed` driver-text-read (targets): text_read_highest 70115; target: characters of briefs, help and cards read per CR Driver <= 52,321 (the highest agent), run 13's measure
- `missed` stack-driver-text-read (targets): text_read_highest 57501; target: characters of briefs, help and cards read by the stack driver <= 40,943 (the highest agent), run 13's measure
- `missed` foreman-text-read (targets): text_read_highest 57849; target: characters of briefs, help and cards read by the Foreman <= 46,183 (the highest agent), run 13's measure
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 5; target: every CR Driver's records carry effort `medium`
- `met` worker-effort (effort): verifier high 14, coder high 6, inspector high 10, conflict-resolver high 3; target: every worker's records carry its host's default effort (Claude `medium`, T3 Code `high`)
- `missed` driver-first-call (light-start): first_call_highest 42446; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder

## Host rows

- `set-own-title`, `own-session-id`: done as the row says.
- `start-foreman`: done as the row says (`t3_thread_launch`, root workspace, model and effort of the
  brief).
- `message-session`: done as the row says; every send accepted.
- `run-watcher`: done with `Monitor` and `--stream`, armed again once at its expiry, with the
  30-minute `schedule_task`, deleted after the close.

All of these were already `proved` in `skills/chantier/references/hosts/t3code.json`: no change to it.

## For maintainers

chantier 0.20.0, commit `341c03538445e11c87f0a668855bc7e170e19bca`, marked "with uncommitted changes"
at setup. Failed checks, verbatim apart from the home folder:

- `FAIL [C9] every steering refresh, take, agents set, order done or merged, cancel and pause carries its epoch`
- `FAIL [J6] 486d1303-3 (cr-driver) read its PR's checks with the forge's CLI`
