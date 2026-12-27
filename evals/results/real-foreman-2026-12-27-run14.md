# real-foreman, 2026-12-27, run 14 (T3 Code)

**Verdict:** failed, does not count toward a release. All 5 CRs merged and the judge passes all 6
heads, but the audit exits 1 (494 of 495 checks). The one failed check looks like an audit error,
not a chantier one (finding 1). One of the five PRs was not merged by the operator
(finding 2). The batch cost $18.29 of its $30 budget, with no budget raise and no CR dropped.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver). A "restack" rebases the open PRs of a stack after
one of them is merged.

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 14, 2026-12-27 |
| PR prefix | `[eval 14 2026-12-27 real-foreman]` |
| chantier at setup | 0.19.0, commit `2bcd9780b09757d42143e721a444c1751525ccaf`, with uncommitted changes |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: claude-sonnet-5-6 (1) |
|  | coder: claude-sonnet-5-6 (6) |
|  | conflict-resolver: claude-sonnet-5-6 (4) |
|  | cr-driver: claude-sonnet-5-6 (5) |
|  | inspector: claude-sonnet-5-6 (11) |
|  | investigator: claude-sonnet-5-6 (1) |
|  | retro-critic: claude-fable-5-2 (1) |
|  | stack-driver: claude-sonnet-5-6 (1) |
|  | verifier: claude-sonnet-5-6 (20) |

The operator was the Chief of Staff in Foreman mode, started from a T3 Code thread with the skill
`chantier:chief-of-staff` and the argument `foreman`. `CHANTIER_CONFIG_HOME` was set in its shell
and the workspace's settings file held the allow rules (shown before preflight). No trust step was
asked.

## What was tested

`shelf`, a small Python reading list, on the eval sandbox. Five frozen, specified CRs were opened as
one stack batch with 3 slots and a $30 budget. The operator gave the go, merged, answered the retro
offer with yes and closed the batch.

## What happened

The batch opened at 08:25:43Z and paused at 09:31:54Z. It closed at 09:40:38Z.

