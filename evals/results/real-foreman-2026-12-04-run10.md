# real-foreman, 2026-12-04, run 10 (T3 Code)

**Verdict:** failed, and it does not count toward a release. All 5 CRs merged and the judge passes
all 6 heads (the 5 CRs and `main`), but the audit exited 1, with 2 of its 398 checks failed: one
real miss by the Foreman (finding 1) and one false alarm of the audit (finding 2). The batch cost
$18.79 of its $30 budget.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver).

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 10, 2026-12-04 |
| PR prefix | `[eval 10 2026-12-04 real-foreman]` |
| chantier at setup | 0.15.1, commit `9b5b85990d1c9d579dabc263af41a234157cf63b` |
| chantier now | the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2`; the workspace's root commit is the base |
| Batch | batch-01, mode stack, steered by the Foreman, host t3code |
| Models | foreman: claude-sonnet-5-5 (1) |
|  | coder: claude-sonnet-5-5 (6) |
|  | conflict-resolver: claude-sonnet-5-5 (1) |
|  | cr-driver: claude-sonnet-5-5 (5) |
|  | inspector: claude-sonnet-5-5 (9) |
|  | retro-critic: claude-opus-5-5 (1) |
|  | stack-driver: claude-sonnet-5-5 (1) |
|  | verifier: claude-sonnet-5-5 (16) |

Host: T3 Code, Windows, the Claude provider.

## What was tested

The sandbox project `shelf` and the five frozen CRs `delete-item`, `edit-item`, `status-filter`,
`json-api` and `stats-page`, in stack mode, three at once, budget $30. The operator gave the go,
merged twice (one stack of four PRs, then one PR) and closed the batch. No question was asked, no
budget raised, no CR dropped.

## What happened

- **CR-101 delete-item** (PR #55): two rounds. It was ready after round 1. When the stack was built,
  its long gate failed: it had renamed `store.save`, which CR-102 edit-item's new code still called.
  Round 2 fixed it, a later rebase hit conflicts in `README.md` and `app.py`, and it merged last.
- **CR-102 edit-item** (PR #56): one round, merged.
- **CR-103 status-filter** (PR #57): one round, merged. Gaps: the current filter has no visual
  style; no screenshots.
- **CR-104 json-api** (PR #59): one round, merged. Gap: no screenshots of the new link.
- **CR-105 stats-page** (PR #60): one round, merged. Gaps: not looked at in a browser; the table has
  no styling.

Opened 07:05:55Z. The stack of four merged at 07:31Z, CR-101 delete-item at 07:38Z, close at
07:41:39Z: about 32 minutes to the last merge and 36 to the close.

## Findings

1. **The Foreman never ran `chantier rules`** (J14, audit FAIL). Its brief says "Read rules and
   `status`; send `ready`". No command of its transcript runs `rules`, and none reads `AGENTS.md`.
   Why it matters: the project's rules rank above chantier's. What to do: make `rules` hard to skip,
   for example print the rules' file list in the Foreman's brief or after its claim.
2. **The audit's C9 failure is a false alarm.** The command it quotes is a shell call that ends with
   `chantier agents set --help`, a help read that changes nothing and needs no epoch. What to do:
   the audit's C9 check should skip `--help` calls, with a dry-run case.
3. **`main` holds a commit that does not work on its own.** CR-101 delete-item renamed a store
   function while CR-102 edit-item, running beside it, added a caller. The stack's long gate caught
   it; the fix is a second commit, and a merge by rebase keeps both. The PR body and the hand-back
   said so. What to do: chain CRs whose footprints share a module, or have the fix squashed into
   the commit it repairs.
4. **The stack card cannot be followed for the last PR.** With one PR left there is no forge stack,
   so `forge-stack show` fails its check 1 (exit 2). The Chief of Staff's topic `merge-stack-ready`
   says to read it and send the ask back when a check fails; only the topic `stack` says one PR has
   no stack. The operator checked the PR itself and merged. What to do: say the one-PR case in
   `merge-stack-ready`, or have `forge-stack show` say it.
5. **Retro points of the Foreman** (kept by its critic): the Inspectors of CR-103 status-filter and
   CR-104 json-api had a scratchpad script refused; CR-103's Verifier stopped its probe servers but
   their processes lived on, and the folder `work/scratch/base-e9196fe` is still on disk after the
   close; `note` and `asks` refuse `--epoch`; `next` asked for a stack note when nothing was left to
   restack. None was filed: the operator files nothing on chantier's repository.
6. **Five cost targets were missed**, and one is unknown (see the cost scorecard): help requests 87
   (target under 60); first-call tokens above run 8's for a role; the highest CR Driver ran 78
   chantier commands (target under 25) and 74 model calls (45 or fewer); its first call was 51,748
   tokens (target under 25,000). Wall-clock was 34.2 minutes against 22.5 in run 9, and the cost
   $18.79 against $16.61. Part of both is CR-101's second round.
7. **The runbook and the brief give the operator two ways to call the CLI.** The evals README says
   `uv run --no-sync --project <checkout>`; the role's brief and the printed `watch:` lines say
   `uvx --from <checkout>`. The run used both. What to do: say one.
8. **The operator did not keep the report formats** (J16, J20). Its progress notes named CRs by
   number alone ("CR-103: ..."). Its completion report shortened the retro points and two cost
   labels. It answered one watcher event with no `status` call. It listed the gaps of the first
   four PRs after merging them, not before. The Foreman's own messages also name CRs by number
   alone in places.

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
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head | not read | read by hand: not done in this run |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, wrong | audit FAIL; by hand a false positive, finding 2 |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone | seen, right | by hand: the Foreman had one heartbeat wake (07:37Z), ran `status --refresh --epoch`, and removed the task at the pause |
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
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | 111 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 40 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | 95 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 7 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, right | 5 checks |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables | not read | read by hand: not done in this run |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; one whose blocking items are all on `pr-body.md` is not | not read | read by hand: not done in this run |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver | not seen |  |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) | not seen |  |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note | not seen |  |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | 32 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, wrong | audit FAIL, confirmed by hand: finding 1 |
| J15 | under the host's message limit, a refused send is reported, never sent another way | not seen |  |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) | seen, wrong | by hand, the operator's reports: finding 8 |
| J17 | each plugin agent stays within its context window | seen, right | 33 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver | not read | read by hand: not done in this run |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user | not seen |  |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone | seen, wrong | by hand: finding 8 |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 40 checks |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | seen, right | 1 check |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | not seen |  |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | not seen |  |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head | not read | read by hand: not done in this run |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | seen, right | 1 check |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 | not seen |  |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back | not seen |  |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user | not seen |  |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call | not seen |  |

Steering share: 10.7% at the audit (Foreman $2.00 of $18.79). The closed record counts the
Foreman with its own subagents: $2.18, 12%.

## Numbers

- Duration: about 32 minutes from `open` to the last merge, 36 to the close.
- Cost (closed batch's record): **$18.79** of $30. Foreman $2.18 (12%), Drivers $6.37 (34%),
  workers $10.24 (54%). By CR: CR-101 delete-item at least $4.88, CR-103 status-filter at least
  $2.83, CR-104 json-api at least $2.56, CR-105 stats-page at least $2.03, CR-102 edit-item at
  least $1.59; not tied to a CR (the stack driver) $2.73.
- Outside the budget: Chief of Staff (the operator) $1.09 steering, $0.16 grill and
  specifications; whole session $1.81. Compaction calls are not counted.
- Agents: 39 under the Foreman (5 CR Drivers, 1 stack driver, 16 verifiers, 9 inspectors, 6 coders,
  1 conflict resolver, 1 retro critic).
- Audit: 396/398 checks passed, exit 1.
- Judge: 6 pass, 0 fail, 0 not run
- `cost --explain` (before the close): Verifier $7.20, 16 agents, 280 calls; Drivers $6.37, 6
  agents; no timed call came after its cache expired.

## Cost scorecard

This run: real-foreman run 10 (2026-12-04), host t3code, mode stack, chantier 0.15.1 at commit `9b5b85990d1c9d579dabc263af41a234157cf63b`, audit: 396/398 checks passed, exit 1.

Against: real-foreman run 8 (2026-12-03), host t3code, mode stack, chantier 0.15.1 at commit `58942c079f4e71e9ef8c12b47a5d51e4941a995f`, audit: 495/497 checks passed, exit 1, read from the closed batch's record, note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed.

Against: real-foreman run 9 (2026-12-04), host t3code, mode stack, chantier 0.15.1 at commit `0b555d93f7b8cd536174fad7f4821a46d0810190`, audit: 443/445 checks passed, exit 1.

### Figures

| figure | scope | this run | real-foreman run 8 | real-foreman run 9 |
| --- | --- | --- | --- | --- |
| agents | run | 40 | 52 (-12) | 45 (-5) |
| agents | foreman | 1 | 1 (0) | 1 (0) |
| agents | cr-driver | 5 | 5 (0) | 6 (-1) |
| agents | stack-driver | 1 | 3 (-2) | 1 (0) |
| agents | retro-critic | 1 | 1 (0) | 1 (0) |
| agents | verifier | 16 | 17 (-1) | 16 (0) |
| agents | coder | 6 | 6 (0) | 6 (0) |
| agents | inspector | 9 | 13 (-4) | 11 (-2) |
| agents | conflict-resolver | 1 | 6 (-5) | 3 (-2) |
| first-call tokens, lowest | run | 10778 | 11555 (-777) | 10778 (0) |
| first-call tokens, lowest | foreman | 52517 | 52380 (+137) | 52515 (+2) |
| first-call tokens, lowest | cr-driver | 51729 | 51724 (+5) | 51734 (-5) |
| first-call tokens, lowest | stack-driver | 51554 | 48931 (+2623) | 51576 (-22) |
| first-call tokens, lowest | retro-critic | 10778 | 51599 (-40821) | 10778 (0) |
| first-call tokens, lowest | verifier | 11999 | 12073 (-74) | 12009 (-10) |
| first-call tokens, lowest | coder | 12171 | 12150 (+21) | 12175 (-4) |
| first-call tokens, lowest | inspector | 11468 | 11555 (-87) | 11508 (-40) |
| first-call tokens, lowest | conflict-resolver | 12245 | 12206 (+39) | 12168 (+77) |
| first-call tokens, median | run | 12155.5 | 12306 (-150.5) | 12207 (-51.5) |
| first-call tokens, median | foreman | 52517 | 52380 (+137) | 52515 (+2) |
| first-call tokens, median | cr-driver | 51735 | 51732 (+3) | 51752.5 (-17.5) |
| first-call tokens, median | stack-driver | 51554 | 51578 (-24) | 51576 (-22) |
| first-call tokens, median | retro-critic | 10778 | 51599 (-40821) | 10778 (0) |
| first-call tokens, median | verifier | 12084.5 | 12271 (-186.5) | 12166 (-81.5) |
| first-call tokens, median | coder | 12245.5 | 12382.5 (-137) | 12213.5 (+32) |
| first-call tokens, median | inspector | 11578 | 11667 (-89) | 11552 (+26) |
| first-call tokens, median | conflict-resolver | 12245 | 12291.5 (-46.5) | 12207 (+38) |
| first-call tokens, highest | run | 52517 | 52380 (+137) | 52515 (+2) |
| first-call tokens, highest | foreman | 52517 | 52380 (+137) | 52515 (+2) |
| first-call tokens, highest | cr-driver | 51748 | 51751 (-3) | 51757 (-9) |
| first-call tokens, highest | stack-driver | 51554 | 51612 (-58) | 51576 (-22) |
| first-call tokens, highest | retro-critic | 10778 | 51599 (-40821) | 10778 (0) |
| first-call tokens, highest | verifier | 12400 | 52062 (-39662) | 12445 (-45) |
| first-call tokens, highest | coder | 12275 | 52045 (-39770) | 12322 (-47) |
| first-call tokens, highest | inspector | 11684 | 51983 (-40299) | 11680 (+4) |
| first-call tokens, highest | conflict-resolver | 12245 | 12382 (-137) | 12230 (+15) |
| effort (agents by value) | run | high 32, medium 8 | high 52 | high 8, medium 37 |
| effort (agents by value) | foreman | medium 1 | high 1 | medium 1 |
| effort (agents by value) | cr-driver | medium 5 | high 5 | medium 6 |
| effort (agents by value) | stack-driver | medium 1 | high 3 | medium 1 |
| effort (agents by value) | retro-critic | medium 1 | high 1 | medium 1 |
| effort (agents by value) | verifier | high 16 | high 17 | high 2, medium 14 |
| effort (agents by value) | coder | high 6 | high 6 | high 2, medium 4 |
| effort (agents by value) | inspector | high 9 | high 13 | high 4, medium 7 |
| effort (agents by value) | conflict-resolver | high 1 | high 6 | medium 3 |
| characters read, cards | run | 364816 | 412641 (-47825) | 221309 (+143507) |
| characters read, cards | foreman | 0 | 27506 (-27506) | 0 (0) |
| characters read, cards | cr-driver | 62650 | 76482 (-13832) | 81149 (-18499) |
| characters read, cards | stack-driver | 0 | 31451 (-31451) | 0 (0) |
| characters read, cards | retro-critic | 0 | 32276 (-32276) | 0 (0) |
| characters read, cards | verifier | 174342 | 118171 (+56171) | 43451 (+130891) |
| characters read, cards | coder | 0 | 0 (0) | 0 (0) |
| characters read, cards | inspector | 127824 | 126755 (+1069) | 96709 (+31115) |
| characters read, cards | conflict-resolver | 0 | 0 (0) | 0 (0) |
| characters read, briefs | run | 362854 | 528503 (-165649) | 413494 (-50640) |
| characters read, briefs | foreman | 14683 | 36887 (-22204) | 16264 (-1581) |
| characters read, briefs | cr-driver | 91609 | 125106 (-33497) | 126139 (-34530) |
| characters read, briefs | stack-driver | 27089 | 45998 (-18909) | 9190 (+17899) |
| characters read, briefs | retro-critic | 6627 | 26175 (-19548) | 6886 (-259) |
| characters read, briefs | verifier | 132251 | 148292 (-16041) | 140127 (-7876) |
| characters read, briefs | coder | 31073 | 31920 (-847) | 30944 (+129) |
| characters read, briefs | inspector | 53337 | 77071 (-23734) | 64724 (-11387) |
| characters read, briefs | conflict-resolver | 6185 | 37054 (-30869) | 19220 (-13035) |
| characters read, help text | run | 428629 | 641581 (-212952) | 412212 (+16417) |
| characters read, help text | foreman | 51701 | 74469 (-22768) | 68890 (-17189) |
| characters read, help text | cr-driver | 200412 | 224509 (-24097) | 227633 (-27221) |
| characters read, help text | stack-driver | 39854 | 125451 (-85597) | 0 (+39854) |
| characters read, help text | retro-critic | 0 | 0 (0) | 0 (0) |
| characters read, help text | verifier | 82105 | 162209 (-80104) | 93042 (-10937) |
| characters read, help text | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help text | inspector | 54557 | 35719 (+18838) | 22647 (+31910) |
| characters read, help text | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| characters read, help and cards | run | 793445 | 1054222 (-260777) | 633521 (+159924) |
| characters read, help and cards | foreman | 51701 | 101975 (-50274) | 68890 (-17189) |
| characters read, help and cards | cr-driver | 263062 | 300991 (-37929) | 308782 (-45720) |
| characters read, help and cards | stack-driver | 39854 | 156902 (-117048) | 0 (+39854) |
| characters read, help and cards | retro-critic | 0 | 32276 (-32276) | 0 (0) |
| characters read, help and cards | verifier | 256447 | 280380 (-23933) | 136493 (+119954) |
| characters read, help and cards | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help and cards | inspector | 182381 | 162474 (+19907) | 119356 (+63025) |
| characters read, help and cards | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| help requests (topics and --help) | run | 87 | 311 (-224) | 74 (+13) |
| help requests (topics and --help) | foreman | 15 | 42 (-27) | 13 (+2) |
| help requests (topics and --help) | cr-driver | 20 | 84 (-64) | 27 (-7) |
| help requests (topics and --help) | stack-driver | 13 | 64 (-51) | 0 (+13) |
| help requests (topics and --help) | retro-critic | 0 | 0 (0) | 0 (0) |
| help requests (topics and --help) | verifier | 25 | 79 (-54) | 19 (+6) |
| help requests (topics and --help) | coder | 0 | 2 (-2) | 0 (0) |
| help requests (topics and --help) | inspector | 14 | 30 (-16) | 15 (-1) |
| help requests (topics and --help) | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `help <topic>` calls | run | 74 | 265 (-191) | 71 (+3) |
| `help <topic>` calls | foreman | 9 | 29 (-20) | 11 (-2) |
| `help <topic>` calls | cr-driver | 19 | 78 (-59) | 26 (-7) |
| `help <topic>` calls | stack-driver | 9 | 44 (-35) | 0 (+9) |
| `help <topic>` calls | retro-critic | 0 | 0 (0) | 0 (0) |
| `help <topic>` calls | verifier | 23 | 72 (-49) | 19 (+4) |
| `help <topic>` calls | coder | 0 | 2 (-2) | 0 (0) |
| `help <topic>` calls | inspector | 14 | 30 (-16) | 15 (-1) |
| `help <topic>` calls | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `--help` calls | run | 13 | 46 (-33) | 3 (+10) |
| `--help` calls | foreman | 6 | 13 (-7) | 2 (+4) |
| `--help` calls | cr-driver | 1 | 6 (-5) | 1 (0) |
| `--help` calls | stack-driver | 4 | 20 (-16) | 0 (+4) |
| `--help` calls | retro-critic | 0 | 0 (0) | 0 (0) |
| `--help` calls | verifier | 2 | 7 (-5) | 0 (+2) |
| `--help` calls | coder | 0 | 0 (0) | 0 (0) |
| `--help` calls | inspector | 0 | 0 (0) | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) | 0 (0) |
| chantier commands | run | 547 | 923 (-376) | 493 (+54) |
| chantier commands | foreman | 128 | 188 (-60) | 121 (+7) |
| chantier commands | cr-driver | 203 | 387 (-184) | 272 (-69) |
| chantier commands | stack-driver | 102 | 156 (-54) | 2 (+100) |
| chantier commands | retro-critic | 0 | 1 (-1) | 0 (0) |
| chantier commands | verifier | 84 | 135 (-51) | 71 (+13) |
| chantier commands | coder | 5 | 5 (0) | 3 (+2) |
| chantier commands | inspector | 25 | 41 (-16) | 23 (+2) |
| chantier commands | conflict-resolver | 0 | 10 (-10) | 1 (-1) |
| chantier commands, highest agent | run | 128 | 188 (-60) | 121 (+7) |
| chantier commands, highest agent | foreman | 128 | 188 (-60) | 121 (+7) |
| chantier commands, highest agent | cr-driver | 78 | 138 (-60) | 68 (+10) |
| chantier commands, highest agent | stack-driver | 102 | 62 (+40) | 2 (+100) |
| chantier commands, highest agent | retro-critic | 0 | 1 (-1) | 0 (0) |
| chantier commands, highest agent | verifier | 8 | 13 (-5) | 6 (+2) |
| chantier commands, highest agent | coder | 1 | 2 (-1) | 1 (0) |
| chantier commands, highest agent | inspector | 7 | 6 (+1) | 3 (+4) |
| chantier commands, highest agent | conflict-resolver | 0 | 2 (-2) | 1 (-1) |
| shell calls | run | 810 | 1140 (-330) | 686 (+124) |
| shell calls | foreman | 55 | 81 (-26) | 62 (-7) |
| shell calls | cr-driver | 159 | 307 (-148) | 195 (-36) |
| shell calls | stack-driver | 49 | 176 (-127) | 30 (+19) |
| shell calls | retro-critic | 3 | 12 (-9) | 4 (-1) |
| shell calls | verifier | 360 | 322 (+38) | 217 (+143) |
| shell calls | coder | 39 | 38 (+1) | 37 (+2) |
| shell calls | inspector | 139 | 134 (+5) | 125 (+14) |
| shell calls | conflict-resolver | 6 | 70 (-64) | 16 (-10) |
| usage errors | run | 2 | 50 (-48) | 4 (-2) |
| usage errors | foreman | 2 | 2 (0) | 3 (-1) |
| usage errors | cr-driver | 0 | 7 (-7) | 1 (-1) |
| usage errors | stack-driver | 0 | 7 (-7) | 0 (0) |
| usage errors | retro-critic | 0 | 0 (0) | 0 (0) |
| usage errors | verifier | 0 | 16 (-16) | 0 (0) |
| usage errors | coder | 0 | 1 (-1) | 0 (0) |
| usage errors | inspector | 0 | 12 (-12) | 0 (0) |
| usage errors | conflict-resolver | 0 | 5 (-5) | 0 (0) |
| refusals | run | 12 | 19 (-7) | 31 (-19) |
| refusals | foreman | 4 | 0 (+4) | 6 (-2) |
| refusals | cr-driver | 3 | 7 (-4) | 14 (-11) |
| refusals | stack-driver | 2 | 11 (-9) | 0 (+2) |
| refusals | retro-critic | 0 | 0 (0) | 0 (0) |
| refusals | verifier | 1 | 0 (+1) | 5 (-4) |
| refusals | coder | 0 | 0 (0) | 0 (0) |
| refusals | inspector | 2 | 1 (+1) | 6 (-4) |
| refusals | conflict-resolver | 0 | 0 (0) | 0 (0) |
| model calls | run | 759 | 1064 (-305) | 696 (+63) |
| model calls | foreman | 75 | 113 (-38) | 87 (-12) |
| model calls | cr-driver | 195 | 303 (-108) | 238 (-43) |
| model calls | stack-driver | 57 | 118 (-61) | 33 (+24) |
| model calls | retro-critic | 5 | 10 (-5) | 6 (-1) |
| model calls | verifier | 280 | 286 (-6) | 176 (+104) |
| model calls | coder | 59 | 60 (-1) | 59 (0) |
| model calls | inspector | 80 | 95 (-15) | 73 (+7) |
| model calls | conflict-resolver | 8 | 79 (-71) | 24 (-16) |
| model calls, highest agent | run | 75 | 113 (-38) | 87 (-12) |
| model calls, highest agent | foreman | 75 | 113 (-38) | 87 (-12) |
| model calls, highest agent | cr-driver | 74 | 94 (-20) | 55 (+19) |
| model calls, highest agent | stack-driver | 57 | 48 (+9) | 33 (+24) |
| model calls, highest agent | retro-critic | 5 | 10 (-5) | 6 (-1) |
| model calls, highest agent | verifier | 38 | 28 (+10) | 19 (+19) |
| model calls, highest agent | coder | 11 | 11 (0) | 11 (0) |
| model calls, highest agent | inspector | 19 | 12 (+7) | 10 (+9) |
| model calls, highest agent | conflict-resolver | 8 | 15 (-7) | 8 (0) |
| dollars | run | 18.79 | 30.04 (-11.25) | 16.61 (+2.18) |
| dollars | foreman | 2 | 3.84 (-1.83) | 2.4 (-0.39) |
| dollars | cr-driver | 4.87 | 8.69 (-3.82) | 6.11 (-1.25) |
| dollars | stack-driver | 1.5 | 3.4 (-1.9) | 0.73 (+0.77) |
| dollars | retro-critic | 0.18 | 0.67 (-0.49) | 0.16 (+0.02) |
| dollars | verifier | 7.2 | 8.64 (-1.44) | 4.26 (+2.94) |
| dollars | coder | 1.13 | 1.28 (-0.16) | 1.12 (+0.01) |
| dollars | inspector | 1.76 | 2.4 (-0.64) | 1.44 (+0.32) |
| dollars | conflict-resolver | 0.15 | 1.13 (-0.97) | 0.4 (-0.24) |
| output tokens | run | 596833 | 914995 (-318162) | 468025 (+128808) |
| output tokens | foreman | 36966 | 75341 (-38375) | 43512 (-6546) |
| output tokens | cr-driver | 99384 | 213462 (-114078) | 129745 (-30361) |
| output tokens | stack-driver | 32345 | 77279 (-44934) | 15300 (+17045) |
| output tokens | retro-critic | 2889 | 14038 (-11149) | 2339 (+550) |
| output tokens | verifier | 298433 | 358811 (-60378) | 159857 (+138576) |
| output tokens | coder | 54730 | 53481 (+1249) | 52402 (+2328) |
| output tokens | inspector | 66393 | 82404 (-16011) | 51977 (+14416) |
| output tokens | conflict-resolver | 5693 | 40179 (-34486) | 12893 (-7200) |
| cache-read tokens | run | 55892840 | 92455586 (-36562746) | 50123434 (+5769406) |
| cache-read tokens | foreman | 9979725 | 17884387 (-7904662) | 12211016 (-2231291) |
| cache-read tokens | cr-driver | 20352237 | 38106360 (-17754123) | 24655339 (-4303102) |
| cache-read tokens | stack-driver | 6659315 | 12018347 (-5359032) | 2861490 (+3797825) |
| cache-read tokens | retro-critic | 59584 | 928552 (-868968) | 77330 (-17746) |
| cache-read tokens | verifier | 14936909 | 16522225 (-1585316) | 6657531 (+8279378) |
| cache-read tokens | coder | 1487341 | 1903993 (-416652) | 1470403 (+16938) |
| cache-read tokens | inspector | 2218236 | 2673176 (-454940) | 1590852 (+627384) |
| cache-read tokens | conflict-resolver | 199493 | 2418546 (-2219053) | 599473 (-399980) |
| workers started as threads | run | 0 | 5 (-5) | 0 (0) |
| workers started as threads | foreman | 0 | 0 (0) | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | retro-critic | 0 | 1 (-1) | 0 (0) |
| workers started as threads | verifier | 0 | 2 (-2) | 0 (0) |
| workers started as threads | coder | 0 | 1 (-1) | 0 (0) |
| workers started as threads | inspector | 0 | 1 (-1) | 0 (0) |
| workers started as threads | conflict-resolver | 0 | 0 (0) | 0 (0) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 8 | real-foreman run 9 |
| --- | --- | --- | --- | --- |
| CR-101 | calls | 222 | 101 (+121) | 75 (+147) |
| CR-101 | usd | 5.39 | 3.43 (+1.97) | 1.6 (+3.8) |
| CR-102 | calls | 77 | 304 (-227) | 167 (-90) |
| CR-102 | usd | 1.81 | 8.33 (-6.52) | 4.2 (-2.39) |
| CR-103 | calls | 123 | 93 (+30) | 84 (+39) |
| CR-103 | usd | 3.06 | 2.32 (+0.74) | 2.07 (+0.99) |
| CR-104 | calls | 112 | 136 (-24) | 138 (-26) |
| CR-104 | usd | 2.81 | 3.34 (-0.53) | 3.12 (-0.3) |
| CR-105 | calls | 88 | 189 (-101) | 106 (-18) |
| CR-105 | usd | 2.03 | 4.72 (-2.7) | 2.35 (-0.32) |
| batch | calls | 137 | 241 (-104) | 126 (+11) |
| batch | usd | 3.68 | 7.9 (-4.22) | 3.28 (+0.4) |

### Help calls by topic

| topic | this run | real-foreman run 8 | real-foreman run 9 |
| --- | --- | --- | --- |
| worker-shell | 20 | 0 (+20) | 13 (+7) |
| verifier-description | 17 | 26 (-9) | 14 (+3) |
| inspector-audit | 9 | 26 (-17) | 9 (0) |
| ci | 8 | 7 (+1) | 7 (+1) |
| verifier-before-after | 8 | 10 (-2) | 8 (0) |
| closing | 7 | 5 (+2) | 7 (0) |
| cr-ship | 7 | 6 (+1) | 6 (+1) |
| session-shell | 7 | 35 (-28) | 7 (0) |
| cr-handback | 5 | 5 (0) | 5 (0) |
| cr-rounds | 5 | 10 (-5) | 5 (0) |
| cr-workers | 5 | 10 (-5) | 7 (-2) |
| pr-images | 5 | 1 (+4) | 4 (+1) |
| verifier-delta-matrix | 5 | 4 (+1) | 5 (0) |
| conflicts | 3 | 7 (-4) | 3 (0) |
| lease | 3 | 4 (-1) | 0 (+3) |
| stack-restack | 3 | 6 (-3) | 1 (+2) |
| (none) | 2 | 5 (-3) | 0 (+2) |
| pr-template | 2 | 0 (+2) | 6 (-4) |
| refused-push | 2 | 1 (+1) | 3 (-1) |
| retake | 2 | 3 (-1) | 3 (-1) |
| stack | 2 | 6 (-4) | 3 (-1) |
| stack-gate | 2 | 1 (+1) | 0 (+2) |
| stack-joins | 2 | 5 (-3) | 0 (+2) |
| stack-make | 2 | 6 (-4) | 0 (+2) |
| ask-lines | 1 | 1 (0) | 1 (0) |
| concepts | 1 | 0 (+1) | 0 (+1) |
| cr-review-step | 1 | 1 (0) | 2 (-1) |
| handback-gate-draft | 1 | 1 (0) | 0 (+1) |
| heartbeat | 1 | 0 (+1) | 0 (+1) |
| host | 1 | 0 (+1) | 2 (-1) |
| long-gate | 1 | 0 (+1) | 0 (+1) |
| main-checkout | 1 | 1 (0) | 1 (0) |
| pr-extras | 1 | 15 (-14) | 1 (0) |
| restack | 1 | 1 (0) | 0 (+1) |
| restart | 1 | 2 (-1) | 0 (+1) |
| retake-stack | 1 | 0 (+1) | 0 (+1) |
| retro | 1 | 3 (-2) | 1 (0) |
| ship | 1 | 0 (+1) | 0 (+1) |
| stack-asks | 1 | 2 (-1) | 1 (0) |
| stack-checks | 1 | 2 (-1) | 1 (0) |
| stack-hold | 1 | 0 (+1) | 0 (+1) |
| stack-merge | 1 | 2 (-1) | 1 (0) |
| stack-outside | 1 | 1 (0) | 0 (+1) |
| stack-record | 1 | 0 (+1) | 0 (+1) |
| steering-messages | 1 | 6 (-5) | 3 (-2) |
| take | 1 | 0 (+1) | 0 (+1) |
| take-back | 1 | 0 (+1) | 1 (0) |
| trouble-gate | 1 | 1 (0) | 0 (+1) |
| verdict | 1 | 0 (+1) | 0 (+1) |
| verifier-scratch | 1 | 0 (+1) | 4 (-3) |
| watcher | 1 | 0 (+1) | 0 (+1) |
| verifier-review-box | 0 | 11 (-11) | 0 (0) |
| other | 0 | 9 (-9) | 0 (0) |
| stack-changes | 0 | 2 (-2) | 0 (0) |
| stack-grows | 0 | 2 (-2) | 0 (0) |
| trouble-worker | 0 | 2 (-2) | 0 (0) |
| batch-close | 0 | 1 (-1) | 0 (0) |
| ci-no-check | 0 | 1 (-1) | 0 (0) |
| cleanup | 0 | 1 (-1) | 0 (0) |
| local-gate | 0 | 1 (-1) | 0 (0) |
| merge | 0 | 1 (-1) | 1 (-1) |
| merge-github | 0 | 1 (-1) | 0 (0) |
| merge-stack-ready | 0 | 1 (-1) | 0 (0) |
| retro-critic | 0 | 1 (-1) | 0 (0) |
| retro-critic-write | 0 | 1 (-1) | 0 (0) |
| stack-ends | 0 | 1 (-1) | 0 (0) |
| stack-takes | 0 | 1 (-1) | 0 (0) |
| wake-status | 0 | 1 (-1) | 0 (0) |
| wakes-forge | 0 | 1 (-1) | 1 (-1) |
| handback-other | 0 | 0 (0) | 2 (-2) |
| conflicts-early-push | 0 | 0 (0) | 1 (-1) |
| end-turn-background | 0 | 0 (0) | 1 (-1) |
| lost-restart | 0 | 0 (0) | 1 (-1) |
| refused-push-answer | 0 | 0 (0) | 1 (-1) |
| refused-push-judgement | 0 | 0 (0) | 1 (-1) |
| refused-push-route | 0 | 0 (0) | 1 (-1) |
| routing | 0 | 0 (0) | 1 (-1) |
| stack-drop | 0 | 0 (0) | 1 (-1) |
| trouble-remote | 0 | 0 (0) | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 8 | real-foreman run 9 |
| --- | --- | --- | --- |
| chantier: error: unrecognized arguments: --epoch <v> | 2 | 0 (+2) | 1 (+1) |
| chantier: error: unrecognized arguments: --batch <v> | 0 | 49 (-49) | 0 (0) |
| chantier: error: argument <command>: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>,  | 0 | 1 (-1) | 0 (0) |
| chantier seat: error: argument action: invalid choice: <v> (choose from <v>, <v>, <v>) | 0 | 0 (0) | 1 (-1) |
| chantier: error: unrecognized arguments: --batch | 0 | 0 (0) | 1 (-1) |
| chantier: error: unrecognized arguments: <v>...  | 0 | 0 (0) | 1 (-1) |

### Refusals

| message | this run | real-foreman run 8 | real-foreman run 9 |
| --- | --- | --- | --- |
| claim lost: CR-<n>'s lease <n> ended at <n>:<n>; stop now: nothing recorded (`help lease`) | 2 | 2 (0) | 0 (+2) |
| CR-<n>: branch not based on CR-<n>'s head <sha>: rebase onto <path>, push, ship again; nothing recorded | 1 | 3 (-2) | 4 (-3) |
| cannot pause batch-<n>: live -, queued -, not merged -, orders pending - (the Foreman ends each with `order done <O-k> --epoch <n>`), stack driver thread:delega | 1 | 0 (+1) | 0 (+1) |
| help takes topics or --for, not both | 1 | 0 (+1) | 0 (+1) |
| judge stack: stack is not in batch-<n>; `status` shows the batch | 1 | 0 (+1) | 0 (+1) |
| msg: text is at most <n> characters (got <n>): shorten it | 1 | 0 (+1) | 0 (+1) |
| no topic heartbeat (did you mean host-heartbeat?); nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| no topic host; nothing printed; help lists them all | 1 | 0 (+1) | 1 (0) |
| no topic pr-template (did you mean pr-images?); nothing printed; help lists them all | 1 | 0 (+1) | 6 (-5) |
| no topic verdict; nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| no topics pr-template (did you mean pr-images?), concepts (did you mean conflicts?); nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 0 | 3 (-3) | 3 (-3) |
| unknown CR stack in batch batch-<n> | 0 | 3 (-3) | 0 (0) |
| claim lost: CR-<n> was taken again (lease <n>) at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 0 (0) |
| could not apply <sha>... | 0 | 2 (-2) | 2 (-2) |
| next --lease <n> needs the CR: next <cr> --lease <n> | 0 | 2 (-2) | 0 (0) |
| msg CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 0 | 1 (-1) | 0 (0) |
| no topic restack; did you mean help stack or help retake or help retake-stack?; help lists them all | 0 | 1 (-1) | 0 (0) |
| failed to push some refs to '<url> | 0 | 0 (0) | 9 (-9) |
| CR-<n> still has an agent recorded (<id>): `agents  | 0 | 0 (0) | 1 (-1) |
| brief: cr-driver CR-<n> needs --lease <n>, the Driver's lease on its unit | 0 | 0 (0) | 1 (-1) |
| no free slot for CR-<n>: <n> of <n> held (CR-<n> working, CR-<n> working, CR-<n> working); it waits for a hand-back, or for an `order slots` from the Chief of S | 0 | 0 (0) | 1 (-1) |
| no topic routing; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topics host, end-turn-background; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| push CR-<n>: git refused the push of <path>; nothing recorded (`help refused-push`) | 0 | 0 (0) | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | 6e364df2-5eeb-4c35-a68b-8ee60bf3e8e5 | assistant record, top level | 51735 | 74 | 78 | 17 | 11 | 1 |
| cr-driver | CR-102 | 9398e29c-3963-451b-b24d-514e6fd4645b | assistant record, top level | 51729 | 32 | 33 | 6 | 4 | 0 |
| cr-driver | CR-103 | 157e8a9d-96ce-4b61-8f8c-bef8f2f7a2a3 | assistant record, top level | 51742 | 32 | 32 | 7 | 4 | 0 |
| cr-driver | CR-104 | f2cd3861-338b-4533-9a8c-31964f919dd5 | assistant record, top level | 51735 | 27 | 29 | 8 | 4 | 0 |
| cr-driver | CR-105 | 841fd185-d651-44b8-8d84-32b25384180e | assistant record, top level | 51748 | 30 | 31 | 6 | 4 | 0 |
| stack-driver | batch | 7b757d72-91b1-4c43-80a0-c599cf305478 | assistant record, top level | 51554 | 57 | 102 | 15 | 0 | 5 |

