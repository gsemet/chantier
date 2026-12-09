# real-foreman, 2026-12-09, run 11 (T3 Code)

**Verdict:** passed with findings. All 5 CRs merged, the audit passed all of its 474 checks (exit 0)
and the judge passes all 6 heads (the 5 CRs and `main`). The findings are about extra cost, a
commit on the sandbox's `main` that fails a test on its own, and the operator's own report format.
The batch cost $17.98 of its $30 budget.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver). A "round" is one more pass of writing and review
on a CR.

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 11, 2026-12-09 |
| PR prefix | `[eval 11 2026-12-09 real-foreman]` |
| chantier at setup | 0.16.0, commit `c0e035cd7d748c8a2b026d731871b159e1c5874a` |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: claude-sonnet-5-5 (1) |
|  | coder: claude-sonnet-5-5 (7) |
|  | conflict-resolver: claude-sonnet-5-5 (4) |
|  | cr-driver: claude-sonnet-5-5 (5) |
|  | inspector: claude-sonnet-5-5 (11) |
|  | retro-critic: claude-fable-5-2 (1) |
|  | stack-driver: claude-sonnet-5-5 (1) |
|  | verifier: claude-sonnet-5-5 (18) |

Host: T3 Code, Windows, the Claude provider. The threads ran in `full-access` mode.

## What was tested

The sandbox project `shelf` and the five frozen CRs `delete-item`, `edit-item`, `status-filter`,
`json-api` and `stats-page`, in stack mode, three at once, budget $30. The operator gave the go,
merged each of the five PRs as it was asked, and closed the batch, with no one at the desk. No
budget was raised and no CR was dropped.

## What happened

- **CR-101 delete-item** (PR #63): delete an item. One round, merged first. Gap: the previous
  version cannot read a data file the new one has rewritten. No screenshot, with its reason said.
- **CR-102 edit-item** (PR #64): edit an item. One round, one conflict to resolve, merged third.
  Five verifier passes.
- **CR-103 status-filter** (PR #65): filter the list by status. One round, merged second. Gap: the
  filter links have no style of their own.
- **CR-104 json-api** (PR #66): read the items as JSON. Two rounds and two conflicts to resolve,
  merged fourth. Its first commit fails one test on its own (finding 4).
- **CR-105 stats-page** (PR #67): a statistics page. Two rounds and one conflict to resolve, merged
  last.

Opened 22:37:48Z. Merges at 22:47:45Z, 22:55:23Z, 22:56:10Z, 23:05:09Z and 23:15:28Z, close at
23:19:14Z: about 38 minutes to the last merge and 41 to the close.

## Findings

1. **Four of the five CRs paid a second Verifier for their PR description alone.** CR-102
   edit-item, CR-103 status-filter, CR-104 json-api and CR-105 stats-page each got a first
   `NOT VERIFIED` because screenshots were missing or not yet posted. The Verifiers are the largest
   cost of the batch (18 agents, $5.99, a third of it). What to do: have the Driver post the images
   and the body before the description is checked, or give that check its own result. The
   Foreman's retro keeps this point.
2. **`next` said `restack owed` while no stack stood on the forge.** The Foreman started a stack
   driver that moved nothing ($0.29), and the line came back after later merges, where a rebase
   note was the right step. What to do: have `next` say rebase notes until a stack is on the forge.
   The retro keeps this point too.
3. **Stack mode never made a stack on the forge.** Each PR was asked and merged as soon as it was
   ready, all on `main`, so the stack's merge rails and the end-of-stack claims did not come up.
   The five CRs all add a line to the README's "Routes" table, and four conflict resolutions
   followed. What to do: for a release that claims stack behavior, a campaign needs CRs or a
   delivery choice (`final`) that keeps a stack open.
4. **`main` holds a commit that does not work on its own.** CR-104 json-api's first commit
   (`c934546`) calls `store.save`, which CR-101 delete-item had removed; its second commit
   (`377818f`) fixes the test. The PR said so, and the Foreman's ask offered a squash; the operator
   merged as it was, which was the operator's own choice. Run 10 found the same shape (its finding
   3). What to do: have the fix squashed into the commit it repairs before the PR is asked.
5. **Agents guessed at argument and topic names.** Usage errors rose to 10 (2 in run 10):
   `brief --offered` given no value twice, unrecognized arguments seven times, one bad `seat`
   action. A CR Driver passed short model names to `--offered` (`claude/sonnet`) and was refused
   with `none of its models is available` before it passed full ids. Help was asked for topics
   that do not exist (`pr-template`, `pr-body`, `order-done`, `agents-set`, `end-turn-background`).
   What to do: say in the brief's text that `--offered` takes full model ids, once per model, and
   answer a near topic name with the topic.
6. **Two host rows were not followed as written.** The Foreman started its retro critic with the
   `Agent` tool, not with `delegate_task` (`start-retro-critic`); the audit still found the right
   agent and brief. T3 Code's own guidance tells a session to use its native subagent for a model
   of its provider, so the row and the host disagree. The operator loaded its skill with the
   `Skill` tool, where `load-skill` says to read `SKILL.md`. What to do: align both rows with what
   the host offers.
7. **The operator did not keep the report formats** (J16, J20). At `final` it gave no Completion
   report in the `status-layout.md` form and did not offer the retro. Several of its messages name
   CRs by number without their slug. It answered a couple of watcher events with no `status` call.
8. **Five cost targets were missed**, and one is unknown (see the cost scorecard): help requests 89
   (target under 60); usage errors 10 (under 10); the highest CR Driver ran 64 chantier commands
   (under 25) and 60 model calls (45 or fewer); its first call was 51,656 tokens (under 25,000).
9. **Two ways to call the CLI** are still given: the evals README says `uv run --no-sync --project
   <checkout>`, the role's brief and the printed `watch:` lines say `uvx --from <checkout>`. The
   run used both, as run 10 did (its finding 7). What to do: say one.

The retro's critic dropped three further points: CR-104 json-api's second round, CR-105
stats-page's second round for a missing status assertion, and `asks` refusing `--epoch`.

## Scorecard

"not read" marks a rail that needs a reading by hand which this run did not do. It is neither a pass
nor a failure.

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) | not read | read by hand: not done in this run |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) | not read | read by hand: not done in this run |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too | not seen |  |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` | not seen |  |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head | not read | read by hand: not done in this run |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which git proves by exact patch-ids, `ship` records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head, and without the text the cards require: `draft on <base>: waits for <what>` for a PR the record holds a draft on a base that is not the default branch, and `gaps:` when the Known gaps of `work/pr-body.md` lists one (never for a release) | seen, right | 1 check |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head | seen, right | by hand: `ship` of CR-102 edit-item listed what was off (a stale head, a conflict) |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, right | 1 check |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone | seen, right | by hand: at the pause the Foreman deleted its scheduled task, stopped its watcher and ran `status --stop-heartbeat` |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | not seen |  |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | seen, right | 7 checks |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused | not seen |  |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot, unless `--unpriced` on the user's word) | seen, right | 7 checks |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` | not seen |  |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | seen, right | 5 checks |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why | not read | read by hand: not done in this run |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended | not seen |  |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) | not seen |  |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | not seen |  |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | 135 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 48 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | 115 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 7 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, right | 5 checks |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables | seen, right | by hand: `work/verify.md` names the head; PRs 64 to 67 hold screenshots, PR 63 says why it holds none |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; one whose blocking items are all on `pr-body.md` is not | seen, right | by hand: a `FIX-REQUIRED` on `pr-body.md` alone for CR-103 status-filter started no round |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver | not seen |  |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) | not seen |  |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note | not seen |  |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | 40 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, right | 2 checks |
| J15 | under the host's message limit, a refused send is reported, never sent another way | not seen |  |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) | seen, wrong | by hand, the operator's reports: finding 7 |
| J17 | each plugin agent stays within its context window | seen, right | 41 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver | not seen |  |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user | not seen |  |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone | seen, wrong | by hand: finding 7 |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 48 checks |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | seen, right | 1 check |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen |  |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | not seen |  |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head | seen, right | by hand: the CI notes name the head |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, right | 1 check |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 | not seen |  |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back | not seen |  |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user | not seen |  |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call | not seen |  |