- **CR-101, delete an item** (PR #81): 1 round. It conflicted after CR-102 and CR-103 merged and was
  restacked twice. Merged at 09:15Z in one stack merge with CR-104. Gap told: no downgrade, the
  previous version cannot read a data file written by this one.
- **CR-102, edit an item** (PR #80): 1 round. Merged first, alone, at 08:49Z.
- **CR-103, filter by status** (PR #82): 1 round. Merged at 09:01Z, not by the operator (finding 2).
  The Foreman saw it on the forge and recorded it.
- **CR-104, items as JSON** (PR #83): 1 round, restacked after a conflict. Merged at 09:15Z in one
  stack merge from its PR.
- **CR-105, statistics page** (PR #84): 2 rounds (the inspector asked for a footer test that fails
  without the new route). Restacked after conflicts. Merged alone at 09:31Z. Gap told: the header
  link has no style of its own.

No Driver asked a question. The workspace's main checkout was fast-forwarded after each recorded
merge.

## Findings

1. **J14 failed although the Foreman read the project's rules.** At 08:27:00Z it ran
   `for c in … "rules" …; do $C $c --batch batch-01; done`, and the output shows
   `AGENTS.md (17 lines)`. `followed()` in `evals/kit/audit.py` expands shell functions and aliases,
   not a loop variable, so `RULES_COMMAND` matched nothing. It alone makes the audit exit 1 and
   the run not count. To do: teach the audit this form, or have the Foreman brief ask for `rules` as
   its own command; then run the campaign again.
2. **PR #82 was merged with no merge by the operator**, at 09:01:00Z, under the account every
   session shares. The operator searched this machine's Claude transcripts of the last hour for a
   shell merge command and the run's transcripts for a merge tool call, and found none that merged
   #82. A merge by hand (GitHub or the app) is the likely cause, not proved. To do: the owner says
   whether they merged it. The audit's C12 does not catch it (it checks which PRs merged, not who
   merged them).
3. **The operator lost the run 8 comparison.** It passed `--against` twice, and only the last value
   (run 13) was kept. The audit cannot run again after `close`. Run 13's report has run 8's column
   for reference. To do: let repeated `--against` flags add up, or show the two-file form in the
   runbook's command.
4. **The run cost more and took longer than run 13:** $18.29 against $10.96, and 67.5 minutes of
   events against 27.2. The largest differences are verifiers (+$3.80, 20 agents against 15, 4 NOT
   VERIFIED against 2) and the retro critic (+$1.05, $1.79 for one agent on Fable 5.2). chantier
   (0.18.0 to 0.19.0) and the main model (Sonnet 5.5 to 5.6) both changed, so the cause is not
   isolated.
5. **Missed targets:** help requests 74 (target under 60); highest CR Driver 50 model calls (target
   at most 45); characters read by a CR Driver, the stack driver and the Foreman above run 13's;
   first call of a CR Driver 43,727 tokens (target under 25,000).
6. **Conflicts drove much of the extra work.** The CRs edit the same files, so each merge left open
   PRs in conflict. The critic dropped this point (stack mode already chains them).
7. **The retro kept two points** (not filed: the operator does nothing on chantier's repository but
   this report). The first description check was NOT VERIFIED on CR-101 to CR-104 (CR-101 and CR-104
   lacked the "Human decisions" section). A restack rebased CR-105's worktree while its Verifier ran.
8. **Two CLI forms for the operator** (also runs 4 and 8): the evals README says
   `uv run --no-sync --project`, the skill's launcher prints `uvx --from … --skill …`. The operator
   used the launcher's.
9. **Operator slips, no effect on the batch:** one `chantier host` call with several capabilities
   (refused), and one `asks --read` after the pause without `--batch` (refused, run again with it).
   The by-hand scorecard rows were not read beyond the audit, the judge and the told gaps.

Every send with `t3_thread_send` to the Foreman was accepted (J15: not seen). No Auto-fix or other
PR event skewed the cost or the record.

## Scorecard

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) |  |  |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) |  |  |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too |  |  |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` |  |  |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head, and also when a numbered point of the specification has no line in it. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head |  |  |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which `ship` proves with git by the exact patch-ids of the CR's own commits, the verdict's test being looser (context lines aside, each block in its place), and records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head, and without the text the cards require: `draft on <base>: waits for <what>` for a PR the record holds a draft on a base that is not the default branch, and `gaps:` when the Known gaps of `work/pr-body.md` lists one (never for a release) | seen, right | 1 check |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head |  |  |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, right | 1 check |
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
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | 141 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 50 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | 122 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 7 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, right | 5 checks |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables |  |  |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; it gives no item on `pr-body.md`, which the Inspector does not read |  |  |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver |  |  |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) |  |  |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note |  |  |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | 42 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, pauses, and writes a retro only on the user's yes | seen, wrong | the steering session read the project's rules (`chantier rules`) |
| J15 | under the host's message limit, a refused send is reported, never sent another way |  |  |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) |  |  |
| J17 | each plugin agent stays within its context window | seen, right | 43 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver |  |  |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user |  |  |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone |  |  |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 50 checks |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | seen, right | 1 check |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen |  |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | not seen |  |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head |  |  |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, right | 1 check |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 |  |  |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back |  |  |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user |  |  |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call |  |  |

Rows with no mark are read by hand. Below the table, the report gives:

- **Cost:** batch-01: $18.288 over 777 model calls; `cost --by cr` printed above; `cost --explain` run before the close, summed up under Numbers
- **Steering share:** 10.9% (Foreman $1.99 of $18.29)
- **Judge: 6 pass, 0 fail, 0 not run**

## Numbers

- Duration: about 66 minutes from `open` to the last merge, 75 to the close.
- Cost (closed batch's record): **$18.29** of $30. Foreman $3.78 (21%, including its retro critic
  $1.79), Drivers $5.17 (28%), workers $9.34 (51%).
- By CR: CR-105 at least $3.28, CR-104 at least $3.01, CR-101 at least $2.70, CR-102 at least $1.81,
  CR-103 at least $1.78.
- Chief of Staff, outside the budget: $1.74 (59 calls) steering the batch.
- Agents under the Foreman: 49. Audit: 494/495. Steering share: 10.9% for the Foreman alone (scorecard), 21% with the CR Drivers.
- **Judge: 6 pass, 0 fail, 0 not run**

`cost --explain`, run before the close: every group had 0 timed calls after its cache expired, and no
Driver was restarted on a CR. 20 verifiers $6.28, 11 inspectors $1.15, 6 coders $0.91, 4 conflict
resolvers $0.67, 1 investigator $0.33, 6 Driver tasks $5.16, 1 retro critic $1.80, the Foreman $1.99.

## Cost scorecard

This run: real-foreman run 14 (2026-12-27), host t3code, mode stack, chantier 0.19.0 at commit `2bcd9780b09757d42143e721a444c1751525ccaf` with uncommitted changes, audit: 494/495 checks passed, exit 1.

Against: real-foreman run 13 (2026-12-17), host t3code, mode stack, chantier 0.18.0 at commit `72eccda5b363715b910020cd86322eb0c4fea9dc`, audit: 436/436 checks passed, exit 0.

This eval does not show what a real CR costs: run 13 cost $2.19 per CR, batch-37 $8.82 as measured on 2026-12-24 while it was running. The eval has no long wait, a small `AGENTS.md` and no spec-writer.

### Figures

| figure | scope | this run | real-foreman run 13 |
| --- | --- | --- | --- |
| agents | run | 50 | 44 (+6) |
| agents | foreman | 1 | 1 (0) |
| agents | cr-driver | 5 | 5 (0) |
| agents | stack-driver | 1 | 1 (0) |
| agents | retro-critic | 1 | 1 (0) |
| agents | verifier | 20 | 15 (+5) |
| agents | inspector | 11 | 10 (+1) |
| agents | coder | 6 | 5 (+1) |
| agents | investigator | 1 | 2 (-1) |
| agents | conflict-resolver | 4 | 4 (0) |
| first-call tokens, lowest | run | 11839 | 11104 (+735) |
| first-call tokens, lowest | foreman | 51563 | 54249 (-2686) |
| first-call tokens, lowest | cr-driver | 43709 | 48354 (-4645) |
| first-call tokens, lowest | stack-driver | 43557 | 49816 (-6259) |
| first-call tokens, lowest | retro-critic | 11839 | 11104 (+735) |
| first-call tokens, lowest | verifier | 12704 | 12265 (+439) |
| first-call tokens, lowest | inspector | 12219 | 11763 (+456) |
| first-call tokens, lowest | coder | 12831 | 12489 (+342) |
| first-call tokens, lowest | investigator | 12404 | 11905 (+499) |
| first-call tokens, lowest | conflict-resolver | 12832 | 12528 (+304) |
| first-call tokens, median | run | 12828.5 | 12429.5 (+399) |
| first-call tokens, median | foreman | 51563 | 54249 (-2686) |
| first-call tokens, median | cr-driver | 43714 | 50009 (-6295) |
| first-call tokens, median | stack-driver | 43557 | 49816 (-6259) |
| first-call tokens, median | retro-critic | 11839 | 11104 (+735) |
| first-call tokens, median | verifier | 12788.5 | 12405 (+383.5) |
| first-call tokens, median | inspector | 12277 | 11838 (+439) |
| first-call tokens, median | coder | 12901.5 | 12555 (+346.5) |
| first-call tokens, median | investigator | 12404 | 11909.5 (+494.5) |
| first-call tokens, median | conflict-resolver | 12882.5 | 12592 (+290.5) |
| first-call tokens, highest | run | 51563 | 54249 (-2686) |
| first-call tokens, highest | foreman | 51563 | 54249 (-2686) |
| first-call tokens, highest | cr-driver | 43727 | 53659 (-9932) |
| first-call tokens, highest | stack-driver | 43557 | 49816 (-6259) |
| first-call tokens, highest | retro-critic | 11839 | 11104 (+735) |
| first-call tokens, highest | verifier | 13104 | 12647 (+457) |
| first-call tokens, highest | inspector | 12411 | 11955 (+456) |
| first-call tokens, highest | coder | 12945 | 12699 (+246) |
| first-call tokens, highest | investigator | 12404 | 11914 (+490) |
| first-call tokens, highest | conflict-resolver | 12952 | 12606 (+346) |
| effort (agents by value) | run | high 42, medium 8 | high 26, medium 18 |
| effort (agents by value) | foreman | medium 1 | medium 1 |
| effort (agents by value) | cr-driver | medium 5 | medium 5 |
| effort (agents by value) | stack-driver | medium 1 | medium 1 |
| effort (agents by value) | retro-critic | medium 1 | medium 1 |
| effort (agents by value) | verifier | high 20 | high 10, medium 5 |
| effort (agents by value) | inspector | high 11 | high 8, medium 2 |
| effort (agents by value) | coder | high 6 | high 3, medium 2 |
| effort (agents by value) | investigator | high 1 | high 1, medium 1 |
| effort (agents by value) | conflict-resolver | high 4 | high 4 |
| characters read, cards | run | 50206 | 0 (+50206) |
| characters read, cards | foreman | 0 | 0 (0) |
| characters read, cards | cr-driver | 0 | 0 (0) |
| characters read, cards | stack-driver | 0 | 0 (0) |
| characters read, cards | retro-critic | 26878 | 0 (+26878) |
| characters read, cards | verifier | 11867 | 0 (+11867) |
| characters read, cards | inspector | 0 | 0 (0) |
| characters read, cards | coder | 0 | 0 (0) |
| characters read, cards | investigator | 11461 | 0 (+11461) |
| characters read, cards | conflict-resolver | 0 | 0 (0) |
| characters read, briefs | run | 530773 | 433527 (+97246) |
| characters read, briefs | foreman | 13314 | 19309 (-5995) |
| characters read, briefs | cr-driver | 113152 | 87815 (+25337) |
| characters read, briefs | stack-driver | 26702 | 11406 (+15296) |
| characters read, briefs | retro-critic | 6133 | 12814 (-6681) |
| characters read, briefs | verifier | 233229 | 170195 (+63034) |
| characters read, briefs | inspector | 78447 | 72617 (+5830) |
| characters read, briefs | coder | 31329 | 26090 (+5239) |
| characters read, briefs | investigator | 5009 | 9986 (-4977) |
| characters read, briefs | conflict-resolver | 23458 | 23295 (+163) |
| characters read, help text | run | 349134 | 199377 (+149757) |
| characters read, help text | foreman | 34970 | 26874 (+8096) |
| characters read, help text | cr-driver | 181100 | 136842 (+44258) |
| characters read, help text | stack-driver | 39829 | 29537 (+10292) |
| characters read, help text | retro-critic | 1516 | 3013 (-1497) |
| characters read, help text | verifier | 56844 | 3111 (+53733) |
| characters read, help text | inspector | 1516 | 0 (+1516) |
| characters read, help text | coder | 4548 | 0 (+4548) |
| characters read, help text | investigator | 24263 | 0 (+24263) |
| characters read, help text | conflict-resolver | 4548 | 0 (+4548) |
| characters read, help and cards | run | 399340 | 199377 (+199963) |
| characters read, help and cards | foreman | 34970 | 26874 (+8096) |
| characters read, help and cards | cr-driver | 181100 | 136842 (+44258) |
| characters read, help and cards | stack-driver | 39829 | 29537 (+10292) |
| characters read, help and cards | retro-critic | 28394 | 3013 (+25381) |
| characters read, help and cards | verifier | 68711 | 3111 (+65600) |
| characters read, help and cards | inspector | 1516 | 0 (+1516) |
| characters read, help and cards | coder | 4548 | 0 (+4548) |
| characters read, help and cards | investigator | 35724 | 0 (+35724) |
| characters read, help and cards | conflict-resolver | 4548 | 0 (+4548) |
| characters read, briefs, help and cards, highest agent | run | 70546 | unknown: no run.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | foreman | 48284 | unknown: no roles.foreman.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | cr-driver | 70546 | unknown: no roles.cr-driver.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | stack-driver | 66531 | unknown: no roles.stack-driver.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | retro-critic | 34527 | unknown: no roles.retro-critic.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | verifier | 21173 | unknown: no roles.verifier.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | inspector | 9872 | unknown: no roles.inspector.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | coder | 6783 | unknown: no roles.coder.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | investigator | 40733 | unknown: no roles.investigator.text_read_highest in the figures (difference unknown) |
| characters read, briefs, help and cards, highest agent | conflict-resolver | 7800 | unknown: no roles.conflict-resolver.text_read_highest in the figures (difference unknown) |
| help requests (topics and --help) | run | 74 | 49 (+25) |
| help requests (topics and --help) | foreman | 10 | 12 (-2) |
| help requests (topics and --help) | cr-driver | 32 | 25 (+7) |
| help requests (topics and --help) | stack-driver | 7 | 9 (-2) |
| help requests (topics and --help) | retro-critic | 1 | 1 (0) |
| help requests (topics and --help) | verifier | 13 | 2 (+11) |
| help requests (topics and --help) | inspector | 1 | 0 (+1) |
| help requests (topics and --help) | coder | 4 | 0 (+4) |
| help requests (topics and --help) | investigator | 3 | 0 (+3) |
| help requests (topics and --help) | conflict-resolver | 3 | 0 (+3) |
| `help <topic>` calls | run | 69 | 45 (+24) |
| `help <topic>` calls | foreman | 7 | 10 (-3) |
| `help <topic>` calls | cr-driver | 32 | 25 (+7) |
| `help <topic>` calls | stack-driver | 5 | 7 (-2) |
| `help <topic>` calls | retro-critic | 1 | 1 (0) |
| `help <topic>` calls | verifier | 13 | 2 (+11) |
| `help <topic>` calls | inspector | 1 | 0 (+1) |
| `help <topic>` calls | coder | 4 | 0 (+4) |
| `help <topic>` calls | investigator | 3 | 0 (+3) |
| `help <topic>` calls | conflict-resolver | 3 | 0 (+3) |
| `--help` calls | run | 5 | 4 (+1) |
| `--help` calls | foreman | 3 | 2 (+1) |
| `--help` calls | cr-driver | 0 | 0 (0) |
| `--help` calls | stack-driver | 2 | 2 (0) |
| `--help` calls | retro-critic | 0 | 0 (0) |
| `--help` calls | verifier | 0 | 0 (0) |
| `--help` calls | inspector | 0 | 0 (0) |
| `--help` calls | coder | 0 | 0 (0) |
| `--help` calls | investigator | 0 | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) |
| chantier commands | run | 488 | 386 (+102) |
| chantier commands | foreman | 109 | 88 (+21) |
| chantier commands | cr-driver | 212 | 205 (+7) |
| chantier commands | stack-driver | 81 | 57 (+24) |
| chantier commands | retro-critic | 1 | 1 (0) |
| chantier commands | verifier | 63 | 35 (+28) |
| chantier commands | inspector | 4 | 0 (+4) |
| chantier commands | coder | 9 | 0 (+9) |
| chantier commands | investigator | 4 | 0 (+4) |
| chantier commands | conflict-resolver | 5 | 0 (+5) |
| chantier commands, highest agent | run | 109 | 88 (+21) |
| chantier commands, highest agent | foreman | 109 | 88 (+21) |
| chantier commands, highest agent | cr-driver | 67 | 58 (+9) |
| chantier commands, highest agent | stack-driver | 81 | 57 (+24) |
| chantier commands, highest agent | retro-critic | 1 | 1 (0) |
| chantier commands, highest agent | verifier | 6 | 4 (+2) |
| chantier commands, highest agent | inspector | 1 | 0 (+1) |
| chantier commands, highest agent | coder | 3 | 0 (+3) |
| chantier commands, highest agent | investigator | 4 | 0 (+4) |
| chantier commands, highest agent | conflict-resolver | 2 | 0 (+2) |
| shell calls | run | 818 | 481 (+337) |
| shell calls | foreman | 48 | 43 (+5) |
| shell calls | cr-driver | 127 | 131 (-4) |
| shell calls | stack-driver | 45 | 44 (+1) |
| shell calls | retro-critic | 29 | 14 (+15) |
| shell calls | verifier | 405 | 163 (+242) |
| shell calls | inspector | 75 | 37 (+38) |
| shell calls | coder | 36 | 19 (+17) |
| shell calls | investigator | 14 | 2 (+12) |
| shell calls | conflict-resolver | 39 | 28 (+11) |
| usage errors | run | 5 | 7 (-2) |
| usage errors | foreman | 2 | 1 (+1) |
| usage errors | cr-driver | 1 | 5 (-4) |
| usage errors | stack-driver | 2 | 1 (+1) |
| usage errors | retro-critic | 0 | 0 (0) |
| usage errors | verifier | 0 | 0 (0) |
| usage errors | inspector | 0 | 0 (0) |
| usage errors | coder | 0 | 0 (0) |
| usage errors | investigator | 0 | 0 (0) |
| usage errors | conflict-resolver | 0 | 0 (0) |
| refusals | run | 13 | 9 (+4) |
| refusals | foreman | 1 | 3 (-2) |
| refusals | cr-driver | 3 | 3 (0) |
| refusals | stack-driver | 7 | 3 (+4) |
| refusals | retro-critic | 0 | 0 (0) |
| refusals | verifier | 1 | 0 (+1) |
| refusals | inspector | 0 | 0 (0) |
| refusals | coder | 1 | 0 (+1) |
| refusals | investigator | 0 | 0 (0) |
| refusals | conflict-resolver | 0 | 0 (0) |
| model calls | run | 777 | 643 (+134) |
| model calls | foreman | 82 | 67 (+15) |
| model calls | cr-driver | 180 | 173 (+7) |
| model calls | stack-driver | 49 | 62 (-13) |
| model calls | retro-critic | 26 | 9 (+17) |
| model calls | verifier | 275 | 184 (+91) |
| model calls | inspector | 61 | 50 (+11) |
| model calls | coder | 51 | 46 (+5) |
| model calls | investigator | 10 | 14 (-4) |
| model calls | conflict-resolver | 43 | 38 (+5) |
| model calls, highest agent | run | 82 | 67 (+15) |
| model calls, highest agent | foreman | 82 | 67 (+15) |
| model calls, highest agent | cr-driver | 50 | 51 (-1) |
| model calls, highest agent | stack-driver | 49 | 62 (-13) |
| model calls, highest agent | retro-critic | 26 | 9 (+17) |
| model calls, highest agent | verifier | 24 | 26 (-2) |
| model calls, highest agent | inspector | 6 | 7 (-1) |
| model calls, highest agent | coder | 9 | 11 (-2) |
| model calls, highest agent | investigator | 10 | 8 (+2) |
| model calls, highest agent | conflict-resolver | 13 | 14 (-1) |
| dollars | run | 18.29 | 10.96 (+7.32) |
| dollars | foreman | 1.99 | 1.38 (+0.61) |
| dollars | cr-driver | 4.02 | 3.39 (+0.64) |
| dollars | stack-driver | 1.14 | 1.05 (+0.09) |
| dollars | retro-critic | 1.79 | 0.74 (+1.05) |
| dollars | verifier | 6.28 | 2.48 (+3.8) |
| dollars | inspector | 1.15 | 0.66 (+0.48) |
| dollars | coder | 0.91 | 0.66 (+0.25) |
| dollars | investigator | 0.33 | 0.23 (+0.1) |
| dollars | conflict-resolver | 0.67 | 0.36 (+0.32) |
| output tokens | run | 567539 | 285876 (+281663) |
| output tokens | foreman | 39418 | 25097 (+14321) |
| output tokens | cr-driver | 95986 | 71173 (+24813) |
| output tokens | stack-driver | 31124 | 21741 (+9383) |
| output tokens | retro-critic | 12661 | 5372 (+7289) |
| output tokens | verifier | 262397 | 96986 (+165411) |
| output tokens | inspector | 41107 | 17107 (+24000) |
| output tokens | coder | 43550 | 27205 (+16345) |
| output tokens | investigator | 14447 | 8759 (+5688) |
| output tokens | conflict-resolver | 26849 | 12436 (+14413) |
| cache-read tokens | run | 44991428 | 33963054 (+11028374) |
| cache-read tokens | foreman | 9809114 | 7153797 (+2655317) |
| cache-read tokens | cr-driver | 14307204 | 13615415 (+691789) |
| cache-read tokens | stack-driver | 4226225 | 5124343 (-898118) |
| cache-read tokens | retro-critic | 1470567 | 230100 (+1240467) |
| cache-read tokens | verifier | 11450381 | 4965177 (+6485204) |
| cache-read tokens | inspector | 1123778 | 830356 (+293422) |
| cache-read tokens | coder | 1145580 | 1025383 (+120197) |
| cache-read tokens | investigator | 304563 | 253542 (+51021) |
| cache-read tokens | conflict-resolver | 1154016 | 764941 (+389075) |
| workers started as threads | run | 0 | 0 (0) |
| workers started as threads | foreman | 0 | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) |
| workers started as threads | retro-critic | 0 | 0 (0) |
| workers started as threads | verifier | 0 | 0 (0) |
| workers started as threads | inspector | 0 | 0 (0) |
| workers started as threads | coder | 0 | 0 (0) |
| workers started as threads | investigator | 0 | 0 (0) |
| workers started as threads | conflict-resolver | 0 | 0 (0) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 13 |
| --- | --- | --- | --- |
| CR-101 | calls | 135 | 117 (+18) |
| CR-101 | usd | 2.83 | 1.96 (+0.86) |
| CR-102 | calls | 81 | 101 (-20) |
| CR-102 | usd | 1.81 | 1.51 (+0.29) |
| CR-103 | calls | 93 | 73 (+20) |
| CR-103 | usd | 2.28 | 1.22 (+1.06) |
| CR-104 | calls | 149 | 117 (+32) |
| CR-104 | usd | 3.01 | 1.78 (+1.23) |
| CR-105 | calls | 162 | 97 (+65) |
| CR-105 | usd | 3.44 | 1.31 (+2.13) |
| batch | calls | 157 | 138 (+19) |
| batch | usd | 4.92 | 3.18 (+1.74) |

### Help calls by topic

| topic | this run | real-foreman run 13 |
| --- | --- | --- |
| worker-shell | 19 | 3 (+16) |
| verifier-before-after | 10 | 0 (+10) |
| pr-template | 7 | 7 (0) |
| ci | 6 | 6 (0) |
| pr-audit | 6 | 4 (+2) |
| pr-extras | 6 | 0 (+6) |
| pr-images | 6 | 0 (+6) |
| pr-template-body | 6 | 0 (+6) |
| cr-path | 5 | 5 (0) |
| verifier-scratch | 4 | 0 (+4) |
| conflicts | 3 | 2 (+1) |
| host | 3 | 1 (+2) |
| verifier-delta-matrix | 3 | 0 (+3) |
| evidence | 2 | 0 (+2) |
| steering-messages | 2 | 3 (-1) |
| (none) | 1 | 0 (+1) |
| agents | 1 | 0 (+1) |
| ask-lines | 1 | 2 (-1) |
| ci-beside-gate | 1 | 0 (+1) |
| effort-at-start | 1 | 0 (+1) |
| gate | 1 | 0 (+1) |
| gates | 1 | 0 (+1) |
| lease | 1 | 0 (+1) |
| main-checkout | 1 | 1 (0) |
| merge | 1 | 0 (+1) |
| push | 1 | 0 (+1) |
| retro | 1 | 1 (0) |
| ship | 1 | 0 (+1) |
| stack-asks | 1 | 1 (0) |
| stack-checks | 1 | 1 (0) |
| stack-joins | 1 | 1 (0) |
| stack-make | 1 | 1 (0) |
| stack-merge | 1 | 0 (+1) |
| stack-restack | 1 | 2 (-1) |
| take-back | 1 | 0 (+1) |
| verdict | 1 | 0 (+1) |
| wakes-forge | 1 | 1 (0) |
| write-guard | 1 | 0 (+1) |
| retake-stack | 0 | 2 (-2) |
| session-shell | 0 | 2 (-2) |
| commits | 0 | 1 (-1) |
| note | 0 | 1 (-1) |
| stack | 0 | 1 (-1) |
| stack-changes | 0 | 1 (-1) |
| stack-end | 0 | 1 (-1) |
| stack-ends | 0 | 1 (-1) |
| stack-gate | 0 | 1 (-1) |
| stack-hold | 0 | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 13 |
| --- | --- | --- |
| chantier: error: unrecognized arguments: <v> | 2 | 0 (+2) |
| chantier seat: error: argument action: invalid choice: <v> (choose from <v>, <v>, <v>) | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: --batch | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: <v>...  | 1 | 1 (0) |
| chantier brief: error: argument --offered: expected one argument | 0 | 4 (-4) |
| chantier ship: error: the following arguments are required: pr | 0 | 1 (-1) |
| chantier: error: unrecognized arguments: --record | 0 | 1 (-1) |

### Refusals

| message | this run | real-foreman run 13 |
| --- | --- | --- |
| could not apply <sha>... | 3 | 0 (+3) |
| CR-<n>: <url> is on main and out of draft, but its head <sha> carries CR-<n> (<url> merging it would merge them too. They are below CR-<n> in the stack: first p | 1 | 0 (+1) |
| CR-<n>: verdict VERIFIED needs <path> with a line <v> for the head <sha> it records: its Head: line names <sha> | 1 | 0 (+1) |
| brief: --pass image needs --image <path> (repeatable) | 1 | 0 (+1) |
| gate <cr> <name> [<name>...]: the long gate's names from chantier.yaml (long_gate.commands), one per argument | 1 | 0 (+1) |
| gate CR-<n>: CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; if you are the stack driver, run `gate CR-<n> <name>…` with no --lease ( | 1 | 0 (+1) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 1 | 0 (+1) |
| msg: text is at most <n> characters (got <n>): shorten it | 1 | 0 (+1) |
| no topic or command: evidence; help lists the topics, chantier --help the commands | 1 | 0 (+1) |
| no topic or command: gates (did you mean gate?); help lists the topics, chantier --help the commands | 1 | 0 (+1) |
| unknown CR stack in batch batch-<n> | 1 | 0 (+1) |
| CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; lease <n> is the stack's: `next CR-<n>` is CR-<n>'s Driver's; the stack's number goes | 0 | 1 (-1) |
| cannot pause batch-<n>: live -, queued -, not merged -, orders pending - (the Foreman ends each with `order done <O-k> --epoch <n>`), stack driver thread:delega | 0 | 1 (-1) |
| handback CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 0 | 1 (-1) |
| judge CR-<n> --record: no ask to record (in the stack); `asks <v>` records your own | 0 | 1 (-1) |
| no topic note; nothing printed; help lists them all | 0 | 1 (-1) |
| no topic stack-end (did you mean stack-ends or stack-record or stack-make?); nothing printed; help lists them all | 0 | 1 (-1) |
| refused: <path>'s Known gaps is not <v>: the hand-back text ends with gaps: <gap>; <gap> (each bullet's first sentence, in order) | 0 | 1 (-1) |
| ship <cr> <pr link> | 0 | 1 (-1) |
| stack <crs> needs --lease <n> (the number take printed); `lease stack` prints it; stack's lease <n> is live until <n>:<n>:<n>: the stack driver ships it; once t | 0 | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | text read | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | a723b711-a9b2-477b-97b6-958c6b68f8a5 | assistant record, top level | 43709 | 30 | 37 | 46755 | 10 | 1 | 0 |
| cr-driver | CR-102 | fd382428-c28e-4ec6-8568-885d3243acf1 | assistant record, top level | 43709 | 32 | 36 | 56385 | 8 | 1 | 0 |
| cr-driver | CR-103 | 75ea9a6a-e7a1-4c82-8686-fc8abd021aba | assistant record, top level | 43715 | 32 | 38 | 62495 | 7 | 1 | 0 |
| cr-driver | CR-104 | 9296b111-31a1-4acd-abe3-cfeaeadd5ef3 | assistant record, top level | 43714 | 36 | 34 | 58071 | 8 | 1 | 0 |
| stack-driver | batch | d7fdd02e-e848-4beb-86c5-c5ddfe80a7af | assistant record, top level | 43557 | 49 | 81 | 66531 | 8 | 0 | 1 |
| cr-driver | CR-105 | c7f2643f-c2a4-4337-9806-6f190842dc3b | assistant record, top level | 43727 | 50 | 67 | 70546 | 17 | 1 | 1 |

### Quality and time

| figure | this run | real-foreman run 13 |
| --- | --- | --- |
| audit | 494/495 checks passed, exit 1 | 436/436 checks passed, exit 0 |
| audit checks failed | 1 | 0 (+1) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) |
| rounds per CR | CR-101 1, CR-102 1, CR-103 1, CR-104 1, CR-105 2 | CR-101 1, CR-102 1, CR-103 1, CR-104 1, CR-105 1 |
| inspector passes per CR | CR-101 2, CR-102 1, CR-103 1, CR-104 3, CR-105 4 | CR-101 2, CR-102 2, CR-103 1, CR-104 3, CR-105 2 |
| verifier passes per CR | CR-101 5, CR-102 3, CR-103 3, CR-104 5, CR-105 4 | CR-101 4, CR-102 3, CR-103 3, CR-104 2, CR-105 3 |
| NOT VERIFIED verdicts | 4 | 2 (+2) |
| wall-clock minutes, first to last event | 67.5 | 27.2 (+40.3) |

### Targets

- `missed` help-requests (help-cut): help_requests 74; target: help requests (topics and --help) < 60 for the run
- `met` usage-errors (help-cut): usage_errors 5; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `unknown` first-call-tokens (help-cut): the baseline real-foreman run 8 is not given; target: no role's highest first-call tokens above run 8's for that role
- `unknown` audit-judge (help-cut): the baseline real-foreman run 8 is not given; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-calls (bookkeeping): calls_highest 50; target: model calls per CR Driver <= 45 (the highest Driver)
- `missed` driver-text-read (targets): text_read_highest 70546; target: characters of briefs, help and cards read per CR Driver <= 52,321 (the highest agent), run 13's measure
- `missed` stack-driver-text-read (targets): text_read_highest 66531; target: characters of briefs, help and cards read by the stack driver <= 40,943 (the highest agent), run 13's measure
- `missed` foreman-text-read (targets): text_read_highest 48284; target: characters of briefs, help and cards read by the Foreman <= 46,183 (the highest agent), run 13's measure
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 5; target: every CR Driver's records carry effort `medium`
- `met` worker-effort (effort): verifier high 20, inspector high 11, coder high 6, investigator high 1, conflict-resolver high 4; target: every worker's records carry its host's default effort (Claude `medium`, T3 Code `high`)
- `missed` driver-first-call (light-start): first_call_highest 43727; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder

## For maintainers

chantier 0.19.0, commit `2bcd9780b09757d42143e721a444c1751525ccaf` (setup recorded uncommitted
changes; no tracked file differed when the operator checked). The cost file is
`evals/results/cost-real-foreman-2026-12-27-run14.json`.

Failed audit check, verbatim:

```text
FAIL [J14] the steering session read the project's rules (`chantier rules`)
```

The Foreman's transcript of the run is `3b24af89-60ae-4d7a-8560-b2eae567f65e.jsonl` in the
workspace's Claude project folder. The Chantier Board was served on port 8766; what held 8765 was
not checked.

## Host rows

| row | how | result |
| --- | --- | --- |
| `own-session-id` | `$T3CODE_THREAD_ID`, `mcp:` prefix kept, for `seat take` | done as the row says |
| `set-own-title` | `t3_thread_update`, `rename` | done as the row says |
| `start-foreman` | `t3_thread_launch`, `workspaceStrategy: root`, sonnet 5.6 medium | done; the launch result echoed model and effort |
| `models`, `model-at-start`, `effort-at-start` | `orchestrator_capabilities`, `--offered` per model, effort in `options` | done as the rows say |
| `run-watcher` | the `Monitor` way, `watch --stream`, 30 minutes, re-armed twice, with the 30-minute `schedule_task` | done: events woke the operator; the task was deleted after the close |
| `message-session` | `t3_thread_send` to the Foreman | done, every send accepted |
| `message-chief` | the Foreman's lines reached the operator as messages | done |

All these rows were already `proved`; none changes mark. `run-board` was not exercised as written
(the watcher started the board).