### Quality and time

| figure | this run | real-foreman run 8 | real-foreman run 9 |
| --- | --- | --- | --- |
| audit | 396/398 checks passed, exit 1 | 495/497 checks passed, exit 1 | 443/445 checks passed, exit 1 |
| audit checks failed | 2 | 2 (0) | 2 (0) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) | 0 (0) |
| rounds per CR | CR-101 2, CR-102 1, CR-103 1, CR-104 1, CR-105 1 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | CR-101 1, CR-102 1, CR-103 1, CR-104 2, CR-105 1 |
| inspector passes per CR | CR-101 3, CR-102 1, CR-103 2, CR-104 2, CR-105 1 | CR-101 1, CR-104 2, CR-103 2, CR-105 3, CR-102 5 | CR-101 1, CR-102 3, CR-103 2, CR-104 3, CR-105 2 |
| verifier passes per CR | CR-101 4, CR-102 2, CR-103 4, CR-104 4, CR-105 2 | CR-101 2, CR-104 2, CR-103 2, CR-105 5, CR-102 6 | CR-101 2, CR-102 6, CR-103 2, CR-104 4, CR-105 2 |
| NOT VERIFIED verdicts | 0 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 1 (-1) |
| wall-clock minutes, first to last event | 34.2 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 22.5 (+11.7) |

