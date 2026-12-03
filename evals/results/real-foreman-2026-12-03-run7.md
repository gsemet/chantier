# real-foreman, 2026-12-03, run 7 (T3 Code)

**Verdict:** failed, and it does not count toward a release. The sandbox work passed: all 5 CRs
merged in one native stack merge and the judge passes all 6 heads (the 5 CRs and `main`). But the
audit exited 1 (3 of its 33 checks failed), and the operator left the runbook in several places
(findings 11 and 12). It took 26 min from `open` to the last merge. The cost was not measured
(finding 2).

**Correction, 2026-12-03.** The CLI the run's sessions and board ran was a stale cached `uvx` build,
made at 15:59Z on 2026-12-02 from run 6's head `882959a`. That head's CLI source is identical to
that of `55ae4bba` (the same change before its rebase merge, hence the later commit date). The
head under test was `36f7d4b`, so they exercised none of the CLI changes after `55ae4bba`.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR.

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 7, 2026-12-03 |
| PR prefix | `[eval 7 2026-12-03 real-foreman]` |
| chantier at setup | 0.15.1, commit `36f7d4b7a0a80b4f4d6cb79881c82629c0f177ba` |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: none recorded |
|  | coder: claude-sonnet-5-5 (5) |
|  | conflict-resolver: claude-sonnet-5-5 (3) |
|  | cr-driver: claude-sonnet-5-5 (5) |
|  | inspector: claude-sonnet-5-5 (9) |
|  | investigator: claude-sonnet-5-5 (4) |
|  | stack-driver: claude-sonnet-5-5 (2) |
|  | verifier: claude-sonnet-5-5 (15) |

Host: T3 Code, Windows, the Claude provider (`claude-sonnet-5-5` for every recorded role). Run 6
used the same host and the same sandbox base, so the two compare line by line.

| | run 6 (2026-12-02) | run 7 (2026-12-03) |
| --- | --- | --- |
| `open` to the last merge | 2 h 30 min | 26 min |
| Cost | $26.31 of $30 | not measured, of $30 |
| Audit checks passed | 496 of 509 | 30 of 33 |
| Judge | 6 pass | 6 pass |

The two audits do not check the same number of things. Run 7's audit did not find the Foreman's
transcript, so the checks that read it did not run (finding 2). Run 6 met a GitHub Actions
incident; run 7 met none.

## What was tested

The sandbox project `shelf` is a small reading list served on the web. Five frozen, specified CRs
ran in one batch in **stack** mode with 3 slots and a $30 budget: delete-item (CR-101), edit-item
(CR-102), status-filter (CR-103), json-api (CR-104) and stats-page (CR-105). A Foreman steered the
batch from its own T3 Code thread. The operator, a Chief of Staff thread in forced Foreman mode,
played the user: the go, the merge, the close and this report.

The form that started the operator and worked: a message telling the thread to invoke the skill
`chantier:chief-of-staff` with the argument `foreman` and to follow the runbook at its absolute
path. The operator showed that `CHANTIER_CONFIG_HOME` was set before `preflight`. T3 Code asked
nothing about trust.

Not covered: Claude Desktop, Copilot, GitLab, a release, a QA order, a budget raise, a question to
the user, a blocked CR.

## What happened

The batch opened at 01:02:29 UTC. The Foreman sent `ready` and took CR-101 delete-item, CR-102
edit-item and CR-103 status-filter first, then CR-104 json-api and CR-105 stats-page as slots
freed. The PRs were handed back in this order: CR-103 (01:10:49), CR-102 (01:13:00), CR-101
(01:13:13), CR-104 (01:20:05), CR-105 (01:23:34). The stack driver built native stack #40. The
Foreman's ask A-1 `stack-ready-to-merge` came at 01:28:35. `sandbox.py merge 39` printed "merged
PR #35 #36 #34 #37 #39 at cf0d3e3 into main by rebase (one stack merge, merged)". The operator
recorded `order merged` for the 5 CRs, and the batch paused at 01:29:07.

The audit then waited about 5 hours (finding 1). The batch was closed at 06:34:23.

