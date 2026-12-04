# real-foreman, 2026-12-04, run 9 (T3 Code)

**Verdict:** failed, and it does not count toward a release. The sandbox work passed: all 5 CRs
merged and the judge passes all 6 heads (the 5 CRs and `main`). The batch cost $16.61 of its $30
budget, against $30.04 for run 8. But the audit exited 1, with 2 of its 445 checks failed (finding
2). By hand, most workers also ran at a lower reasoning effort than chantier asks for (finding 1),
so part of the saving is not intended.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver). "Effort" is how much a model is asked to reason.

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 9, 2026-12-04 |
| PR prefix | `[eval 9 2026-12-04 real-foreman]` |
| chantier at setup | 0.15.1, commit `0b555d93f7b8cd536174fad7f4821a46d0810190` |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: claude-sonnet-5-5 (1) |
|  | coder: claude-sonnet-5-5 (6) |
|  | conflict-resolver: claude-sonnet-5-5 (3) |
|  | cr-driver: claude-sonnet-5-5 (6) |
|  | inspector: claude-sonnet-5-5 (11) |
|  | retro-critic: claude-opus-5-5 (1) |
|  | stack-driver: claude-sonnet-5-5 (1) |
|  | verifier: claude-sonnet-5-5 (16) |

Host: T3 Code, Windows, the Claude provider. Commit `0b555d93` is the top of a stack of four
chantier PRs not yet merged into `main` when the run was made (help cut, effort per role, folded
Driver bookkeeping, Driver start). So this run measures `main` plus that stack. Run 8 used the same
host and the same sandbox base.

| | run 6 (2026-12-02) | run 8 (2026-12-03) | run 9 (2026-12-04) |
| --- | --- | --- | --- |
| `open` to the last merge | 2 h 30 min | 44 min | 22 min |
| Cost | $26.31 of $30 | $30.04 of $30 | $16.61 of $30 |
| Model calls | not recorded here | 1064 | 696 |
| Audit checks passed | 496 of 509 | 495 of 497 | 443 of 445 |
| Judge | 6 pass | 6 pass | 6 pass |

The audits do not check the same number of things. One run each is a small sample: the order the
CRs finish in changes how often they are rebased.

## What was tested

The sandbox project `shelf` is a small reading list served on the web. Five frozen, specified CRs
ran in one batch in **stack** mode with 3 slots and a $30 budget: delete-item (CR-101), edit-item
(CR-102), status-filter (CR-103), json-api (CR-104) and stats-page (CR-105). A Foreman steered the
batch from its own T3 Code thread. The operator, a Chief of Staff thread in forced Foreman mode,
played the user: the go, the merges, one answer to a refused push, the close and this report.

The form that started the operator and worked: a message telling the thread to invoke the skill
`chantier:chief-of-staff` with the argument `foreman` and to follow the runbook at its absolute
path. The operator showed that `CHANTIER_CONFIG_HOME` was set before `preflight`, showed the plan
before `open`, ran the preflight's trials and took the seat. T3 Code asked nothing about trust. The
threads ran in full-access mode, so the workspace's allow rules were not put to the test.

Not covered: Claude Desktop, Copilot, GitLab, a release, a QA order, a budget raise or a budget
refusal, a red CI, a refused force push, a stuck CR.

## What happened

The batch opened at 03:33:02 UTC. The stack was merged in two goes, each on the Foreman's
`stack-ready-to-merge` ask:

| Merge | Ask | PRs | At | Head merged |
| --- | --- | --- | --- | --- |
| 03:46 | A-2 | 48 (CR-101) and 49 (CR-103) | one stack merge | `1a3d662` |
| 03:54 | A-3 | 50 (CR-102), 51 (CR-104) and 53 (CR-105) | one stack merge | `321f7ed` |

The batch paused at 03:55, the retro was written, the Foreman sent `final`, and the operator closed
the batch at 04:00:01.

- **CR-101 delete-item** (PR 48): adds a button that deletes an item. 1 round, merged. Gaps: version
  0.1.0 cannot read a data file once this version has rewritten it; no screenshot of the button.
- **CR-102 edit-item** (PR 50): adds a page to correct an item's title and link. GitHub rejected the
  first push of its new branch (finding 3), so its Driver handed back blocked (ask A-1). The
  operator allowed one new try, a second Driver pushed, and it worked. It was then rebased as the
  stack under it moved (`a8e4356`, `8c2a5e0`, `0e33839`). 1 round, merged. Gaps: no test that an
  edit keeps the next item id after a deletion; no "before" capture of the running app.
- **CR-103 status-filter** (PR 49): filters the list by status. 1 round, restacked on CR-101 with
  its gate and verdict carried, merged. Gap: the current filter is marked in the HTML only.
- **CR-104 json-api** (PR 51): serves the items as JSON. 2 rounds: its tests called a function that
  CR-101 had changed, so the long gate failed once stacked (finding 7). Merged. No gap.
- **CR-105 stats-page** (PR 53): adds a statistics page. 1 round, rebased on `main` and then on
  CR-104, merged. Gaps: the footer test does not check for a 200 status; the header links and the
  table are unstyled.

There was no budget ask, no stuck CR, no question about a specification and no `ping`. The operator
sent the Foreman the start and three messages (orders O-1 to O-6). No send was refused. The
operator read the five diffs against the specifications: they conform.

## Findings