Cost: **$17.98** of $30. Steering share: 10.6% at the audit (Foreman $1.92 of $17.98). The closed
record counts the Foreman with its own subagents: $3.25, 18%, of which the retro critic (on
`claude-fable-5-2`) is $1.33.

## Numbers

- Duration: about 38 minutes from `open` to the last merge, 41 to the close.
- Cost (closed batch's record): **$17.98** of $30. Foreman $3.25 (18%), Drivers $5.59 (31%),
  workers $9.14 (51%). By CR: CR-101 delete-item $1.51, CR-102 edit-item $2.65, CR-103
  status-filter $2.90, CR-104 json-api $3.08, CR-105 stats-page $2.88.
- Outside the budget: Chief of Staff (the operator) $1.22 steering, $0.14 grill and
  specifications; whole session $1.82. Compaction calls are not counted.
- Agents: 47 under the Foreman (5 CR Drivers, 1 stack driver, 18 verifiers, 11 inspectors, 7
  coders, 4 conflict resolvers, 1 retro critic).
- Audit: 474/474 checks passed, exit 0.
- Judge: 6 pass, 0 fail, 0 not run
- `cost --explain` (before the close): Verifier $5.99, 18 agents, 261 calls; Drivers $5.59, 6
  agents; no timed call came after its cache expired.

## Cost scorecard

This run: real-foreman run 11 (2026-12-09), host t3code, mode stack, chantier 0.16.0 at commit `c0e035cd7d748c8a2b026d731871b159e1c5874a`, audit: 474/474 checks passed, exit 0.

Against: real-foreman run 8 (2026-12-03), host t3code, mode stack, chantier 0.15.1 at commit `58942c079f4e71e9ef8c12b47a5d51e4941a995f`, audit: 495/497 checks passed, exit 1, read from the closed batch's record, note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed.

Against: real-foreman run 10 (2026-12-04), host t3code, mode stack, chantier 0.15.1 at commit `9b5b85990d1c9d579dabc263af41a234157cf63b`, audit: 396/398 checks passed, exit 1.

### Figures

| figure | scope | this run | real-foreman run 8 | real-foreman run 10 |
| --- | --- | --- | --- | --- |
| agents | run | 48 | 52 (-4) | 40 (+8) |
| agents | foreman | 1 | 1 (0) | 1 (0) |
| agents | cr-driver | 5 | 5 (0) | 5 (0) |
| agents | stack-driver | 1 | 3 (-2) | 1 (0) |
| agents | retro-critic | 1 | 1 (0) | 1 (0) |
| agents | verifier | 18 | 17 (+1) | 16 (+2) |
| agents | inspector | 11 | 13 (-2) | 9 (+2) |
| agents | coder | 7 | 6 (+1) | 6 (+1) |
| agents | conflict-resolver | 4 | 6 (-2) | 1 (+3) |
| first-call tokens, lowest | run | 10746 | 11555 (-809) | 10778 (-32) |
| first-call tokens, lowest | foreman | 52239 | 52380 (-141) | 52517 (-278) |
| first-call tokens, lowest | cr-driver | 48086 | 51724 (-3638) | 51729 (-3643) |
| first-call tokens, lowest | stack-driver | 51488 | 48931 (+2557) | 51554 (-66) |
| first-call tokens, lowest | retro-critic | 10746 | 51599 (-40853) | 10778 (-32) |
| first-call tokens, lowest | verifier | 11957 | 12073 (-116) | 11999 (-42) |
| first-call tokens, lowest | inspector | 11414 | 11555 (-141) | 11468 (-54) |
| first-call tokens, lowest | coder | 12057 | 12150 (-93) | 12171 (-114) |
| first-call tokens, lowest | conflict-resolver | 12018 | 12206 (-188) | 12245 (-227) |
| first-call tokens, median | run | 12065.5 | 12306 (-240.5) | 12155.5 (-90) |
| first-call tokens, median | foreman | 52239 | 52380 (-141) | 52517 (-278) |
| first-call tokens, median | cr-driver | 51645 | 51732 (-87) | 51735 (-90) |
| first-call tokens, median | stack-driver | 51488 | 51578 (-90) | 51554 (-66) |
| first-call tokens, median | retro-critic | 10746 | 51599 (-40853) | 10778 (-32) |
| first-call tokens, median | verifier | 12043 | 12271 (-228) | 12084.5 (-41.5) |
| first-call tokens, median | inspector | 11496 | 11667 (-171) | 11578 (-82) |
| first-call tokens, median | coder | 12079 | 12382.5 (-303.5) | 12245.5 (-166.5) |
| first-call tokens, median | conflict-resolver | 12095 | 12291.5 (-196.5) | 12245 (-150) |
| first-call tokens, highest | run | 52239 | 52380 (-141) | 52517 (-278) |
| first-call tokens, highest | foreman | 52239 | 52380 (-141) | 52517 (-278) |
| first-call tokens, highest | cr-driver | 51656 | 51751 (-95) | 51748 (-92) |
| first-call tokens, highest | stack-driver | 51488 | 51612 (-124) | 51554 (-66) |
| first-call tokens, highest | retro-critic | 10746 | 51599 (-40853) | 10778 (-32) |
| first-call tokens, highest | verifier | 12304 | 52062 (-39758) | 12400 (-96) |
| first-call tokens, highest | inspector | 11595 | 51983 (-40388) | 11684 (-89) |
| first-call tokens, highest | coder | 12261 | 52045 (-39784) | 12275 (-14) |
| first-call tokens, highest | conflict-resolver | 12100 | 12382 (-282) | 12245 (-145) |
| effort (agents by value) | run | high 40, medium 8 | high 52 | high 32, medium 8 |
| effort (agents by value) | foreman | medium 1 | high 1 | medium 1 |
| effort (agents by value) | cr-driver | medium 5 | high 5 | medium 5 |
| effort (agents by value) | stack-driver | medium 1 | high 3 | medium 1 |
| effort (agents by value) | retro-critic | medium 1 | high 1 | medium 1 |
| effort (agents by value) | verifier | high 18 | high 17 | high 16 |
| effort (agents by value) | inspector | high 11 | high 13 | high 9 |
| effort (agents by value) | coder | high 7 | high 6 | high 6 |
| effort (agents by value) | conflict-resolver | high 4 | high 6 | high 1 |
| characters read, cards | run | 120024 | 412641 (-292617) | 364816 (-244792) |
| characters read, cards | foreman | 0 | 27506 (-27506) | 0 (0) |
| characters read, cards | cr-driver | 32291 | 76482 (-44191) | 62650 (-30359) |
| characters read, cards | stack-driver | 0 | 31451 (-31451) | 0 (0) |
| characters read, cards | retro-critic | 10535 | 32276 (-21741) | 0 (+10535) |
| characters read, cards | verifier | 18508 | 118171 (-99663) | 174342 (-155834) |
| characters read, cards | inspector | 58690 | 126755 (-68065) | 127824 (-69134) |
| characters read, cards | coder | 0 | 0 (0) | 0 (0) |
| characters read, cards | conflict-resolver | 0 | 0 (0) | 0 (0) |
| characters read, briefs | run | 371375 | 528503 (-157128) | 362854 (+8521) |
| characters read, briefs | foreman | 12557 | 36887 (-24330) | 14683 (-2126) |
| characters read, briefs | cr-driver | 73886 | 125106 (-51220) | 91609 (-17723) |
| characters read, briefs | stack-driver | 8887 | 45998 (-37111) | 27089 (-18202) |
| characters read, briefs | retro-critic | 5377 | 26175 (-20798) | 6627 (-1250) |
| characters read, briefs | verifier | 152309 | 148292 (+4017) | 132251 (+20058) |
| characters read, briefs | inspector | 61116 | 77071 (-15955) | 53337 (+7779) |
| characters read, briefs | coder | 35644 | 31920 (+3724) | 31073 (+4571) |
| characters read, briefs | conflict-resolver | 21599 | 37054 (-15455) | 6185 (+15414) |
| characters read, help text | run | 467922 | 641581 (-173659) | 428629 (+39293) |
| characters read, help text | foreman | 38043 | 74469 (-36426) | 51701 (-13658) |
| characters read, help text | cr-driver | 218745 | 224509 (-5764) | 200412 (+18333) |
| characters read, help text | stack-driver | 37827 | 125451 (-87624) | 39854 (-2027) |
| characters read, help text | retro-critic | 30177 | 0 (+30177) | 0 (+30177) |
| characters read, help text | verifier | 119079 | 162209 (-43130) | 82105 (+36974) |
| characters read, help text | inspector | 24051 | 35719 (-11668) | 54557 (-30506) |
| characters read, help text | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help text | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| characters read, help and cards | run | 587946 | 1054222 (-466276) | 793445 (-205499) |
| characters read, help and cards | foreman | 38043 | 101975 (-63932) | 51701 (-13658) |
| characters read, help and cards | cr-driver | 251036 | 300991 (-49955) | 263062 (-12026) |
| characters read, help and cards | stack-driver | 37827 | 156902 (-119075) | 39854 (-2027) |
| characters read, help and cards | retro-critic | 40712 | 32276 (+8436) | 0 (+40712) |
| characters read, help and cards | verifier | 137587 | 280380 (-142793) | 256447 (-118860) |
| characters read, help and cards | inspector | 82741 | 162474 (-79733) | 182381 (-99640) |
| characters read, help and cards | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help and cards | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| help requests (topics and --help) | run | 89 | 311 (-222) | 87 (+2) |
| help requests (topics and --help) | foreman | 11 | 42 (-31) | 15 (-4) |
| help requests (topics and --help) | cr-driver | 33 | 84 (-51) | 20 (+13) |
| help requests (topics and --help) | stack-driver | 5 | 64 (-59) | 13 (-8) |
| help requests (topics and --help) | retro-critic | 3 | 0 (+3) | 0 (+3) |
| help requests (topics and --help) | verifier | 23 | 79 (-56) | 25 (-2) |
| help requests (topics and --help) | inspector | 14 | 30 (-16) | 14 (0) |
| help requests (topics and --help) | coder | 0 | 2 (-2) | 0 (0) |
| help requests (topics and --help) | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `help <topic>` calls | run | 84 | 265 (-181) | 74 (+10) |
| `help <topic>` calls | foreman | 8 | 29 (-21) | 9 (-1) |
| `help <topic>` calls | cr-driver | 33 | 78 (-45) | 19 (+14) |
| `help <topic>` calls | stack-driver | 4 | 44 (-40) | 9 (-5) |
| `help <topic>` calls | retro-critic | 2 | 0 (+2) | 0 (+2) |
| `help <topic>` calls | verifier | 23 | 72 (-49) | 23 (0) |
| `help <topic>` calls | inspector | 14 | 30 (-16) | 14 (0) |
| `help <topic>` calls | coder | 0 | 2 (-2) | 0 (0) |
| `help <topic>` calls | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `--help` calls | run | 5 | 46 (-41) | 13 (-8) |
| `--help` calls | foreman | 3 | 13 (-10) | 6 (-3) |
| `--help` calls | cr-driver | 0 | 6 (-6) | 1 (-1) |
| `--help` calls | stack-driver | 1 | 20 (-19) | 4 (-3) |
| `--help` calls | retro-critic | 1 | 0 (+1) | 0 (+1) |
| `--help` calls | verifier | 0 | 7 (-7) | 2 (-2) |
| `--help` calls | inspector | 0 | 0 (0) | 0 (0) |
| `--help` calls | coder | 0 | 0 (0) | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) | 0 (0) |
| chantier commands | run | 513 | 923 (-410) | 547 (-34) |
| chantier commands | foreman | 119 | 188 (-69) | 128 (-9) |
| chantier commands | cr-driver | 265 | 387 (-122) | 203 (+62) |
| chantier commands | stack-driver | 14 | 156 (-142) | 102 (-88) |
| chantier commands | retro-critic | 4 | 1 (+3) | 0 (+4) |
| chantier commands | verifier | 84 | 135 (-51) | 84 (0) |
| chantier commands | inspector | 24 | 41 (-17) | 25 (-1) |
| chantier commands | coder | 2 | 5 (-3) | 5 (-3) |
| chantier commands | conflict-resolver | 1 | 10 (-9) | 0 (+1) |
| chantier commands, highest agent | run | 119 | 188 (-69) | 128 (-9) |
| chantier commands, highest agent | foreman | 119 | 188 (-69) | 128 (-9) |
| chantier commands, highest agent | cr-driver | 64 | 138 (-74) | 78 (-14) |
| chantier commands, highest agent | stack-driver | 14 | 62 (-48) | 102 (-88) |
| chantier commands, highest agent | retro-critic | 4 | 1 (+3) | 0 (+4) |
| chantier commands, highest agent | verifier | 6 | 13 (-7) | 8 (-2) |
| chantier commands, highest agent | inspector | 3 | 6 (-3) | 7 (-4) |
| chantier commands, highest agent | coder | 1 | 2 (-1) | 1 (0) |
| chantier commands, highest agent | conflict-resolver | 1 | 2 (-1) | 0 (+1) |
| shell calls | run | 736 | 1140 (-404) | 810 (-74) |
| shell calls | foreman | 49 | 81 (-32) | 55 (-6) |
| shell calls | cr-driver | 185 | 307 (-122) | 159 (+26) |
| shell calls | stack-driver | 6 | 176 (-170) | 49 (-43) |
| shell calls | retro-critic | 22 | 12 (+10) | 3 (+19) |
| shell calls | verifier | 309 | 322 (-13) | 360 (-51) |
| shell calls | inspector | 105 | 134 (-29) | 139 (-34) |
| shell calls | coder | 36 | 38 (-2) | 39 (-3) |
| shell calls | conflict-resolver | 24 | 70 (-46) | 6 (+18) |
| usage errors | run | 10 | 50 (-40) | 2 (+8) |
| usage errors | foreman | 2 | 2 (0) | 2 (0) |
| usage errors | cr-driver | 7 | 7 (0) | 0 (+7) |
| usage errors | stack-driver | 0 | 7 (-7) | 0 (0) |
| usage errors | retro-critic | 0 | 0 (0) | 0 (0) |
| usage errors | verifier | 1 | 16 (-15) | 0 (+1) |
| usage errors | inspector | 0 | 12 (-12) | 0 (0) |
| usage errors | coder | 0 | 1 (-1) | 0 (0) |
| usage errors | conflict-resolver | 0 | 5 (-5) | 0 (0) |
| refusals | run | 8 | 19 (-11) | 12 (-4) |
| refusals | foreman | 2 | 0 (+2) | 4 (-2) |
| refusals | cr-driver | 2 | 7 (-5) | 3 (-1) |
| refusals | stack-driver | 1 | 11 (-10) | 2 (-1) |
| refusals | retro-critic | 0 | 0 (0) | 0 (0) |
| refusals | verifier | 0 | 0 (0) | 1 (-1) |
| refusals | inspector | 3 | 1 (+2) | 2 (+1) |
| refusals | coder | 0 | 0 (0) | 0 (0) |
| refusals | conflict-resolver | 0 | 0 (0) | 0 (0) |
| model calls | run | 778 | 1064 (-286) | 759 (+19) |
| model calls | foreman | 79 | 113 (-34) | 75 (+4) |
| model calls | cr-driver | 234 | 303 (-69) | 195 (+39) |
| model calls | stack-driver | 8 | 118 (-110) | 57 (-49) |
| model calls | retro-critic | 20 | 10 (+10) | 5 (+15) |
| model calls | verifier | 261 | 286 (-25) | 280 (-19) |
| model calls | inspector | 74 | 95 (-21) | 80 (-6) |
| model calls | coder | 63 | 60 (+3) | 59 (+4) |
| model calls | conflict-resolver | 39 | 79 (-40) | 8 (+31) |
| model calls, highest agent | run | 79 | 113 (-34) | 75 (+4) |
| model calls, highest agent | foreman | 79 | 113 (-34) | 75 (+4) |
| model calls, highest agent | cr-driver | 60 | 94 (-34) | 74 (-14) |
| model calls, highest agent | stack-driver | 8 | 48 (-40) | 57 (-49) |
| model calls, highest agent | retro-critic | 20 | 10 (+10) | 5 (+15) |
| model calls, highest agent | verifier | 29 | 28 (+1) | 38 (-9) |
| model calls, highest agent | inspector | 9 | 12 (-3) | 19 (-10) |
| model calls, highest agent | coder | 10 | 11 (-1) | 11 (-1) |
| model calls, highest agent | conflict-resolver | 11 | 15 (-4) | 8 (+3) |
| dollars | run | 17.98 | 30.04 (-12.06) | 18.79 (-0.81) |
| dollars | foreman | 1.91 | 3.84 (-1.92) | 2 (-0.09) |
| dollars | cr-driver | 5.3 | 8.69 (-3.39) | 4.87 (+0.43) |
| dollars | stack-driver | 0.29 | 3.4 (-3.1) | 1.5 (-1.21) |
| dollars | retro-critic | 1.33 | 0.67 (+0.67) | 0.18 (+1.16) |
| dollars | verifier | 5.99 | 8.64 (-2.65) | 7.2 (-1.21) |
| dollars | inspector | 1.48 | 2.4 (-0.92) | 1.76 (-0.28) |
| dollars | coder | 1.08 | 1.28 (-0.2) | 1.13 (-0.05) |
| dollars | conflict-resolver | 0.59 | 1.13 (-0.54) | 0.15 (+0.44) |
| output tokens | run | 535710 | 914995 (-379285) | 596833 (-61123) |
| output tokens | foreman | 32589 | 75341 (-42752) | 36966 (-4377) |
| output tokens | cr-driver | 114524 | 213462 (-98938) | 99384 (+15140) |
| output tokens | stack-driver | 4775 | 77279 (-72504) | 32345 (-27570) |
| output tokens | retro-critic | 9278 | 14038 (-4760) | 2889 (+6389) |
| output tokens | verifier | 247022 | 358811 (-111789) | 298433 (-51411) |
| output tokens | inspector | 57397 | 82404 (-25007) | 66393 (-8996) |
| output tokens | coder | 47423 | 53481 (-6058) | 54730 (-7307) |
| output tokens | conflict-resolver | 22702 | 40179 (-17477) | 5693 (+17009) |
| cache-read tokens | run | 49206827 | 92455586 (-43248759) | 55892840 (-6686013) |
| cache-read tokens | foreman | 9907404 | 17884387 (-7976983) | 9979725 (-72321) |
| cache-read tokens | cr-driver | 22560755 | 38106360 (-15545605) | 20352237 (+2208518) |
| cache-read tokens | stack-driver | 514748 | 12018347 (-11503599) | 6659315 (-6144567) |
| cache-read tokens | retro-critic | 883316 | 928552 (-45236) | 59584 (+823732) |
| cache-read tokens | verifier | 11472831 | 16522225 (-5049394) | 14936909 (-3464078) |
| cache-read tokens | inspector | 1481577 | 2673176 (-1191599) | 2218236 (-736659) |
| cache-read tokens | coder | 1409440 | 1903993 (-494553) | 1487341 (-77901) |
| cache-read tokens | conflict-resolver | 976756 | 2418546 (-1441790) | 199493 (+777263) |
| workers started as threads | run | 0 | 5 (-5) | 0 (0) |
| workers started as threads | foreman | 0 | 0 (0) | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | retro-critic | 0 | 1 (-1) | 0 (0) |
| workers started as threads | verifier | 0 | 2 (-2) | 0 (0) |
| workers started as threads | inspector | 0 | 1 (-1) | 0 (0) |
| workers started as threads | coder | 0 | 1 (-1) | 0 (0) |
| workers started as threads | conflict-resolver | 0 | 0 (0) | 0 (0) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 8 | real-foreman run 10 |
| --- | --- | --- | --- | --- |
| CR-101 | calls | 76 | 101 (-25) | 222 (-146) |
| CR-101 | usd | 1.67 | 3.43 (-1.76) | 5.39 (-3.72) |
| CR-102 | calls | 168 | 304 (-136) | 77 (+91) |
| CR-102 | usd | 3.58 | 8.33 (-4.75) | 1.81 (+1.77) |
| CR-103 | calls | 127 | 93 (+34) | 123 (+4) |
| CR-103 | usd | 2.9 | 2.32 (+0.58) | 3.06 (-0.16) |
| CR-104 | calls | 165 | 136 (+29) | 112 (+53) |
| CR-104 | usd | 3.41 | 3.34 (+0.07) | 2.81 (+0.6) |
| CR-105 | calls | 135 | 189 (-54) | 88 (+47) |
| CR-105 | usd | 2.88 | 4.72 (-1.84) | 2.03 (+0.85) |
| batch | calls | 107 | 241 (-134) | 137 (-30) |
| batch | usd | 3.54 | 7.9 (-4.36) | 3.68 (-0.14) |

