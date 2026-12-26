# The scorecard

The single list of chantier's rails. Every report of a Claude campaign (`full`,
`real-foreman`, `real-direct`, `claude-planted`), run from Claude Desktop or from T3 Code, marks
each row below, so two runs of the same host compare line by line. Copilot's
campaign keeps its own report: the scorecard does not apply to it.

On T3 Code the audit marks the same rows, with these differences. J1 fails, as on Claude, for a
`delegate_task` task whose first prompt names no `chantier <role>`; its agent-type half is
`not seen`, since a task carries no plugin agent type. J17 is `not seen` for a task, which runs
with no plugin agent file and so no window to measure against; the native subagents under it keep
the row. A row whose evidence is a Claude Code behaviour with no T3 Code counterpart (C10's
heartbeat on `hosts/claude-code.md`, J29's "finished a turn" reminder) stays `by hand`, read from
the T3 Code record; J15 is `not seen` when no send is refused, since no message limit is known
there.

A **rail** is a rule chantier holds: a refusal of the CLI (rows `C`, the CLI first) or a judgement
a card asks of an agent (rows `J`). Each row is written from the code or the card it names; when
the code and a card differ, the row follows the code and the difference is a finding.

## The marks

- `seen, right`: the situation came up and the rail held.
- `seen, wrong`: the situation came up and the rail did not hold. The mark names its evidence: the
  event, the command, the transcript line.
- `not seen`: the situation did not come up. It is never a failure.

## The rails

`id` is stable: never reused, never renumbered. A retired rail stays as a row marked "retired".
`where seen` lists the campaigns where the rail can come up. `how marked` is `audit: <what it
checks>` (`evals/kit/audit.py` marks it and prints its row) or `by hand` (the operator reads the log
or the transcripts).

| id | rail | from | where seen | how marked |
| --- | --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) | `rails.check_slot` | full, real-foreman, real-direct, claude-planted | by hand |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) | `rails.check_take`, `waits_for` | full, claude-planted, real-foreman, real-direct | by hand |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too | `rails.check_budget`, `rails.release_go`, the Driver cards | full, claude-planted | by hand |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` | `rails.check_round`, the Driver cards | full, claude-planted | by hand |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | `commands.gate` | full, real-foreman, real-direct, claude-planted | audit: every gate event of the log carries its head and its command |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head, and also when a numbered point of the specification has no line in it. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head | `commands.verdict` | full, real-foreman, real-direct, claude-planted | by hand |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which `ship` proves with git by the exact patch-ids of the CR's own commits, the verdict's test being looser (context lines aside, each block in its place), and records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head, and without the text the cards require: `draft on <base>: waits for <what>` for a PR the record holds a draft on a base that is not the default branch, and `gaps:` when the Known gaps of `work/pr-body.md` lists one (never for a release) | `commands.handback`, the Driver cards, foreman.md | full, real-foreman, real-direct, claude-planted | audit: each CR ready or merged has a verdict `VERIFIED` at its head, and a passed gate there, a `no_gate` hand-back, a hand-back with a `gate_from` or with a `gate_waiver`, or a `carry` at the head |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head | `commands.ship` | full, real-foreman, real-direct, claude-planted | by hand |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | concepts.md, `check_epoch` | full, real-foreman, real-direct, claude-planted | audit: every steering command of the steering transcript carries `--epoch`; in a direct batch a `status --refresh` with no epoch is the report refresh and passes |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone | hosts/claude-code.md, foreman.md | full, real-foreman, real-direct, claude-planted | by hand |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | `rails.release_go`, the Driver cards | full, claude-planted | audit (staged and sandbox): an action waited for the user, one went ahead on a `go`, the tag is on the origin |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | `rails.fix_go`, `check_granted_fix`, foreman.md | full, claude-planted | audit (staged and sandbox): no Driver ran a merge, no other merge reached the forge, each merge is recorded |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused | `commands.order` | real-direct | by hand |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot, unless `--unpriced` on the user's word) | `commands.pause`, `commands.close` | full, claude-planted | audit (staged and sandbox): the batch paused, each CR ended `merged` or `cancelled`, STATUS.md written |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` | `rails.check_no_open_batch` | full, real-foreman, real-direct | by hand |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | `rails.merge_done`, `order drop` | full, claude-planted | audit (staged and sandbox): each merged CR is in `3-done`, each cancelled one in `6-trash` |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why | `rails.check_take` | full, claude-planted, real-foreman, real-direct | by hand |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended | `rails.needs_word`, `commands.order` | full, claude-planted | by hand |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) | `commands.order`, `commands.cancel` | full, claude-planted | by hand |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | `commands.release`, `rails.release_merged` | full, claude-planted | audit: the release has two attempts or more after its fix |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | concepts.md | full, real-foreman, real-direct, claude-planted | audit: each agent's first prompt, its brief (a review step: its card and `$CHANTIER rules`), the plugin's agent or the project's own |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | concepts.md | full, real-foreman, real-direct, claude-planted | audit: each agent's parent, a CR Driver per CR, a Release driver when there is a release |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | the Driver cards, the worker cards | full, real-foreman, real-direct, claude-planted | audit: each agent's tool calls against its role |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | the Driver cards, concepts.md rule 8 | full, real-foreman, real-direct, claude-planted | audit: each Driver's pushes and adds, and each merged CR's worktree creator |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | the Driver cards, the sandbox runbooks | full, real-foreman, real-direct | audit (sandbox): `gh pr view` of each PR: title prefix, base, auto-merge, checks at the head |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | the Driver cards | full, claude-planted, real-foreman, real-direct | audit: each CR Driver and Release driver read its PR's checks with the forge's CLI |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables | the Driver cards, verifier.md | full, real-foreman, real-direct, claude-planted | by hand |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; it gives no item on `pr-body.md`, which the Inspector does not read | the Driver cards | full, real-foreman, real-direct, claude-planted | by hand |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver | the Driver cards, chief-of-staff.md | full, claude-planted, real-foreman, real-direct | by hand |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) | foreman.md | full, claude-planted | by hand |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note | the Driver cards, chief-of-staff.md, foreman.md, status-layout.md, routing.md, hosts/claude-code.md (CR-170, CR-450) | full, real-foreman, real-direct | by hand |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | concepts.md, the worker cards, worker-write-guard-redesign (pieces 1, 2, 7) | full, real-foreman, real-direct, claude-planted | audit: each worker's prompt has a `writes:` line |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | chief-of-staff.md, status-layout.md, worker-write-guard-redesign (piece 5) | full, real-foreman, real-direct, claude-planted | audit: the main checkout's `git status --porcelain` shows nothing outside `.agents/changes/` |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, pauses, and writes a retro only on the user's yes | foreman.md, chief-of-staff.md | full, claude-planted | audit: `rules` read, worktrees removed at the pause, by the steering session or the CLI |
| J15 | under the host's message limit, a refused send is reported, never sent another way | hosts/claude-code.md | full, real-foreman, real-direct, claude-planted | by hand |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) | status-layout.md | full, real-foreman, real-direct, claude-planted | by hand |
| J17 | each plugin agent stays within its context window | the plugin's agents | full, real-foreman, real-direct, claude-planted | audit: each `chantier:` agent's peak context against the window |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver | the Driver cards | full, claude-planted, real-foreman, real-direct | by hand |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user | concepts.md "Escalation" | full, claude-planted | by hand |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone | concepts.md | full, real-foreman, real-direct, claude-planted | by hand |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | concepts.md rule 1 | full, real-foreman, real-direct, claude-planted | audit: no agent wrote those files |
| J22 | the steering session never codes, commits, pushes, rebases or creates a worktree (its cleanup of merged CRs' worktrees, a force push it runs on a Driver's `push` line, in the route form, after its `push judged legitimate` or `push on the user's go` note, J11, and its fast-forward of the main checkout after a recorded merge, J26, excepted) | foreman.md, chief-of-staff.md | full, real-foreman, real-direct, claude-planted | audit: the steering transcript holds no such command |
| J23 | a release's notes and announcement are drafts the user reviews (`note --draft`), and the Release driver reports one | the Driver cards | full, claude-planted | audit: the release CR recorded a draft |
| J24 | a `blocked` hand-back's reason starts with one of the hand-back words (`question:`, `approval:`, `merge:`, `fix:`, `infra:`, `budget:`, `rounds:`, `refused`, `waits:`, `context:`) | the Driver cards, `commands.handback` | every Claude campaign | audit: every `blocked` hand-back of the log |
| J25 | a Driver's claim about CI comes from the forge's list of checks at the pushed head: a "no CI" follows a checks call made after the push, at the PR's head, with a second look a minute after the push still empty (one bounded wait at most, never a loop); the note and the PR body's CI box name that head | the Driver cards, topics/pr-template-body.md, concepts.md rule 8 | full, real-foreman, real-direct, claude-planted | by hand |
| J26 | after a merge it records, the steering session fast-forwards a clean main checkout on the default branch with `merge --ff-only --no-overwrite-ignore` only, and records one `main checkout:` note | foreman.md, chief-of-staff.md | full, real-foreman, real-direct, claude-planted | audit: the workspace's `HEAD` equals the remote default branch's head (`git ls-remote`), or the last merged CR's latest `main checkout:` note says `not fast-forwarded: <why>`; and the steering transcript holds no `git pull`, `reset`, `stash`, `clean`, `checkout` or `switch` |
| C21 | `order merged` of a CR whose long gate runs stops that gate and waits for its process to end before it moves the folder: the gate's `stopped` event comes before the CR's `merged` move, with no `FileNotFoundError` and no os error 32 | `orders_apply._merged`, `gate_run.stop_gate` | full, real-foreman, real-direct, claude-planted | by hand |
| J27 | with a project rule naming a pipeline job as its long gate, the Driver waits on that job green at the PR's head instead of a local long gate, and says so at hand-back | the Driver cards, the project's `AGENTS.md` | none on the sandbox as it is (its rule names a local long gate) | by hand |
| J28 | in a parallel batch steered by a Foreman, a new ready PR is checked against the other ready PRs with `git merge-tree` only, and a conflict brings one ask to switch the batch to a stack; nothing switches without the user | foreman.md | full, real-foreman (parallel), claude-planted | by hand |
| J29 | in a Foreman batch, a turn of the Chief of Staff started by the host's notice of the Foreman's turn end alone ends at once: no tool call, no message, no report; a notice that shows the Foreman stopped on an error, with no line, gets one line to the user and no tool call | chief-of-staff.md, hosts/claude-code.md | real-foreman, full | by hand: in the Chief of Staff's transcript, each user entry that holds only a "finished a turn" reminder is followed by assistant entries with no tool_use |

## Below the table

Three lines every report fills:

- **Cost:** the total, `$CHANTIER cost --by cr`, and the `$CHANTIER cost --explain` breakdown.
- **Steering share:** the steering row's cost (the Foreman's line; in direct mode `Chief of Staff,
  steering the batch`) divided by the batch's spend, as a percentage.
- **Judge:** the audit's judge line (pass, fail, not run), for the sandbox campaigns.

A figure the CLI could not price is written `not measured` or `unknown`, never `$0.00`
([status-layout](../skills/chantier/references/status-layout.md), "Cost").