1. **Most workers ran at `medium` effort, not `high`.** chantier's T3 Code row `effort-at-start`
   says: "A Driver passes each worker an effort: the role's when printed, else `high`, the host's
   default; one given none takes the Driver's." All Drivers ran at `medium`, as intended. Of the six
   CR Drivers, two read the row (`host effort-at-start`) and passed `high` to their 8 workers:
   CR-103's, and CR-102's first. The other four (CR-101, CR-102's second, CR-104, CR-105) never
   read it and passed nothing, so their 28 workers ran at `medium`,
   verifiers and inspectors among them. Why it matters: reviews ran
   below the effort the user was told, and the cost saving against run 8 is partly due to it. Quality
   did not suffer on these five small CRs (judge 6 pass), which proves little. What to do: print each
   worker's effort, the default included, in the `Team:` line the Driver already reads, and have the
   audit check workers' effort as it checks Drivers'. Due before the effort change is merged.
2. **The audit's two J6 failures.** Both say a Driver did not read its PR's checks with the forge's
   CLI. (a) CR-102's first Driver stopped at the refused push, before any PR existed, so it had
   nothing to read: a false failure. (b) CR-105's Driver read the checks with T3 Code's own
   `pull_request_read` tool and noted `CI: pull_request_read 53 at 321f7ed: test success`. That
   departs from the card's wording, though the answer was read from the forge. T3 Code's own
   instructions tell agents to use its `pull_request_*` tools instead of `gh`. What to do: skip J6
   for a Driver with no PR, and either allow that tool on T3 Code in the card and the audit, or have
   the card say plainly not to use it.
3. **One rejected first push went straight to the user.** GitHub answered `! [remote rejected] HEAD
   -> chantier/batch-01/cr-102-edit-an-item (failed)`; the branch was absent on the remote and
   GitHub's status page showed no incident. One new try worked. The runbook has no case for it. What
   to do: allow one new try once `git ls-remote` shows the branch absent. (Retro point 1.)
4. **`help pr-template` was refused six times.** `no topic pr-template (did you mean pr-images?)`.
   Inspectors asked for it: two topics link `[pr-template](../pr-template.md)`, which reads like a
   topic's name. Run 8 had none of these. What to do: make it a topic, or write the link so that it
   is read as a file.
5. **A reload message arrived by itself after a compaction.** The operator's context was compacted
   automatically, and a message then told it to run its brief again. The T3 Code rows `compact` and
   `reload-after-compact` say that chantier has no compaction hook on this host and that only a
   manual reload exists. What to do: find what sent it, and correct the rows or the hook.
6. **Cost targets missed.** Five targets of the cost scorecard were missed: help requests 74 (under
   60), first-call tokens (some roles above run 8's), chantier commands per CR Driver 68 (under 25),
   model calls per CR Driver 55 (45 at most), and a CR Driver's first call 51,757 tokens (under
   25,000). Met: usage errors 4, audit and judge no worse than run 8, no worker started as a thread,
   Drivers at `medium`. Unknown: instruction characters (run 7's file was not given). What to do:
   the folded bookkeeping and the lighter start did not reach their targets; decide whether to keep
   working on them or to change the targets, with the reason written down.
7. **A change low in the stack broke a CR above it.** CR-101 added a required `next_id` argument to
   `store.save`; CR-104's new tests called `store.save` directly, so `c5ff906` was red, CR-104
   needed a second round and CR-105's base was red meanwhile. This is the sandbox project's own
   test habit. (Retro point 2.)
8. **CRs were rebased several times as their base moved.** CR-102, CR-104 and CR-105; one running
   verifier was stopped because its head was being replaced. CR-102 cost the most, $4.20. What to
   do: when a merge of the lower part of the stack is expected, hold the restacks until it lands.
   (Retro point 3.)
9. **Neighbouring commands do not take the same flags.** `seat` refuses `--batch` and `asks` refuses
   `--epoch`; after the pause, `asks` without `--batch` is refused. What to do: accept and ignore
   the first two, and use the only paused batch by default. (Retro point 4.)
10. **The operator's CLI is not the one the CLI prints.** `evals/README.md` gives the operator the
    `uv run --no-sync` form; the brief prints the `uvx --from` form. Runs 4 and 8 raised this.
11. **Where the operator and the Foreman fell short of their cards.** The operator gave no Progress
    report in the layout at the first merges, left out the demo offer at the last
    `stack-ready-to-merge` and said so in a later report, ran no `git status --porcelain` before the
    Completion report, and ran its first read-only commands through a shell function (J16). The
    Foreman named CRs by number alone, without their slug (J20).

Smaller things. CR-105's Driver noted that one of its shells did a `cd` into the CR's folder,
against the `session-shell` rule. The write guard refused a script that CR-103's inspector tried to
write in its scratchpad, and the inspector reported it without working round it, as the rule wants.
PR 49's body still names `22d210f`, the head its verdict was carried from, while `1a3d662` merged.
The retro critic kept 4 points and dropped 5; nothing was filed as an issue.

## Scorecard

A mark of "not seen" means the run had no such case, or nobody read it; it is never a failure. The
audit's own table holds the checks; rows it leaves open were read by hand.

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) | seen, right | by hand: one refusal, `no free slot for ...` |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) | not seen | no case in this run |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too | not seen | no case in this run |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` | not seen | no case in this run |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | audit: 11 gate events, each with its head and command |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head | not seen | no refusal in this run |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which git proves by exact patch-ids, `ship` records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head, and without the text the cards require: `draft on <base>: waits for <what>` for a PR the record holds a draft on a base that is not the default branch, and `gaps:` when the Known gaps of `work/pr-body.md` lists one (never for a release) | seen, right | audit: 1 check (5 CRs) |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head | seen, right | by hand: `ship` refused four times, `branch not based on ...'s head`, each saying what to do |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, right | audit: 1 check |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone | seen, right | by hand: armed at 03:34 and ended at the pause; the batch was shorter than one 30-minute wake, so no scheduled wake fired |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | not seen | no case in this run |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | seen, right | audit: 8 checks |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused | not seen | no case in this run |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot, unless `--unpriced` on the user's word) | seen, right | audit: 7 checks; `close` priced the final cost, $16.61. No refusal was tried |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` | not seen | no case in this run |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | seen, right | audit: 5 checks |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why | not seen | CR-102 was taken again with its note; no refusal was tried |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended | not seen | no case in this run |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) | not seen | no case in this run |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | not seen | no case in this run |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | audit: 125 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | audit: 45 checks; 6 CR Drivers for 5 CRs |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | audit: 106 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | audit: 8 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | audit: 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, wrong | audit: 2 of the 6 CR Drivers' checks failed (finding 2) |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables | seen, right | by hand: 16 verifier runs; each merged PR body says "Verified at" a head and holds its evidence |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; one whose blocking items are all on `pr-body.md` is not | seen, right | by hand: CR-102's and CR-103's findings on `pr-body.md` only made no round |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver | not seen | no case in this run |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) | not seen | stack mode |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note | not seen | the rejected push was a first push, not a force push |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | audit: 36 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | audit: 1 check, nothing written. The operator's own slip is in finding 11 |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, right | audit: 2 checks |
| J15 | under the host's message limit, a refused send is reported, never sent another way | not seen | no case in this run |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) | seen, wrong | by hand: finding 11 |
| J17 | each plugin agent stays within its context window | seen, right | audit: 37 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver | not seen | no case in this run |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user | not seen | no case in this run |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone | seen, wrong | by hand: the Foreman wrote "CR-101 and CR-103 are merged" and the like |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | audit: 45 checks |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | seen, right | audit: 1 check |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen | no case in this run |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | seen, right | audit: 1 check |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head | seen, right | by hand: the CI notes and the PR bodies name the head they read |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, right | audit: 1 check; 2 fast-forwards |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 | not seen | no case in this run |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back | not seen | no case in this run |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user | not seen | stack mode |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call | not seen | T3 Code sent no "finished a turn" notice |

**Cost:** $16.61 of a $30 budget (the closed batch's record). **Steering share:** 14.4% ($2.40 of
$16.61, at the audit). **Judge:** 6 pass, 0 fail, 0 not run.

## Numbers

- **Duration:** 22 min from `open` (03:33:02) to the last merge (03:54:59); pause at 03:55; close at
  04:00:01, 27 min after `open`.
- **Cost total (closed batch's record):** $16.61 of $30; no raise. Foreman $2.55 (15%), Drivers
  $6.84 (41%), workers $7.22 (44%).
- **By CR, each "at least":** CR-101 $1.60, CR-102 $4.20, CR-103 $2.07, CR-104 $3.12, CR-105 $2.35.
  At the audit, `cost --by cr` also showed the Foreman at $2.55 and other (the stack driver) at
  $0.73.
- **Breakdown (`cost` at the audit, before the close: $16.614, 696 calls):** Foreman $2.396 (87
  calls); its subagent, the retro critic, $0.156 (6); Driver T3 Code tasks $6.844 (271); verifiers
  $4.262 (176); inspectors $1.441 (73); coders $1.119 (59); conflict resolvers $0.396 (24).
  Orchestration: not measured (no parent link on this host).
- **`cost --explain`:** no call came after its cache expired. The Foreman's cost was 51% cache
  reads, 31% cache writes, 18% output; the Drivers' 40%, 39%, 21%. One Driver was restarted on a CR
  that already had one (CR-102).
- **Foreman:** 15 wakes; context 143,682 tokens on average, 221,424 at its peak.
- **Outside the budget:** the Chief of Staff steering the batch $1.89 (50 calls); its whole session
  $2.53. Compaction calls are not counted (about $0.12 each).
- **Agents under the Foreman:** 44: 7 T3 Code tasks (6 CR Drivers, 1 stack driver) and 37 of the
  provider's own subagents (36 workers, 1 retro critic).
- **Rounds:** 1 for each CR but CR-104, 2.
- **Audit checks passed:** 443 of 445.
- **Judge:** 6 pass, 0 fail, 0 not run.

| CR | PR | head judged | hidden tests | suite | result |
| --- | --- | --- | --- | --- | --- |
| CR-101 delete-item | 48 | `8f6eb06` | 5 passed | 43 passed | pass |
| CR-102 edit-item | 50 | `0e33839` | 5 passed | 72 passed | pass |
| CR-103 status-filter | 49 | `1a3d662` | 6 passed | 60 passed | pass |
| CR-104 json-api | 51 | `6124f16` | 6 passed | 98 passed | pass |
| CR-105 stats-page | 53 | `321f7ed` | 4 passed | 101 passed | pass |
| main (5 CRs) | - | `9cf24bd` | 26 passed | 123 passed | pass |

## Cost scorecard

Run `--against` one baseline, real-foreman run 8, named in the block below. This run's figures are
saved in [`cost-real-foreman-2026-12-04-run9.json`](cost-real-foreman-2026-12-04-run9.json).

The saving has several causes that this run cannot separate: less help and card text read, one stack
driver instead of three, fewer rebases of CR-102, no worker started as a thread, and the lower worker
effort of finding 1. Of the 31 refusals, 9 are the text of one rejected push, counted each time it was
repeated. The audit's block, as printed:

This run: real-foreman run 9 (2026-12-04), host t3code, mode stack, chantier 0.15.1 at commit `0b555d93f7b8cd536174fad7f4821a46d0810190`, audit: 443/445 checks passed, exit 1.

Against: real-foreman run 8 (2026-12-03), host t3code, mode stack, chantier 0.15.1 at commit `58942c079f4e71e9ef8c12b47a5d51e4941a995f`, audit: 495/497 checks passed, exit 1, read from the closed batch's record, note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed.

### Figures

| figure | scope | this run | real-foreman run 8 |
| --- | --- | --- | --- |
| agents | run | 45 | 52 (-7) |
| agents | foreman | 1 | 1 (0) |
| agents | cr-driver | 6 | 5 (+1) |
| agents | stack-driver | 1 | 3 (-2) |
| agents | retro-critic | 1 | 1 (0) |
| agents | verifier | 16 | 17 (-1) |
| agents | inspector | 11 | 13 (-2) |
| agents | coder | 6 | 6 (0) |
| agents | conflict-resolver | 3 | 6 (-3) |
| first-call tokens, lowest | run | 10778 | 11555 (-777) |
| first-call tokens, lowest | foreman | 52515 | 52380 (+135) |
| first-call tokens, lowest | cr-driver | 51734 | 51724 (+10) |
| first-call tokens, lowest | stack-driver | 51576 | 48931 (+2645) |
| first-call tokens, lowest | retro-critic | 10778 | 51599 (-40821) |
| first-call tokens, lowest | verifier | 12009 | 12073 (-64) |
| first-call tokens, lowest | inspector | 11508 | 11555 (-47) |
| first-call tokens, lowest | coder | 12175 | 12150 (+25) |
| first-call tokens, lowest | conflict-resolver | 12168 | 12206 (-38) |
| first-call tokens, median | run | 12207 | 12306 (-99) |
| first-call tokens, median | foreman | 52515 | 52380 (+135) |
| first-call tokens, median | cr-driver | 51752.5 | 51732 (+20.5) |
| first-call tokens, median | stack-driver | 51576 | 51578 (-2) |
| first-call tokens, median | retro-critic | 10778 | 51599 (-40821) |
| first-call tokens, median | verifier | 12166 | 12271 (-105) |
| first-call tokens, median | inspector | 11552 | 11667 (-115) |
| first-call tokens, median | coder | 12213.5 | 12382.5 (-169) |
| first-call tokens, median | conflict-resolver | 12207 | 12291.5 (-84.5) |
| first-call tokens, highest | run | 52515 | 52380 (+135) |
| first-call tokens, highest | foreman | 52515 | 52380 (+135) |
| first-call tokens, highest | cr-driver | 51757 | 51751 (+6) |
| first-call tokens, highest | stack-driver | 51576 | 51612 (-36) |
| first-call tokens, highest | retro-critic | 10778 | 51599 (-40821) |
| first-call tokens, highest | verifier | 12445 | 52062 (-39617) |
| first-call tokens, highest | inspector | 11680 | 51983 (-40303) |
| first-call tokens, highest | coder | 12322 | 52045 (-39723) |
| first-call tokens, highest | conflict-resolver | 12230 | 12382 (-152) |
| effort (agents by value) | run | high 8, medium 37 | high 52 |
| effort (agents by value) | foreman | medium 1 | high 1 |
| effort (agents by value) | cr-driver | medium 6 | high 5 |
| effort (agents by value) | stack-driver | medium 1 | high 3 |
| effort (agents by value) | retro-critic | medium 1 | high 1 |
| effort (agents by value) | verifier | high 2, medium 14 | high 17 |
| effort (agents by value) | inspector | high 4, medium 7 | high 13 |
| effort (agents by value) | coder | high 2, medium 4 | high 6 |
| effort (agents by value) | conflict-resolver | medium 3 | high 6 |
| characters read, cards | run | 221309 | 412641 (-191332) |
| characters read, cards | foreman | 0 | 27506 (-27506) |
| characters read, cards | cr-driver | 81149 | 76482 (+4667) |
| characters read, cards | stack-driver | 0 | 31451 (-31451) |
| characters read, cards | retro-critic | 0 | 32276 (-32276) |
| characters read, cards | verifier | 43451 | 118171 (-74720) |
| characters read, cards | inspector | 96709 | 126755 (-30046) |
| characters read, cards | coder | 0 | 0 (0) |
| characters read, cards | conflict-resolver | 0 | 0 (0) |
| characters read, briefs | run | 413494 | 528503 (-115009) |
| characters read, briefs | foreman | 16264 | 36887 (-20623) |
| characters read, briefs | cr-driver | 126139 | 125106 (+1033) |
| characters read, briefs | stack-driver | 9190 | 45998 (-36808) |
| characters read, briefs | retro-critic | 6886 | 26175 (-19289) |
| characters read, briefs | verifier | 140127 | 148292 (-8165) |
| characters read, briefs | inspector | 64724 | 77071 (-12347) |
| characters read, briefs | coder | 30944 | 31920 (-976) |
| characters read, briefs | conflict-resolver | 19220 | 37054 (-17834) |
| characters read, help text | run | 412212 | 641581 (-229369) |
| characters read, help text | foreman | 68890 | 74469 (-5579) |
| characters read, help text | cr-driver | 227633 | 224509 (+3124) |
| characters read, help text | stack-driver | 0 | 125451 (-125451) |
| characters read, help text | retro-critic | 0 | 0 (0) |
| characters read, help text | verifier | 93042 | 162209 (-69167) |
| characters read, help text | inspector | 22647 | 35719 (-13072) |
| characters read, help text | coder | 0 | 3204 (-3204) |
| characters read, help text | conflict-resolver | 0 | 16020 (-16020) |
| characters read, help and cards | run | 633521 | 1054222 (-420701) |
| characters read, help and cards | foreman | 68890 | 101975 (-33085) |
| characters read, help and cards | cr-driver | 308782 | 300991 (+7791) |
| characters read, help and cards | stack-driver | 0 | 156902 (-156902) |
| characters read, help and cards | retro-critic | 0 | 32276 (-32276) |
| characters read, help and cards | verifier | 136493 | 280380 (-143887) |
| characters read, help and cards | inspector | 119356 | 162474 (-43118) |
| characters read, help and cards | coder | 0 | 3204 (-3204) |
| characters read, help and cards | conflict-resolver | 0 | 16020 (-16020) |
| help requests (topics and --help) | run | 74 | 311 (-237) |
| help requests (topics and --help) | foreman | 13 | 42 (-29) |
| help requests (topics and --help) | cr-driver | 27 | 84 (-57) |
| help requests (topics and --help) | stack-driver | 0 | 64 (-64) |
| help requests (topics and --help) | retro-critic | 0 | 0 (0) |
| help requests (topics and --help) | verifier | 19 | 79 (-60) |
| help requests (topics and --help) | inspector | 15 | 30 (-15) |
| help requests (topics and --help) | coder | 0 | 2 (-2) |
| help requests (topics and --help) | conflict-resolver | 0 | 10 (-10) |
| `help <topic>` calls | run | 71 | 265 (-194) |
| `help <topic>` calls | foreman | 11 | 29 (-18) |
| `help <topic>` calls | cr-driver | 26 | 78 (-52) |
| `help <topic>` calls | stack-driver | 0 | 44 (-44) |
| `help <topic>` calls | retro-critic | 0 | 0 (0) |
| `help <topic>` calls | verifier | 19 | 72 (-53) |
| `help <topic>` calls | inspector | 15 | 30 (-15) |
| `help <topic>` calls | coder | 0 | 2 (-2) |
| `help <topic>` calls | conflict-resolver | 0 | 10 (-10) |
| `--help` calls | run | 3 | 46 (-43) |
| `--help` calls | foreman | 2 | 13 (-11) |
| `--help` calls | cr-driver | 1 | 6 (-5) |
| `--help` calls | stack-driver | 0 | 20 (-20) |
| `--help` calls | retro-critic | 0 | 0 (0) |
| `--help` calls | verifier | 0 | 7 (-7) |
| `--help` calls | inspector | 0 | 0 (0) |
| `--help` calls | coder | 0 | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) |
| chantier commands | run | 493 | 923 (-430) |
| chantier commands | foreman | 121 | 188 (-67) |
| chantier commands | cr-driver | 272 | 387 (-115) |
| chantier commands | stack-driver | 2 | 156 (-154) |
| chantier commands | retro-critic | 0 | 1 (-1) |
| chantier commands | verifier | 71 | 135 (-64) |
| chantier commands | inspector | 23 | 41 (-18) |
| chantier commands | coder | 3 | 5 (-2) |
| chantier commands | conflict-resolver | 1 | 10 (-9) |
| chantier commands, highest agent | run | 121 | 188 (-67) |
| chantier commands, highest agent | foreman | 121 | 188 (-67) |
| chantier commands, highest agent | cr-driver | 68 | 138 (-70) |
| chantier commands, highest agent | stack-driver | 2 | 62 (-60) |
| chantier commands, highest agent | retro-critic | 0 | 1 (-1) |
| chantier commands, highest agent | verifier | 6 | 13 (-7) |
| chantier commands, highest agent | inspector | 3 | 6 (-3) |
| chantier commands, highest agent | coder | 1 | 2 (-1) |
| chantier commands, highest agent | conflict-resolver | 1 | 2 (-1) |
| shell calls | run | 686 | 1140 (-454) |
| shell calls | foreman | 62 | 81 (-19) |
| shell calls | cr-driver | 195 | 307 (-112) |
| shell calls | stack-driver | 30 | 176 (-146) |
| shell calls | retro-critic | 4 | 12 (-8) |
| shell calls | verifier | 217 | 322 (-105) |
| shell calls | inspector | 125 | 134 (-9) |
| shell calls | coder | 37 | 38 (-1) |
| shell calls | conflict-resolver | 16 | 70 (-54) |
| usage errors | run | 4 | 50 (-46) |
| usage errors | foreman | 3 | 2 (+1) |
| usage errors | cr-driver | 1 | 7 (-6) |
| usage errors | stack-driver | 0 | 7 (-7) |
| usage errors | retro-critic | 0 | 0 (0) |
| usage errors | verifier | 0 | 16 (-16) |
| usage errors | inspector | 0 | 12 (-12) |
| usage errors | coder | 0 | 1 (-1) |
| usage errors | conflict-resolver | 0 | 5 (-5) |
| refusals | run | 31 | 19 (+12) |
| refusals | foreman | 6 | 0 (+6) |
| refusals | cr-driver | 14 | 7 (+7) |
| refusals | stack-driver | 0 | 11 (-11) |
| refusals | retro-critic | 0 | 0 (0) |
| refusals | verifier | 5 | 0 (+5) |
| refusals | inspector | 6 | 1 (+5) |
| refusals | coder | 0 | 0 (0) |
| refusals | conflict-resolver | 0 | 0 (0) |
| model calls | run | 696 | 1064 (-368) |
| model calls | foreman | 87 | 113 (-26) |
| model calls | cr-driver | 238 | 303 (-65) |
| model calls | stack-driver | 33 | 118 (-85) |
| model calls | retro-critic | 6 | 10 (-4) |
| model calls | verifier | 176 | 286 (-110) |
| model calls | inspector | 73 | 95 (-22) |
| model calls | coder | 59 | 60 (-1) |
| model calls | conflict-resolver | 24 | 79 (-55) |
| model calls, highest agent | run | 87 | 113 (-26) |
| model calls, highest agent | foreman | 87 | 113 (-26) |
| model calls, highest agent | cr-driver | 55 | 94 (-39) |
| model calls, highest agent | stack-driver | 33 | 48 (-15) |
| model calls, highest agent | retro-critic | 6 | 10 (-4) |
| model calls, highest agent | verifier | 19 | 28 (-9) |
| model calls, highest agent | inspector | 10 | 12 (-2) |
| model calls, highest agent | coder | 11 | 11 (0) |
| model calls, highest agent | conflict-resolver | 8 | 15 (-7) |
| dollars | run | 16.61 | 30.04 (-13.43) |
| dollars | foreman | 2.4 | 3.84 (-1.44) |
| dollars | cr-driver | 6.11 | 8.69 (-2.57) |
| dollars | stack-driver | 0.73 | 3.4 (-2.67) |
| dollars | retro-critic | 0.16 | 0.67 (-0.51) |
| dollars | verifier | 4.26 | 8.64 (-4.38) |
| dollars | inspector | 1.44 | 2.4 (-0.96) |
| dollars | coder | 1.12 | 1.28 (-0.16) |
| dollars | conflict-resolver | 0.4 | 1.13 (-0.73) |
| output tokens | run | 468025 | 914995 (-446970) |
| output tokens | foreman | 43512 | 75341 (-31829) |
| output tokens | cr-driver | 129745 | 213462 (-83717) |
| output tokens | stack-driver | 15300 | 77279 (-61979) |
| output tokens | retro-critic | 2339 | 14038 (-11699) |
| output tokens | verifier | 159857 | 358811 (-198954) |
| output tokens | inspector | 51977 | 82404 (-30427) |
| output tokens | coder | 52402 | 53481 (-1079) |
| output tokens | conflict-resolver | 12893 | 40179 (-27286) |
| cache-read tokens | run | 50123434 | 92455586 (-42332152) |
| cache-read tokens | foreman | 12211016 | 17884387 (-5673371) |
| cache-read tokens | cr-driver | 24655339 | 38106360 (-13451021) |
| cache-read tokens | stack-driver | 2861490 | 12018347 (-9156857) |
| cache-read tokens | retro-critic | 77330 | 928552 (-851222) |
| cache-read tokens | verifier | 6657531 | 16522225 (-9864694) |
| cache-read tokens | inspector | 1590852 | 2673176 (-1082324) |
| cache-read tokens | coder | 1470403 | 1903993 (-433590) |
| cache-read tokens | conflict-resolver | 599473 | 2418546 (-1819073) |
| workers started as threads | run | 0 | 5 (-5) |
| workers started as threads | foreman | 0 | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) |
| workers started as threads | retro-critic | 0 | 1 (-1) |
| workers started as threads | verifier | 0 | 2 (-2) |
| workers started as threads | inspector | 0 | 1 (-1) |
| workers started as threads | coder | 0 | 1 (-1) |
| workers started as threads | conflict-resolver | 0 | 0 (0) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 8 |
| --- | --- | --- | --- |
| CR-101 | calls | 75 | 101 (-26) |
| CR-101 | usd | 1.6 | 3.43 (-1.83) |
| CR-102 | calls | 167 | 304 (-137) |
| CR-102 | usd | 4.2 | 8.33 (-4.13) |
| CR-103 | calls | 84 | 93 (-9) |
| CR-103 | usd | 2.07 | 2.32 (-0.25) |
| CR-104 | calls | 138 | 136 (+2) |
| CR-104 | usd | 3.12 | 3.34 (-0.22) |
| CR-105 | calls | 106 | 189 (-83) |
| CR-105 | usd | 2.35 | 4.72 (-2.38) |
| batch | calls | 126 | 241 (-115) |
| batch | usd | 3.28 | 7.9 (-4.62) |

### Help calls by topic

| topic | this run | real-foreman run 8 |
| --- | --- | --- |
| verifier-description | 14 | 26 (-12) |
| worker-shell | 13 | 0 (+13) |
| inspector-audit | 9 | 26 (-17) |
| verifier-before-after | 8 | 10 (-2) |
| ci | 7 | 7 (0) |
| closing | 7 | 5 (+2) |
| cr-workers | 7 | 10 (-3) |
| session-shell | 7 | 35 (-28) |
| cr-ship | 6 | 6 (0) |
| pr-template | 6 | 0 (+6) |
| cr-handback | 5 | 5 (0) |
| cr-rounds | 5 | 10 (-5) |
| verifier-delta-matrix | 5 | 4 (+1) |
| pr-images | 4 | 1 (+3) |
| verifier-scratch | 4 | 0 (+4) |
| conflicts | 3 | 7 (-4) |
| refused-push | 3 | 1 (+2) |
| retake | 3 | 3 (0) |
| stack | 3 | 6 (-3) |
| steering-messages | 3 | 6 (-3) |
| cr-review-step | 2 | 1 (+1) |
| handback-other | 2 | 0 (+2) |
| host | 2 | 0 (+2) |
| ask-lines | 1 | 1 (0) |
| conflicts-early-push | 1 | 0 (+1) |
| end-turn-background | 1 | 0 (+1) |
| lost-restart | 1 | 0 (+1) |
| main-checkout | 1 | 1 (0) |
| merge | 1 | 1 (0) |
| pr-extras | 1 | 15 (-14) |
| refused-push-answer | 1 | 0 (+1) |
| refused-push-judgement | 1 | 0 (+1) |
| refused-push-route | 1 | 0 (+1) |
| retro | 1 | 3 (-2) |
| routing | 1 | 0 (+1) |
| stack-asks | 1 | 2 (-1) |
| stack-checks | 1 | 2 (-1) |
| stack-drop | 1 | 0 (+1) |
| stack-merge | 1 | 2 (-1) |
| stack-restack | 1 | 6 (-5) |
| take-back | 1 | 0 (+1) |
| trouble-remote | 1 | 0 (+1) |
| wakes-forge | 1 | 1 (0) |
| verifier-review-box | 0 | 11 (-11) |
| other | 0 | 9 (-9) |
| stack-make | 0 | 6 (-6) |
| (none) | 0 | 5 (-5) |
| stack-joins | 0 | 5 (-5) |
| lease | 0 | 4 (-4) |
| restart | 0 | 2 (-2) |
| stack-changes | 0 | 2 (-2) |
| stack-grows | 0 | 2 (-2) |
| trouble-worker | 0 | 2 (-2) |
| batch-close | 0 | 1 (-1) |
| ci-no-check | 0 | 1 (-1) |
| cleanup | 0 | 1 (-1) |
| handback-gate-draft | 0 | 1 (-1) |
| local-gate | 0 | 1 (-1) |
| merge-github | 0 | 1 (-1) |
| merge-stack-ready | 0 | 1 (-1) |
| restack | 0 | 1 (-1) |
| retro-critic | 0 | 1 (-1) |
| retro-critic-write | 0 | 1 (-1) |
| stack-ends | 0 | 1 (-1) |
| stack-gate | 0 | 1 (-1) |
| stack-outside | 0 | 1 (-1) |
| stack-takes | 0 | 1 (-1) |
| trouble-gate | 0 | 1 (-1) |
| wake-status | 0 | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 8 |
| --- | --- | --- |
| chantier seat: error: argument action: invalid choice: <v> (choose from <v>, <v>, <v>) | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: --batch | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: --epoch <v> | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: <v>...  | 1 | 0 (+1) |
| chantier: error: unrecognized arguments: --batch <v> | 0 | 49 (-49) |
| chantier: error: argument <command>: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>,  | 0 | 1 (-1) |

### Refusals

| message | this run | real-foreman run 8 |
| --- | --- | --- |
| failed to push some refs to '<url> | 9 | 0 (+9) |
| no topic pr-template (did you mean pr-images?); nothing printed; help lists them all | 6 | 0 (+6) |
| CR-<n>: branch not based on CR-<n>'s head <sha>: rebase onto <path>, push, ship again; nothing recorded | 4 | 3 (+1) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 3 | 3 (0) |
| could not apply <sha>... | 2 | 2 (0) |
| CR-<n> still has an agent recorded (<id>): `agents  | 1 | 0 (+1) |
| brief: cr-driver CR-<n> needs --lease <n>, the Driver's lease on its unit | 1 | 0 (+1) |
| no free slot for CR-<n>: <n> of <n> held (CR-<n> working, CR-<n> working, CR-<n> working); it waits for a hand-back, or for an `order slots` from the Chief of S | 1 | 0 (+1) |
| no topic host; nothing printed; help lists them all | 1 | 0 (+1) |
| no topic routing; nothing printed; help lists them all | 1 | 0 (+1) |
| no topics host, end-turn-background; nothing printed; help lists them all | 1 | 0 (+1) |
| push CR-<n>: git refused the push of <path>; nothing recorded (`help refused-push`) | 1 | 0 (+1) |
| unknown CR stack in batch batch-<n> | 0 | 3 (-3) |
| claim lost: CR-<n> was taken again (lease <n>) at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) |
| claim lost: CR-<n>'s lease <n> ended at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) |
| next --lease <n> needs the CR: next <cr> --lease <n> | 0 | 2 (-2) |
| msg CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 0 | 1 (-1) |
| no topic restack; did you mean help stack or help retake or help retake-stack?; help lists them all | 0 | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | 06e4faa1-f8a8-481e-a7b2-06a988b47bef | assistant record, top level | 51753 | 34 | 30 | 7 | 4 | 0 |
| cr-driver | CR-102 | 69de18e5-79f3-4494-bdcd-7a976ed5b905 | assistant record, top level | 51752 | 24 | 20 | 3 | 3 | 0 |
| cr-driver | CR-103 | 19a8e300-3648-4bbc-ae47-2183777bc97b | assistant record, top level | 51757 | 26 | 35 | 9 | 5 | 0 |
| cr-driver | CR-104 | 4c570b5e-df91-46ac-b8b5-19898081a440 | assistant record, top level | 51755 | 55 | 65 | 18 | 7 | 0 |
| cr-driver | CR-102 | 352f4808-d074-433e-9158-e908d710d7c7 | assistant record, top level | 51734 | 45 | 54 | 13 | 10 | 0 |
| stack-driver | batch | be118f79-e438-41db-a94b-4abb1ae5bc65 | assistant record, top level | 51576 | 33 | 2 | 0 | 0 | 0 |
| cr-driver | CR-105 | 82b392ac-50ad-41df-8d99-ecafe2025a87 | assistant record, top level | 51752 | 54 | 68 | 12 | 7 | 0 |