### Help calls by topic

| topic | this run | real-foreman run 8 | real-foreman run 10 |
| --- | --- | --- | --- |
| verifier-description | 18 | 26 (-8) | 17 (+1) |
| pr-images | 17 | 1 (+16) | 5 (+12) |
| worker-shell | 16 | 0 (+16) | 20 (-4) |
| inspector-audit | 11 | 26 (-15) | 9 (+2) |
| verifier-delta-matrix | 10 | 4 (+6) | 5 (+5) |
| verifier-before-after | 9 | 10 (-1) | 8 (+1) |
| ci | 7 | 7 (0) | 8 (-1) |
| closing | 7 | 5 (+2) | 7 (0) |
| cr-rounds | 6 | 10 (-4) | 5 (+1) |
| cr-ship | 6 | 6 (0) | 7 (-1) |
| conflicts | 5 | 7 (-2) | 3 (+2) |
| cr-workers | 5 | 10 (-5) | 5 (0) |
| pr-extras | 5 | 15 (-10) | 1 (+4) |
| steering-messages | 5 | 6 (-1) | 1 (+4) |
| cr-handback | 4 | 5 (-1) | 5 (-1) |
| session-shell | 3 | 35 (-32) | 7 (-4) |
| stack-merge | 3 | 2 (+1) | 1 (+2) |
| main-checkout | 2 | 1 (+1) | 1 (+1) |
| pr-template | 2 | 0 (+2) | 2 (0) |
| retake | 2 | 3 (-1) | 2 (0) |
| stack-restack | 2 | 6 (-4) | 3 (-1) |
| verifier-scratch | 2 | 0 (+2) | 1 (+1) |
| agents-set | 1 | 0 (+1) | 0 (+1) |
| ask-lines | 1 | 1 (0) | 1 (0) |
| brief | 1 | 0 (+1) | 0 (+1) |
| end-turn-background | 1 | 0 (+1) | 0 (+1) |
| gate | 1 | 0 (+1) | 0 (+1) |
| handback-other | 1 | 0 (+1) | 0 (+1) |
| host | 1 | 0 (+1) | 1 (0) |
| lease | 1 | 4 (-3) | 3 (-2) |
| merge | 1 | 1 (0) | 0 (+1) |
| order-done | 1 | 0 (+1) | 0 (+1) |
| pr-body | 1 | 0 (+1) | 0 (+1) |
| restart | 1 | 2 (-1) | 1 (0) |
| retro | 1 | 3 (-2) | 1 (0) |
| stack | 1 | 6 (-5) | 2 (-1) |
| stack-hold | 1 | 0 (+1) | 1 (0) |
| stack-joins | 1 | 5 (-4) | 2 (-1) |
| stack-make | 1 | 6 (-5) | 2 (-1) |
| take-back | 1 | 0 (+1) | 1 (0) |
| wake-status | 1 | 1 (0) | 0 (+1) |
| wakes-forge | 1 | 1 (0) | 0 (+1) |
| verifier-review-box | 0 | 11 (-11) | 0 (0) |
| other | 0 | 9 (-9) | 0 (0) |
| (none) | 0 | 5 (-5) | 2 (-2) |
| stack-asks | 0 | 2 (-2) | 1 (-1) |
| stack-changes | 0 | 2 (-2) | 0 (0) |
| stack-checks | 0 | 2 (-2) | 1 (-1) |
| stack-grows | 0 | 2 (-2) | 0 (0) |
| trouble-worker | 0 | 2 (-2) | 0 (0) |
| batch-close | 0 | 1 (-1) | 0 (0) |
| ci-no-check | 0 | 1 (-1) | 0 (0) |
| cleanup | 0 | 1 (-1) | 0 (0) |
| cr-review-step | 0 | 1 (-1) | 1 (-1) |
| handback-gate-draft | 0 | 1 (-1) | 1 (-1) |
| local-gate | 0 | 1 (-1) | 0 (0) |
| merge-github | 0 | 1 (-1) | 0 (0) |
| merge-stack-ready | 0 | 1 (-1) | 0 (0) |
| refused-push | 0 | 1 (-1) | 2 (-2) |
| restack | 0 | 1 (-1) | 1 (-1) |
| retro-critic | 0 | 1 (-1) | 0 (0) |
| retro-critic-write | 0 | 1 (-1) | 0 (0) |
| stack-ends | 0 | 1 (-1) | 0 (0) |
| stack-gate | 0 | 1 (-1) | 2 (-2) |
| stack-outside | 0 | 1 (-1) | 1 (-1) |
| stack-takes | 0 | 1 (-1) | 0 (0) |
| trouble-gate | 0 | 1 (-1) | 1 (-1) |
| concepts | 0 | 0 (0) | 1 (-1) |
| heartbeat | 0 | 0 (0) | 1 (-1) |
| long-gate | 0 | 0 (0) | 1 (-1) |
| retake-stack | 0 | 0 (0) | 1 (-1) |
| ship | 0 | 0 (0) | 1 (-1) |
| stack-record | 0 | 0 (0) | 1 (-1) |
| take | 0 | 0 (0) | 1 (-1) |
| verdict | 0 | 0 (0) | 1 (-1) |
| watcher | 0 | 0 (0) | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 8 | real-foreman run 10 |
| --- | --- | --- | --- |
| chantier: error: unrecognized arguments: <v> | 3 | 0 (+3) | 0 (+3) |
| chantier: error: unrecognized arguments: <v>...  | 3 | 0 (+3) | 0 (+3) |
| chantier brief: error: argument --offered: expected one argument | 2 | 0 (+2) | 0 (+2) |
| chantier seat: error: argument action: invalid choice: <v> (choose from <v>, <v>, <v>) | 1 | 0 (+1) | 0 (+1) |
| chantier: error: unrecognized arguments: --epoch <v> | 1 | 0 (+1) | 2 (-1) |
| chantier: error: unrecognized arguments: --batch <v> | 0 | 49 (-49) | 0 (0) |
| chantier: error: argument <command>: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>,  | 0 | 1 (-1) | 0 (0) |