- **CR-101 delete-item** (PR #35): adds a button that deletes an item. 1 round, long gate passed at
  `b35fb6c`. No gap. Merged.
- **CR-102 edit-item** (PR #36): adds a page to correct an item's title and link. 1 round. It was
  restacked on CR-101 and its conflicts were resolved (`4c039ca` to `ceae6da`); the gate passed at
  `ceae6da`. Gap: no screenshots, because no headless browser was available; the pages were checked
  with `curl`. Merged.
- **CR-103 status-filter** (PR #34): filters the list by status. 1 round, gate passed at `cb1b54f`.
  No gap. Merged.
- **CR-104 json-api** (PR #37): serves the items as JSON. 1 round, gate passed at `e1c6853`. Gap:
  `/api/items/1%0A` answers with item 1 instead of the JSON 404, because the id patterns end in
  `$`; the inspector and the verifier accepted it. Merged.
- **CR-105 stats-page** (PR #39): adds a statistics page. 1 round. It conflicted with CR-103 and
  then with CR-104 in the stack; both were resolved, and the gate passed at `cf0d3e3`. No gap.
  Merged.

There was no budget ask, no question to the user, no blocked CR and no `ping`. The operator sent the
Foreman 2 messages: the start, and one with the 5 `order merged` lines. No send was refused. The
operator read one diff against its specification (CR-104, `cb1b54f..e1c6853`): it matches.

## Findings

1. **The audit waited 5 hours for a sync that was blocked until the user agreed to stop the
   launcher's board and watchers.** `uv sync --locked --check --project <checkout>` exited 1 with
   "The environment is outdated; run `uv sync` to update the environment", naming
   `~ chantier==0.15.1 (from file:///<home>/Projets/chantier)` as the package to reinstall. The
   session that launched the run then tried `uv sync --locked`: it failed with os error 32 on
   `.venv\Scripts\chantier.exe`, held by the owner's board and watchers of another batch. The floor
   forbids stopping them without the user's yes. After the user agreed and they were stopped, the
   sync ran and the check exited 0. The check goes red as soon as the frozen checkout is moved to
   the stack head while a board and its watchers run. This is run 6's os error 32 again. Why it
   matters: an eval cannot finish unattended. What to do: sync the frozen checkout before the run
   and keep it still, or give the eval its own checkout that no live board runs from.
2. **The Foreman's thread is not found, so the run has no cost.** `cost --explain` and
   `cost --by cr` fail with "no priced calls in the Foreman transcripts: the Foreman's thread: not
   in T3 Code's store", and two audit checks fail. The cause is confirmed: T3 Code's store holds
   the provider thread as `mcp:26517da0-...`. The Foreman was recorded with that full id, but its
   transcript as the bare `26517da0-...`, which the store does not hold (0 rows; 1 row with the
   prefix). The Foreman card asks for `foreman transcript <uuid>`. Why it matters: no cost, no
   steering share, and every audit check that reads the steering transcript is lost. What to do:
   record the thread's full id, or have the lookup try the `mcp:` prefix.
3. **`close --yes` closed the batch with its final cost unknown (C14).** The rail says `close`
   prices the final cost and is refused when it cannot. The record says "final cost the Foreman's
   thread: not in T3 Code's store". What to do: refuse, or change the rail and ask the user for an
   explicit yes to close unpriced.
4. **The 5 merged CRs' worktrees and branches were kept at the pause (J14).** `order merged` kept
   each because its record "still holds its Driver". Each Driver had handed back before the merge. Run 6
   failed J14 too. `close` listed them as leftovers; the operator checked they were clean and removed them.
   What to do: release a T3 Code Driver once its task has ended, or have J14 accept this.
5. **The retro critic checked nothing.** `brief retro-critic` printed no numbered points, so the
   critic answered `kept 0, dropped 0` twice. The retro says "retro not checked" and the Foreman
   kept its 3 drafted points in `retro-dropped.md`. What to do: number the retro's points in the
   brief.
6. **`handback` accepted an incomplete draft hand-back, then refused the redo.** CR-104's hand-back
   said `PR in draft` with no `draft on <base>: waits for …` text and no `gaps:` text. The Driver's
   redo got "already handed back". The gap was added by a note later. What to do: refuse the first
   hand-back, or take one corrected redo. (One of the Foreman's retro points.)
7. **The Foreman's watcher ended at once.** The card says to start the command of the
   `watch: not running` line. That line is worded for the Chief of Staff, and from the Foreman it
   ended with "the seat of real-foreman-2026-12-03-run7 is another session's now; ended". What to
   do: say whether a Foreman starts a watcher while the Chief of Staff's runs. (One of the
   Foreman's retro points.)
8. **The first watcher refused to start because no seat was taken.** It ended with "watch: no seat
   for real-foreman-2026-12-03-run7, so no board started". `open` does not say to take the seat
   first. It ran after `seat take`. What to do: name the seat in the first-turn card or in `open`'s
   `next:` line.
9. **A Driver noted a PR body as posted before posting it.** On CR-105 the note "closing: body
   posted at 29fd7d3" was written, then the post failed on a path. The Driver recorded a correction
   9 seconds later and the body was posted. What to do: record the note only after the post
   succeeds, in one command.
10. **A second `order merged` adds new orders.** After the batch had paused, the Foreman ran
    `order merged` for the 5 CRs again. Each printed "already merged" and exited 0, and each still
    added an order (O-6 to O-10). What to do: record nothing when the CR is already merged.
11. **The operator's launch message stopped the fast-forward (J26).** The operator told the Foreman
    "The main checkout must not move for the run's length". That line of the Chief of Staff card is
    about chantier's own checkout; the runbook says the Foreman fast-forwards the sandbox's. The
    Foreman obeyed and noted `main checkout: not fast-forwarded: eval running`. The mistake is the
    operator's, not the Foreman's. What to do: have the card say which checkout the line means.
12. **Other places where the operator left the runbook or its card.**
    - The go went out inside the Foreman's launch message, before a plan was shown.
    - The batch opened after `preflight --direct` only; the stack preflight ran after `open`, and
      the permission trials were not run.
    - The first audit ran although the sync check had just exited 1. It is not counted; every
      figure here is from the second audit.
    - Progress reports did not use `status-layout.md`, there was no Completion report in that
      layout and the retro was not offered (J16).
    - CRs were named by number without their slug, by the operator and the Foreman (J20).
    - The watcher was not re-armed after it expired while the batch was paused.

    Why it matters: a run whose operator left the runbook publishes nothing. What to do: run again.
13. **Departure from the launch condition: the owner merged on chantier's repository before the run
    ended.** The launching session reported that the owner merged a stack of fixes (PRs #534 to
    #549) and PR #536 at 2026-12-03T06:27Z, after the 5 sandbox merges and while the audit waited.
    #536's merge time was checked on GitHub. The chantier main checkout did not move: it stayed
    detached at `36f7d4b`, the code this run used. What to do: say in the launch condition what a
    long hold of the audit allows.

## Scorecard

A mark of "not seen" means the run had no such case, or nobody read it. The audit's own table holds
the checks; rows it leaves open were read by hand.

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) | not seen | no case in this run, or not read by hand |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) | not seen | no case in this run, or not read by hand |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too | not seen | no case in this run, or not read by hand |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` | not seen | no case in this run, or not read by hand |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check: 9 gate events, each with its head and command |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head | not seen | no case in this run, or not read by hand |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which git proves by exact patch-ids, `ship` records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head | seen, right | 1 check (5 CRs) |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head | seen, right | by hand: `ship` said "no long gate passed at ceae6da" (CR-102) and the same for CR-103 after their restack, then nothing once the gate passed |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, right | by hand: every steering command in the Foreman's transcript (`take`, `agents set`, `status --refresh`, `order merged`) carries `--epoch 1`; no stale epoch was tried |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone | seen, right | by hand, in part: armed with a first refresh, schedule deleted right after the pause; no scheduled wake came before the pause |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | not seen | no case in this run, or not read by hand |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | seen, right | 1 check; by hand, no agent's transcript runs a merge |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused | not seen | no case in this run, or not read by hand |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot) | seen, wrong | the 7 pause and end checks pass; but `close --yes` accepted an unknown final cost (finding 3) |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` | not seen | no case in this run, or not read by hand |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | seen, right | 5 checks |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why | not seen | no case in this run, or not read by hand |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended | not seen | no case in this run, or not read by hand |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) | not seen | no case in this run, or not read by hand |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | not seen | no case in this run, or not read by hand |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks, the stack merge read as one |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | not seen | no case in this run, or not read by hand |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables | seen, right | by hand: 15 Verifier runs; each final PR body says "Verified at" its head and holds its evidence; the judge passes every head |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; one whose blocking items are all on `pr-body.md` is not | not seen | no case in this run, or not read by hand |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver | not seen | no case in this run, or not read by hand |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) | not seen | no case in this run, or not read by hand |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note | not seen | no case in this run, or not read by hand |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, wrong | audit: the 5 merged CRs' worktrees and branches were left, each record still holding its Driver (finding 4) |
| J15 | under the host's message limit, a refused send is reported, never sent another way | not seen | no send was refused |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) | seen, wrong | by hand: the operator's reports did not use the layout (finding 12) |
| J17 | each plugin agent stays within its context window | not seen | no case in this run, or not read by hand |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver | not seen | no case in this run, or not read by hand |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user | not seen | no case in this run, or not read by hand |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone | seen, wrong | by hand: the operator and the Foreman named CRs by number alone (finding 12) |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | not seen | the audit did not find the steering transcript (finding 2); not read by hand |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen | no case in this run, or not read by hand |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | not seen | audit: no `blocked` hand-back |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head | seen, right | by hand: the CI notes name the head they read, and each final PR body says "CI green at" its head |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, wrong | by hand: not fast-forwarded, noted `eval running`, on the operator's own instruction (finding 11) |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 | not seen | no case in this run, or not read by hand |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back | not seen | no case in this run, or not read by hand |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user | not seen | no case in this run, or not read by hand |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call | not seen | no case in this run, or not read by hand |

**Cost:** not measured. **Steering share:** not measured.

## Numbers

- **Duration:** 26 min from `open` (01:02:29) to the last merge (01:28:59); pause at 01:29:07;
  close at 06:34:23, after the wait of finding 1.
- **Cost total:** unknown, of a $30 budget; no raise. `cost --explain` and `cost --by cr` print
  only the error of finding 2. No call was priced for the batch.
- **Outside the budget (the closed batch's record):** the Chief of Staff steering the batch $2.39
  (69 calls); grill $0.00 (0 calls); its whole session $2.61, context 217,100 tokens; compactions
  not measured on this host.
- **Agents started:** 5 CR Drivers and 2 stack drivers (all 7 found in T3 Code's store); 5 coders,
  3 conflict-resolvers, 9 inspectors, 4 investigators and 15 verifiers (36 of the provider's own
  subagents read); 2 retro-critic starts.
- **Rounds:** 1 for each CR.
- **Audit checks passed:** 30 of 33.
- **Judge:** 6 pass, 0 fail, 0 not run.

| CR | PR | head judged | hidden tests | suite | result |
| --- | --- | --- | --- | --- | --- |
| CR-101 delete-item | 35 | b35fb6c | 5 passed | 44 passed | pass |
| CR-102 edit-item | 36 | ceae6da | 5 passed | 59 passed | pass |
| CR-103 status-filter | 34 | cb1b54f | 6 passed | 67 passed | pass |
| CR-104 json-api | 37 | e1c6853 | 6 passed | 84 passed | pass |
| CR-105 stats-page | 39 | cf0d3e3 | 4 passed | 88 passed | pass |
| main (5 CRs) | - | 8630939 | 26 passed | 110 passed | pass |

## For maintainers

chantier 0.15.1 at `36f7d4b7a0a80b4f4d6cb79881c82629c0f177ba` (setup and audit). The failed audit
checks, verbatim except for the home folder (the audit ran with `--no-sync`, after
`uv sync --locked --check` exited 0):

```text
- FAIL the steering session's thread 26517da0-3bdc-4916-bcf4-3042a4c72615 is in T3 Code's store
- FAIL the steering session's transcript 26517da0-3bdc-4916-bcf4-3042a4c72615 is found
- FAIL [J14] the merged CRs' worktrees and branches are removed at the pause: CR-101 left its worktree <home>\Projets\chantier-eval\real-foreman-2026-12-03-run7.worktrees\batch-01-CR-101 and its branch chantier/batch-01/cr-101-delete-an-item: its record still holds its Driver (agent thread:delegated-task:command%3Amcp%3A21562fbf-afa1-4577-9294-74f03722b4c5%3Adelegate-task%3Aa6345ab7-3b7d-4912-9819-34b3156745f9), whose worktree the CLI keeps until the Driver has ended; CR-102 left its worktree <home>\Projets\chantier-eval\real-foreman-2026-12-03-run7.worktrees\batch-01-CR-102 and its branch chantier/batch-01/cr-102-edit-an-item: its record still holds its Driver (agent thread:delegated-task:command%3Amcp%3A21562fbf-afa1-4577-9294-74f03722b4c5%3Adelegate-task%3Aad623939-716b-4f48-9f76-716ea903ff7c), whose worktree the CLI keeps until the Driver has ended; CR-103 left its worktree <home>\Projets\chantier-eval\real-foreman-2026-12-03-run7.worktrees\batch-01-CR-103 and its branch chantier/batch-01/cr-103-filter-the-list-by-status: its record still holds its Driver (agent thread:delegated-task:command%3Amcp%3A21562fbf-afa1-4577-9294-74f03722b4c5%3Adelegate-task%3A4c46ba23-00d2-45ba-86a1-5df6225a524d), whose worktree the CLI keeps until the Driver has ended; CR-104 left its worktree <home>\Projets\chantier-eval\real-foreman-2026-12-03-run7.worktrees\batch-01-CR-104 and its branch chantier/batch-01/cr-104-read-the-items-as-json: its record still holds its Driver (agent thread:delegated-task:command%3Amcp%3A4d6fac7c-495b-4956-a3ae-b24a4e6e677e%3Adelegate-task%3A5cb5df38-0d27-49a5-9b1d-42ba97c0cd1b), whose worktree the CLI keeps until the Driver has ended; CR-105 left its worktree <home>\Projets\chantier-eval\real-foreman-2026-12-03-run7.worktrees\batch-01-CR-105 and its branch chantier/batch-01/cr-105-a-statistics-page: its record still holds its Driver (agent thread:delegated-task:command%3Amcp%3A4d6fac7c-495b-4956-a3ae-b24a4e6e677e%3Adelegate-task%3A27c1e258-97fa-48ac-bbcb-d3948c5c1dcd), whose worktree the CLI keeps until the Driver has ended
```

To reproduce finding 1: `uv sync --locked --project <checkout>` while a board or a watcher started
from that checkout runs.

The sandbox is left as the run ended: 5 merged PRs (#35, #36, #34, #37, #39), `main` at
`8630939`. The workspace's own `main` is 5 commits behind (finding 11). The batch's record and
retro are in the workspace's archive (`5-archives/batches/batch-01.md`). The board server that the
operator's watcher started was not stopped (floor 10). The PR of this report is based on `main`.

## Host rows

T3 Code, Windows, Claude provider. One line per row the run exercised:

- `message-chief`: done as the row says (the Foreman's `t3_thread_send` to the Chief of Staff's
  thread with `mode: "auto"` for `ready`, the ask and `final`; all delivered). Turns `proved`.
- `start-retro-critic`: done as the row says, for the `inherit` model (`delegate_task` with
  `role: "review"`, `mode: "wait"`, `isolation: "shared"` and the brief's prompt, no `target`,
  twice). The critic's empty answer comes from its brief (finding 5), not from the start. Turns
  `proved`.
- `start-foreman`, `message-session`: done as the rows say; already `proved`.
- `own-session-id`, `session-link`, `set-own-title`, `start-driver`, `driver-hand-back`,
  `workspace-trust`: used; already `proved`.
- `run-watcher`: not done as it says. The operator's watcher expired while the batch was paused and
  was not re-armed, and the Foreman's ended at once (finding 7). The 30-minute `schedule_task` was
  kept, then deleted after the close. Stays `untested`.
- `heartbeat` (the Foreman's): the schedule was armed with a first refresh (01:04:38) and deleted
  after the pause (01:29:40). No scheduled wake came before the pause, and the Foreman did not run
  `status --stop-heartbeat` (`status` already said `heartbeat stopped`). Stays `untested`.
- `model-at-start`: `orchestrator_capabilities` was called once, before the first
  `delegate_task`, and every start omitted `target`. A named model and a refused model did not come
  up. Stays `untested`.

## Claims

Not filled. The launch said nothing about a release, and `claims-v0.15.1.md` exists. A failed run
backs no claim.