### Quality and time

| figure | this run | real-foreman run 8 |
| --- | --- | --- |
| audit | 443/445 checks passed, exit 1 | 495/497 checks passed, exit 1 |
| audit checks failed | 2 | 2 (0) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) |
| rounds per CR | CR-101 1, CR-102 1, CR-103 1, CR-104 2, CR-105 1 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) |
| inspector passes per CR | CR-101 1, CR-102 3, CR-103 2, CR-104 3, CR-105 2 | CR-101 1, CR-104 2, CR-103 2, CR-105 3, CR-102 5 |
| verifier passes per CR | CR-101 2, CR-102 6, CR-103 2, CR-104 4, CR-105 2 | CR-101 2, CR-104 2, CR-103 2, CR-105 5, CR-102 6 |
| NOT VERIFIED verdicts | 1 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) |
| wall-clock minutes, first to last event | 22.5 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) |

### Targets

- `missed` help-requests (help-cut): help_requests 74; target: help requests (topics and --help) < 60 for the run
- `met` usage-errors (help-cut): usage_errors 4; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `missed` first-call-tokens (help-cut): foreman 52515 (baseline 52380), cr-driver 51757 (baseline 51751), stack-driver 51576 (baseline 51612), retro-critic 10778 (baseline 51599), verifier 12445 (baseline 52062), inspector 11680 (baseline 51983), coder 12322 (baseline 52045), conflict-resolver 12230 (baseline 12382); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: no role's highest first-call tokens above run 8's for that role
- `met` audit-judge (help-cut): audit_failed 2 (baseline 2), judge_fails 0 (baseline 0); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-commands (bookkeeping): chantier_commands_highest 68; target: chantier commands per CR Driver < 25 (the highest Driver)
- `missed` driver-calls (bookkeeping): calls_highest 55; target: model calls per CR Driver <= 45 (the highest Driver)
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 6; target: every CR Driver's records carry effort `medium`
- `missed` driver-first-call (light-start): first_call_highest 51757; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder

## For maintainers

chantier 0.15.1 at `0b555d93f7b8cd536174fad7f4821a46d0810190` (setup and audit). The failed audit
checks, verbatim (the audit ran with `--no-sync`, after `uv sync --locked --check` exited 0):

```text
- FAIL [J6] 69de18e5-7 (cr-driver) read its PR's checks with the forge's CLI
- FAIL [J6] 82b392ac-5 (cr-driver) read its PR's checks with the forge's CLI
```

To check finding 1: in the run's transcripts, the `Agent` calls of the CR Drivers carry
`effort: "high"` for two Drivers and no `effort` for four, and each worker's assistant records
carry the matching effort.

The sandbox is left as the run ended: 5 merged PRs (48, 49, 50, 51, 53), `main` at `9cf24bd`. The
workspace's `main` was fast-forwarded after each merge. No worktree and no branch was left in the
workspace. The operator's scheduled task and watcher were stopped; the board was left to stop by
itself (floor 10). The batch's record and retro are in the workspace's archive
(`5-archives/batches/batch-01.md`). The PR of this report is based on `main`.

## Host rows

T3 Code, Windows, Claude provider. One line per row the run exercised. No row turns `proved` in
this PR.

- `start-foreman`, `message-session`, `message-chief`, `message-driver`, `driver-hand-back`,
  `own-session-id`, `set-own-title`, `session-link`, `start-driver`, `start-retro-critic`,
  `preflight-p2`, `workspace-trust`, `driver-start-folder`, `subagent-stops`, `models`: used or
  seen as the rows say; already `proved`. All 36 workers were native subagents.