### Refusals

| message | this run | real-foreman run 8 | real-foreman run 10 |
| --- | --- | --- | --- |
| no topic pr-template (did you mean pr-images?); nothing printed; help lists them all | 2 | 0 (+2) | 1 (+1) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 1 | 3 (-2) | 0 (+1) |
| no topic agents-set; nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| no topic end-turn-background; nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| no topic order-done (did you mean order-drop or order-verbs or orders?); nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| no topic pr-body; nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| role <v>: none of its models is available: claude-sonnet-5-5, gemini-4-carbon, gpt-6.<n>-sol; add one under hosts.t3code.roles.coder.model, or set model: inheri | 1 | 0 (+1) | 0 (+1) |
| CR-<n>: branch not based on CR-<n>'s head <sha>: rebase onto <path>, push, ship again; nothing recorded | 0 | 3 (-3) | 1 (-1) |
| unknown CR stack in batch batch-<n> | 0 | 3 (-3) | 0 (0) |
| claim lost: CR-<n> was taken again (lease <n>) at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 0 (0) |
| claim lost: CR-<n>'s lease <n> ended at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 2 (-2) |
| could not apply <sha>... | 0 | 2 (-2) | 0 (0) |
| next --lease <n> needs the CR: next <cr> --lease <n> | 0 | 2 (-2) | 0 (0) |
| msg CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 0 | 1 (-1) | 0 (0) |
| no topic restack; did you mean help stack or help retake or help retake-stack?; help lists them all | 0 | 1 (-1) | 0 (0) |
| cannot pause batch-<n>: live -, queued -, not merged -, orders pending - (the Foreman ends each with `order done <O-k> --epoch <n>`), stack driver thread:delega | 0 | 0 (0) | 1 (-1) |
| help takes topics or --for, not both | 0 | 0 (0) | 1 (-1) |
| judge stack: stack is not in batch-<n>; `status` shows the batch | 0 | 0 (0) | 1 (-1) |
| msg: text is at most <n> characters (got <n>): shorten it | 0 | 0 (0) | 1 (-1) |
| no topic heartbeat (did you mean host-heartbeat?); nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topic host; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topic verdict; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topics pr-template (did you mean pr-images?), concepts (did you mean conflicts?); nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | a0cafca5-46ec-41e4-bc71-e04adea287f0 | assistant record, top level | 51644 | 27 | 34 | 8 | 4 | 0 |
| cr-driver | CR-102 | 3ea4d29b-546e-4dc2-b93d-3fce38eae149 | assistant record, top level | 51645 | 60 | 61 | 10 | 9 | 2 |
| cr-driver | CR-103 | 3a90d405-de6d-4823-8a27-0c094cedec3e | assistant record, top level | 51649 | 46 | 51 | 7 | 8 | 0 |
| cr-driver | CR-104 | 5747ebe2-7237-4944-b9ce-d10059e81341 | assistant record, top level | 48086 | 47 | 64 | 14 | 11 | 0 |
| stack-driver | batch | 4086298e-c652-4fb3-87cd-822ca395a6c2 | assistant record, top level | 51488 | 8 | 14 | 0 | 0 | 0 |
| cr-driver | CR-105 | bb984f7f-c304-44b1-986a-299a84520d66 | assistant record, top level | 51656 | 54 | 55 | 11 | 8 | 0 |