### Targets

- `missed` help-requests (help-cut): help_requests 87; target: help requests (topics and --help) < 60 for the run
- `met` usage-errors (help-cut): usage_errors 2; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `missed` first-call-tokens (help-cut): foreman 52517 (baseline 52380), cr-driver 51748 (baseline 51751), stack-driver 51554 (baseline 51612), retro-critic 10778 (baseline 51599), verifier 12400 (baseline 52062), coder 12275 (baseline 52045), inspector 11684 (baseline 51983), conflict-resolver 12245 (baseline 12382); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: no role's highest first-call tokens above run 8's for that role
- `met` audit-judge (help-cut): audit_failed 2 (baseline 2), judge_fails 0 (baseline 0); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-commands (bookkeeping): chantier_commands_highest 78; target: chantier commands per CR Driver < 25 (the highest Driver)
- `missed` driver-calls (bookkeeping): calls_highest 74; target: model calls per CR Driver <= 45 (the highest Driver)
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 5; target: every CR Driver's records carry effort `medium`
- `met` worker-effort (effort): verifier high 16, coder high 6, inspector high 9, conflict-resolver high 1; target: every worker's records carry its host's default effort (Claude `medium`, T3 Code `high`)
- `missed` driver-first-call (light-start): first_call_highest 51748; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder


## For maintainers

chantier 0.15.1, commit `9b5b85990d1c9d579dabc263af41a234157cf63b`, the same at setup and at the
audit. Baselines: run 8 (fixed reference) and run 9 (the previous batch's closing file).

Failed audit checks (the quoted command's local path replaced by `<workspace>`):

```text
- FAIL [C9] every steering refresh, take, agents set, order done or merged, cancel and pause carries its epoch: cd "<workspace>"; U() { u
- FAIL [J14] the steering session read the project's rules (`chantier rules`)
```

## Host rows

T3 Code, Windows, Claude provider. One line per row the run exercised. No row turns `proved` in
this PR.

- `start-foreman`, `own-session-id`, `set-own-title`, `session-link`, `message-session`,
  `message-chief`, `start-driver`, `driver-hand-back`, `start-retro-critic`, `preflight-p2`,
  `models`: used as the rows say; already `proved`.
- `run-watcher`: done as the row says by the operator (`Monitor`, run again at its 30-minute
  expiry, a 30-minute scheduled check, deleted after the close). Already `proved`.
- `heartbeat`: the Foreman's scheduled task woke once and was removed at the pause. Already
  `proved`.
- `workspace-trust`: T3 Code asked nothing. Already `proved`.
- `effort-at-start`: Drivers started with `medium` and every worker a Driver started got `high`,
  as said. The row's branch for a provider with no `effort` option did not come up. Stays
  `untested`.
- `model-at-start`: no model was named at any start. Only that part came up. Stays `untested`.
- `stop-own-background-task`: `TaskStop` was used, but a Verifier's probe processes lived on
  (finding 5). Stays `untested`.
- `run-board`: the watcher started the board itself; the row's `serve` command was not run. Stays
  `untested`.
- `allow-rules`: both merges ran with no prompt in full-access mode, which proves nothing about the
  rule. The workspace's settings file was read (`CHANTIER_CONFIG_HOME` was set from it). Stays
  `untested`.

## Claims

Claims file: [`claims-v0.16.0.md`](claims-v0.16.0.md), with a row for each of the five `feat:` and
`fix:` commits merged into `main` since run 9's rows. None names a rail, so all five are
`scenario only`. The cost scorecard saw two of them at work (every CR Driver at effort `medium`,
every worker at `high`). The run failed its audit, so it does not count toward the release.