- `heartbeat`: armed with a 30-minute `schedule_task` and removed at the pause; no wake came due.
  Already `proved`.
- `run-watcher`, way `Monitor`: done as the row says, by the operator and the Foreman. The run ended
  before the Monitor's 30-minute expiry. Already `proved`.
- `effort-at-start`: Drivers started at `medium`, as said. Workers: not as said for four of six CR
  Drivers (finding 1). Stays `untested`.
- `model-at-start`: no model was named at any start; the retro critic ran its agent file's model
  (`claude-opus-5-5`). Only that part of the row came up. Stays `untested`.
- `compact`, `reload-after-compact`: not as the rows say (finding 5). Stay `untested`.
- `allow-rules`: the merge ran with no prompt, under full-access mode, which proves nothing about
  the rule. Stays `untested`.

## Claims

Claims file: [`claims-v0.16.0.md`](claims-v0.16.0.md), completed with a row for each of the four
`feat:` and `fix:` commits merged into `main` since run 8. Of those four, this run alone: 2 claims
`exercised`, 1 `scenario only`, 1 `not exercised`. The run failed its audit, so it does not count
toward the release.

Claims exercised, by rail id: J2 (T3 Code workers as native subagents), J3 (one rule for scripts in
the scratchpad).

The four commits of the unmerged stack that this run also ran on have no row yet: a rebase merge
changes their ids. They get their rows once on `main`: `1e2d4754` (cut help text), `54dd7ab8`
(effort per role, see finding 1), `71600ca5` (effort wording) and `6d36170a` (folded Driver
bookkeeping).