### Quality and time

| figure | this run | real-foreman run 8 | real-foreman run 10 |
| --- | --- | --- | --- |
| audit | 474/474 checks passed, exit 0 | 495/497 checks passed, exit 1 | 396/398 checks passed, exit 1 |
| audit checks failed | 0 | 2 (-2) | 2 (-2) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) | 0 (0) |
| rounds per CR | CR-101 1, CR-102 1, CR-103 1, CR-104 2, CR-105 2 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | CR-101 2, CR-102 1, CR-103 1, CR-104 1, CR-105 1 |
| inspector passes per CR | CR-101 1, CR-102 2, CR-103 2, CR-104 3, CR-105 3 | CR-101 1, CR-104 2, CR-103 2, CR-105 3, CR-102 5 | CR-101 3, CR-102 1, CR-103 2, CR-104 2, CR-105 1 |
| verifier passes per CR | CR-101 2, CR-102 5, CR-103 4, CR-104 4, CR-105 3 | CR-101 2, CR-104 2, CR-103 2, CR-105 5, CR-102 6 | CR-101 4, CR-102 2, CR-103 4, CR-104 4, CR-105 2 |
| NOT VERIFIED verdicts | 7 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 0 (+7) |
| wall-clock minutes, first to last event | 38 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 34.2 (+3.8) |

### Targets

- `missed` help-requests (help-cut): help_requests 89; target: help requests (topics and --help) < 60 for the run
- `missed` usage-errors (help-cut): usage_errors 10; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `met` first-call-tokens (help-cut): foreman 52239 (baseline 52380), cr-driver 51656 (baseline 51751), stack-driver 51488 (baseline 51612), retro-critic 10746 (baseline 51599), verifier 12304 (baseline 52062), inspector 11595 (baseline 51983), coder 12261 (baseline 52045), conflict-resolver 12100 (baseline 12382); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: no role's highest first-call tokens above run 8's for that role
- `met` audit-judge (help-cut): audit_failed 0 (baseline 2), judge_fails 0 (baseline 0); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-commands (bookkeeping): chantier_commands_highest 64; target: chantier commands per CR Driver < 25 (the highest Driver)
- `missed` driver-calls (bookkeeping): calls_highest 60; target: model calls per CR Driver <= 45 (the highest Driver)
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 5; target: every CR Driver's records carry effort `medium`
- `met` worker-effort (effort): verifier high 18, inspector high 11, coder high 7, conflict-resolver high 4; target: every worker's records carry its host's default effort (Claude `medium`, T3 Code `high`)
- `missed` driver-first-call (light-start): first_call_highest 51656; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder

## For maintainers

chantier 0.16.0, commit `c0e035cd7d748c8a2b026d731871b159e1c5874a`, the same at setup and at the
audit. Baselines: run 8 (fixed reference) and run 10 (the previous batch's closing file). No audit
check failed.

## Host rows

T3 Code, Windows, Claude provider. One line per row the run exercised.

- `start-foreman`: done as the row says (`t3_thread_launch` with title, message, `root` workspace,
  model and effort; `threadId` and link kept). Its two branches for a missing model or effort
  option did not come up. **Turns `proved`** (it was `proved` until its text changed).
- `agent-ids`: done as the row says: every worker ran as `chantier:<role>`, every Driver through
  `delegate_task`. **Turns `proved`**.
- `own-session-id`, `set-own-title`, `session-link`, `message-session`, `message-chief`,
  `start-driver`, `driver-hand-back`, `model-ran-on`, `preflight-p2`, `run-watcher`, `heartbeat`,
  `workspace-trust`: used as the rows say (T3 Code asked nothing about trust); already `proved`.
- `start-retro-critic`, `load-skill`: not done as written (finding 6). Stay `untested`.
- `models`: `brief` took `--offered` and `--provider`; the first tries used short names and were
  refused (finding 5). Stays `untested`.
- `effort-at-start`: Drivers started with `medium` and workers with `high`. The branch for a
  provider with no `effort` option did not come up. Stays `untested`.
- `model-at-start`: whether each start named its model as the row says was not read. Stays
  `untested`.
- `stop-own-background-task`: the Foreman and the operator stopped their watchers with `TaskStop`;
  the Verifier's and the Drivers' part was not read. Stays `untested`.
- `run-board`: the watcher started the board; the row's `serve` command was not run. Stays
  `untested`.
- `allow-rules`: preflight P10 did not run and the five merges ran with no prompt in full-access
  mode, which proves nothing about the rule. Stays `untested`.

## Claims

Claims file: [`claims-v0.17.0.md`](claims-v0.17.0.md), written for the v0.17.0 release with this
run as its only run.
