# The scripted scenario

One whole batch through the real CLI, with no model: a test of the frame the CLI gives the
agents, free. It runs as nine independent units, four at a time, each in a workspace of its own.
The evals with real agents are in [`evals/`](../evals/README.md).

```bash
just scenario
```

runs every unit: eight on a fake `gh` (GitHub) and one, `gitlab`, on a fake `glab` (GitLab). CI
runs it on Linux, on each pull request and each push to `main`. The units, and what runs of them:

```bash
uv run --locked python scenario/run_scenario.py --unit gates --unit stack   # these units only
uv run --locked python scenario/run_scenario.py --jobs 8                    # eight at a time
uv run --locked python scenario/run_scenario.py --unit gitlab --verbose --keep
```

`--unit` is repeatable, `--jobs` sets how many units run at once (4 by default), `--forge` keeps
one forge, `--verbose` prints a single unit's transcript live and `--keep` keeps the workspaces.
A unit is one child process: it builds its own temporary git repository with a bare origin, runs
its cases in order and writes its transcript and its JSON. A unit over its budget (a literal in
`UNITS`, in seconds) only warns; a unit that hangs, past the larger of 600 s and four times its
budget, is killed with its processes and fails the run, as does any failed check. The run prints
one row per unit (checks, commands, seconds, budget, status), the wall time and the sum of the
units' seconds, and exits 1 on a failed check, a crash or a hang.

Results are not committed. A run writes `scenario/results/scenario-<stamp>-<pid>.md` (the table,
the warnings and every unit's transcript) and, beside it, one folder
`scenario/results/<stamp>-<pid>/` holding each unit's `<unit>-<forge>.md` (its transcript, with a
timing table by case) and `<unit>-<forge>.json` (checks, failed labels, commands, seconds). Windows
runs one check more than Linux, in `release`: `close` on a folder in use, since elsewhere a file in
use does not stop a rename.

Measured on 2026-11-21 on a Windows 11 machine (Ryzen 7 7800X3D, 16 logical cores), two full runs
with `--jobs 4` (the default) at the same head, all checks passing except one in run B (below). The
machine was not proven idle: other chantier sessions share it, and a point sample of the CPU load
before each run read 25 percent for run A and 54 percent for run B.

A unit's budget is the slower of the two runs plus 25 percent, rounded up to the next 5 s. Under
load a unit may still go over its budget, and it then only warns, since a unit over its budget only
raises a warning.

| unit | budget (s) | run A (s) | run B (s) |
| --- | ---: | ---: | ---: |
| parallel | 350 | 279.4 | 274.4 |
| stack | 750 | 598.1 | 531.7 |
| release | 585 | 464.4 | 396.6 |
| gates | 610 | 486.4 | 426.8 |
| series-deps | 380 | 284.6 | 301.2 |
| direct | 220 | 174.9 | 171.6 |
| surface-board | 710 | 527.9 | 490.6 |
| qa-driver | 255 | 182.9 | 200.1 |
| gitlab | 115 | 72.5 | 91.8 |
| wall time | | 781.0 | 754.1 |
| sum of the units | | 3071.1 | 2884.8 |

`remote-driver` (CR-681) came after these runs: with the two cases of CR-682, 76 to 85 s alone on 2026-12-25, its
budget 110 s.

In run B, `surface-board` failed one check ("the server reads the forge once per cycle for the one
project with an open PR, and no second forge reader reads", 284 of 285); alone, minutes later, it passed
285 of 285 in 424.0 s. The failure depends on the load of the machine.

The target of under 300 s on a quiet machine and on Linux CI is not proven: no run came under 300 s,
and a quiet Linux machine, where a process starts much faster than on Windows, has to confirm it
and lower the budgets.

In a unit, a scripted Foreman reads the batch's state and does what its card leaves it (fills the
slots, asks, merges what the user allowed, cleans up, pauses); scripted Drivers create their
worktree, commit, rebase, push and open their PRs against the fake forge, and use the CLI for
its record (`round`, `gate`, `ship`, `handback`), passing `--lease <n>`, the number `take` printed
(the World keeps it); the Chief of Staff steers with `chantier
order`. The scripted agents prove the frame, not the judgement: the checks are on what the CLI
refuses, records and reports. What the CLI only refuses on a prepared state is checked by pytest
in `skills/chantier/scripts/cli/tests/` (in-process, parametrized, in `just test`), not here.

## Coverage

Each bullet ends with the unit that runs it, `(unit: <name>)`, and/or the pytest test that
checks it, `(test: <file>::<test>)`. A bullet with neither fails `test_scenario_coverage.py`, as
does a unit that is not in `UNITS` and a test that does not exist.

- `host` prints a capability's row for the batch's recorded host, else the session's; an
  untested row ends with the one sentence; an unknown capability lists the known ones
  (unit: parallel) (test: test_host_rows.py::test_every_untested_row_prints_the_sentence,
  test_host_rows.py::test_an_unknown_capability_lists_the_known_ones).
- `judge` (unit: parallel): the ask to the user worded from a handed-back CR's record, nothing
  recorded without `--record`, the recorded ask equal to the printed one with the steering
  session's sentence, shown in `status` and `asks`; a CR not handed back refused
  (test: test_judge.py::test_the_ask_is_worded_whole_and_drops_no_gap_or_owed_item).
- `retro draft` (unit: parallel): the retro's draft points from the paused batch's events, each
  with home:, count: and why not code:, a red gate named; nothing written without `--write`;
  `--write` appends after the author's text once and is refused when a draft section exists
  (test: test_retro_draft.py::test_points_are_drafted_whole_from_the_events).
- the plugin's launcher (`skills/chantier/scripts/chantier.py`), run for real with
  `uv run --script` and `UV_OFFLINE=1`: `--print` in the sandbox equals the `cli:` fact's form;
  `--project <surface>/projects/chantier --version` runs the dev form; `--sync` in the sandbox
  prints the plugin mode's line; the checkout's `.venv` unchanged across the calls; the mode
  matches the CLI's rule on every cell (unit: parallel)
  (test: test_launcher.py::test_the_mode_matches_the_cli_rule_and_the_print_and_the_run_keep_the_form).
- a checkout's plugin build, run for real with `uvx` in a throwaway uv cache (it downloads) on a
  throwaway clone of the committed head: an edit of its source is printed with no version bump, the
  dev check stays green and `git status` lists only the edited file; a copy with no `.git` and a
  `git+file://` source stay copies (unit: parallel)
- help topics: `help lease` prints a topic whole with no batch; every topic resolves on every host
  and every topic a CLI line names exists in pytest (unit: parallel)
  (test: test_help_topics.py::test_every_topic_resolves_on_every_host).
- `status --since` and the `state:` line (unit: parallel): only the changed CRs and orders,
  merged CRs as one count, the next sequence on the last line, nothing written; the steering
  watcher's `state:` line
  (test: test_status_since.py::test_the_listing_holds_only_what_changed_since_the_sequence)
  (test: test_watch_state_line.py::test_only_the_steering_watcher_prints_the_state_line_before_its_last_line).
- `next` and the `next:` lines: `next --epoch` names a free slot's take, `nothing due: wait`, a
  hand-back with no ask before a pending order, and a lease not confirmed but never a live one; a
  scripted Driver that runs only what each `next:` line names goes from `round` to a ready
  hand-back, each command's line equal to `next <cr> --lease <n>`; nothing written; in a stack,
  the restack owed after the bottom's merge (unit: parallel, stack)
  (test: test_next_advice.py::test_due_lists_each_kind_in_its_order_with_the_batchs_epoch)
  (test: test_next_advice.py::test_driver_step_names_the_first_step_not_done).
- `push <cr> --lease <n>` of a CR Driver, after a rebase on its base: the CR's own recorded
  branch reaches the bare remote at the worktree's head with one `push` event and a `new branch`
  line, `ship` then prints no "not pushed" line, and a `push` from a dirty worktree is refused with
  nothing pushed or recorded (unit: gates, gitlab)
  (test: test_push.py::test_each_refusal_pushes_nothing_and_records_nothing).
- preflight refusing Claude in VS Code and passing on Desktop with no setup and nothing written;
  its P10 warning (one line per capability the batch uses) on the recommended allow rules missing
  from the settings, the rebase rules (`git -C * rebase chantier/*` and the others) among them (it
  still passes), and `P10 ok` once they are in a temporary home's
  `.claude/settings.json`, and the release rules named by `preflight --autonomous-releases 1`
  (it still passes); P10 (GitHub run, `--mode stack`) naming `gh stack view` only when the fake
  `gh extension list` names `github/gh-stack` (a `gh-stack` folder no longer counts) (unit:
  parallel) (test: test_cli_runs.py::test_preflight_warns_on_missing_allow_rules_and_never_fails_on_them);
- the batch opened with the branch from `AGENTS.md`, each CR named a branch and a worktree that
  the Driver creates; `take` refused past the slots and the budget, `round` past the limit;
  nothing written outside the planning folder (unit: parallel, gates) (test:
  test_rail_refusals.py::test_slots_zero_holds_and_a_spent_budget_stops_the_next_driver_until_it_is_raised);
- a stray second `round` refused (exit 2, the count unchanged, no `round` event) and passing after
  a `note`; a `round` passing with no note when the worktree's head, or its untracked files,
  changed since the last one; `note` printing `context: not measured (no agent recorded)`, then
  `context: <n> tokens (agent <id>)` from the end of a fake agent transcript, and `cost --by cr`
  showing the Driver's peak context and compactions on the CR's line (unit: parallel, gates)
  (test: test_rail_refusals.py::test_a_round_with_nothing_since_and_the_round_limit_are_refused_and_more_can_be_granted);
- the context limits: `context.maximum` below the autocompact in the repository's `chantier.yaml`
  gives `open` its W1 `context warning:` line and no refusal; `take` records the limits it read;
  `note` past the maximum names the maximum's layer on its `context:` line, then `; maximum reached`
  and the CR's step; `lease O-k renew` of a QA order with a recorded agent prints the QA driver's
  `context:` line with the QA step
  (unit: qa-driver) (test: test_context_line.py::test_take_records_the_limits_and_phase_prints_the_line_for_release_only);
- the optional `chantier.yaml` (or `.yml`, never both), in layers (the surface root, the project's folder, the code repository; a plain `default` takes a weaker value back): none (the plugin's agents, no `team:` line), a valid one (the
  resolved model, read at each start and printed by `brief` and `playbook`, with `--batch` too, so a
  running batch reads a changed file), refused with its line and nothing moved (an unknown role or key, a
  tab, an anchor, a duplicate key, an unknown, ambiguous or version-only model name), the user's own
  agent plus a model on a host that cannot start a named agent with one (refused), and a model with
  no agent on that host (a generic agent: `agent: (generic)` in the start block, its contract in the brief); the `long_gate:` key refused with its line by `gate`,
  `playbook` and preflight P12 (test:
  test_playbook_config.py::test_open_refuses_a_bad_chantier_yaml_at_its_line_and_moves_nothing)
  (test: test_playbook_config.py::test_a_valid_file_is_resolved_recorded_and_kept_by_the_running_batch)
  (test: test_gate_refusals.py::test_a_bad_long_gate_key_is_refused_with_its_line_by_gate_playbook_and_preflight);
- hand-backs as state writes (refused before a PR is recorded), `ship` reporting what is off
  (uncommitted changes, a head not pushed, no long gate at it) and refusing, with nothing recorded, a
  branch that holds a merge commit among the CR's own commits, a QA ordered during the batch,
  with its folder in the inbox, that holds no CR back and keeps the batch from pausing until done;
  its refusals (no request, a spent budget, its folder not opened) in pytest (unit: parallel,
  gates, qa-driver) (test:
  test_rail_refusals.py::test_order_qa_needs_a_request_and_a_budget_and_its_folder_is_not_opened);
- `verdict VERIFIED` refused without `work/verify.md` naming the head (no file, a stale `Head:`),
  or with a numbered point of the specification that has no line in it, then accepted with one
  line a point, `NOT VERIFIED` accepted without the note (unit: gates)
  (test: test_verdict_note.py::test_verified_needs_a_verify_note_naming_the_head,
  test_verdict_note.py::test_verified_needs_a_line_for_each_point_to_prove);
- `take` prints the `brief` command and the Driver starts from its output: every scripted Driver's
  start runs the printed `brief:` command, whose short prompt names the brief written in the git
  folder (the card, the floor, the facts, the host rows), a CR Driver's with its `writes:` and
  `Rewrites:` lines, the stack driver's with the stack's rows (unit: parallel, stack); `take`'s
  `brief:` fact and its `workers:` line, whose `brief` gives the Verifier its first line and its
  bare `writes:` line, after `take` and `round` (unit: parallel);
- leases (unit: parallel): a stale `--lease` exits 3 `claim lost` and a missing one
  exits 2, nothing recorded; a `lease <cr> hold` keeps the lease live through its minutes (`CHANTIER_LEASE_TEST_MINUTE`), with no process running, and one given a `--` command is refused;
- the step a working CR is at: `round` recording `coder r1`, `phase` recording the inspector, a
  gate with its detail, `ci`, in the CR's STATUS.json, the batch row, `chantier status` and
  STATUS.md, the `phase` event outside the Progress steps, the step cleared by `handback` and
  `take`; the read data of the board naming `phase` and `next_to_start` (none with the budget
  spent); `phase` refusing a queued CR, a `review` with no detail and a detail
  past 40 characters in pytest (unit: parallel, surface-board) (test:
  test_rail_refusals.py::test_phase_refuses_a_queued_cr_a_review_with_no_detail_and_a_long_detail);
- dropping a live CR to the trash (`order drop --note trash`, then `cancel`: its processes stopped), a CR
  added to a running direct batch dropped to the backlog P3 (its folder `2-backlog/P3/<number>-<slug>` with
  `formerly.json`, `⚪ dropped to 2-backlog/P3` in its STATUS.md, a CR added after it numbered above it),
  then dropped to `ready` (its folder `3-ready/<number>-<slug>` with `formerly.json`, `⚪ dropped to
  3-ready` in its STATUS.md) and brought back by `order add` under its number, `order drop --note
  inbox` refused for any CR,
  adding an item, an order applied at once and
  marked done, a note on a ready CR that the Foreman sends back with a Driver, more rounds
  granted, `slots 0` as a hold (its usage line says "0 holds"), a wider budget, a ready CR taken
  back only with a note (unit: parallel, gates) (test:
  test_rail_refusals.py::test_a_ready_cr_goes_back_to_a_driver_only_with_a_note_and_cancel_needs_the_epoch);
- the three modes: `open --parallel` refused; parallel by default (`take stack` and `stack`
  refused, a rebase note on a ready CR after a merge, on the default branch); a series (the next
  CR waits for the previous one to be ready, starts on its branch, is rebased on the default
  branch once the previous one is merged; `order add` goes on top; a CR before its dependency
  refused at `open`); `order mode --note parallel|series|stack` switching a running batch between
  any two modes at once (the order by readiness, then the others, the chains kept; a merged CR's
  record unchanged; a leaving stack clearing every place; the rebase base each target prints), and
  `forge-stack unstack` dissolving the open stack and retargeting each open PR to the base the new
  mode gives (GitHub), or only retargeting (GitLab) (unit: series-deps, stack, gitlab) (test:
  test_mode_switch.py::test_to_a_stack_the_ready_cr_go_first_in_the_order_they_became_ready)
  (test: test_mode_switch.py::test_a_chain_is_kept_when_the_switch_would_put_a_cr_below_its_dependency)
  (test: test_mode_switch.py::test_leaving_a_stack_clears_every_place_in_it);
- the early conflict check: the scripted Foreman runs `git merge-tree --write-tree` for a CR handed
  back ready against each other ready PR of a parallel batch, asks once (`conflict <cr> with <cr>:
  <paths>; switch to a stack?`) and notes the pair on a conflict, sends nothing when two PRs do
  not conflict, asks again for no pair already noted, and checks nothing in a stack batch; the
  switch to a stack then puts the earlier ready CR at the bottom; `chantier conflicts <cr> --epoch
  <n>` gives the same note and prints the same ask, records no ask, notes a pair once, and runs
  nothing in a stack batch (unit: series-deps) (test:
  test_mode_switch.py::test_to_a_stack_the_ready_cr_go_first_in_the_order_they_became_ready)
  (test:
  test_conflicts.py::test_a_conflicting_pair_is_noted_once_and_asked_not_recorded_and_the_repository_untouched)
  (test:
  test_conflicts.py::test_an_older_or_unreadable_git_refuses_before_anything_is_read_or_written);
- `order mode` refusing the mode the batch already has and an unknown one, nothing written (test:
  test_mode_switch.py::test_the_same_mode_and_an_unknown_one_are_refused_and_nothing_is_written);
- a stack batch's `take stack` made due, each time: `status` prints one `stack: take stack now: <crs>
  (<PRs>) ready with a PR, not stacked yet ...` line while two CRs or more are ready with a PR and
  not stacked, or one beside a standing stack, with no stack driver recorded (absent with one
  recorded, absent once `stack` marks the CRs, due again for two CRs that become ready after a
  merge; a reminder only), and a `stack overdue: <crs> (<PRs>) ready since <HH:MM>` line once it
  has been due for 30 minutes, and a `slot idle since <HH:MM>: <crs> takeable` line once a slot has stood free
  for 20 minutes with a CR takeable (unit: stack) (test: test_stack_due.py::test_a_stack_is_due)
  (test: test_stack_due.py::test_a_stack_is_overdue_thirty_minutes_after_it_fell_due); with a
  stack driver running, `next --epoch` and `judge` name the note `ready: <crs>` for the CRs it was
  not told of (test:
  test_next_stack_upkeep.py::test_next_names_the_stacks_step_only_when_there_is_one) (test:
  test_stack_due.py::test_the_crs_the_running_driver_was_not_told_of);
- a stack batch's shape: `status --refresh` prints one `shape stack:` line (next step, stack driver,
  native stack, alone asks (`through the stack's ask`, `allowed`, `allowed for <cr> only`), then the line naming `help stack`) and none in a parallel batch; the one ready CR before the first stack is flagged by a `stack: … no ask yet` line until its ask is recorded; a per-CR `ready-to-merge`
  for a CR with another open PR in the chain is refused (exit 2, nothing recorded), `--outside-stack`
  without an open order on the CR is a usage error, and the Foreman waits for the stack (unit:
  stack, series-deps, qa-driver) (test: test_stack_shape.py::test_the_guard_refuses_a_cr_that_is_not_alone);
- a stack (`open --mode stack`) of independent CRs: all taken at once, each started on the
  default branch, then stacked afterwards by `stack` (`ship` records the default branch before,
  the CR under it after, and refuses a CR whose branch does not hold the recorded head of the CR under it, recording nothing); a CR starting on the nearest earlier CR with a PR (a ready one only; a working or blocked
  one, or a lower ready one past it, gives the default branch, a CR with an `after` is on its
  dependency's branch whatever ready CR sits above it, and a taken CR whose start CR has ended
  prints the default branch; a branch with no PR, a
  cancelled or merged CR skipped, and a CR whose PR the forge shows merged: the forge reader's `merged@1` line
  of the journal, run on the fake forge, with `take` and `handoff` printing the default branch and a
  `base:` line, until `order merged`; with no journal line, a's branch as before; a fix, a release, a CR with an `after` and a parallel batch
  unchanged), recorded at its first take (the default branch once its CR is cancelled or the batch leaves the
  stack), a working PR off its place left out of the stack as it stands (`show`, `stack`, a
  refusal at the bottom) and `forge-stack create` retargeting before it stacks (the fake forge
  refuses, as GitHub does, a stack whose PR is not on the previous PR's head); a dependency changed with `order after` (refused on a CR not queued, an
  unknown CR or a cycle; the message names `stack` in a stack batch), a chain started on the ready
  CR's branch and undone by `--note -`; a stacked CR with an `after` taking its place in the
  stack as base (`stack` and `ship`), `stack` with no CR printing what `take stack` printed and
  writing nothing with a stack driver recorded, and `ship` naming the `work/pr-body.md` lines
  whose SHA left the head's history after a rebase (the SHA after `carried from` and the text of `STALE` lines left out; an image, Markdown or HTML, linked into a commit outside the head named on any line, `STALE` lines included),
  and not taking a token of digits only for a commit (a dangling commit whose first seven
  characters are digits) (unit: stack);
- a ready CR held out of a stack (`order hold`, `order unhold`): the stack, `status` and `forge-stack rebuild`
  leave the held PR on the default branch as a draft, `take` and `stack --out-of-draft` refuse it, and
  `unhold` puts it back on top, under a release that waits for it (unit: stack) (test: test_stack_hold.py::test_hold_leaves_the_cr_apart_and_unhold_puts_it_back_on_top)
- a working CR parked on an outside wait (`park`): it leaves the slots and the stack (`stack`, `status`
  and `forge-stack rebuild` leave it out, with the `parked:` line), `take` refuses it while its wait is
  open, and once the wait is cleared `take` brings it back on top of the stack (unit: stack) (test: test_park.py::test_park_leaves_the_stack_and_take_brings_it_back_on_top)
- a CR handed back with no PR in a stack (CR-590): its commit of its own, held by the CR above,
  listed with that CR named in a warning that refuses nothing; `status` reads it `findings ready`
  and no PR above waits for it to leave draft; `take stack` lists the chain without it
  (unit: stack);
- a study in a stack (CR-671): a study an earlier version recorded, that a stack driver placed, stays
  in the chain (`stack`, `push --unit stack`, `forge-stack create` of every PR, its readiness), a
  `ship` of a CR below it says the way out, `stack` names the study it cannot place, and a stack left
  unplaced is not told overdue again
  (unit: stack) (test: test_study_stack.py::test_a_study_or_pruning_cr_the_stack_driver_placed_stands_in_the_chain)
  (test: test_stack_due.py::test_a_stack_a_stack_driver_left_unplaced_is_overdue_only_after_something_new)
- `order hold` of a live CR in every batch mode: the CR is blocked and held, its slot is left to the Foreman, `status` prints the `held:` line, `unhold` brings it back blocked (unit: stack) (test: test_hold_live.py::test_a_working_cr_is_held_in_every_mode_and_comes_back_blocked)
- `order hold` of a queued CR in a parallel and in a stack batch: it stays queued and held, out of the order, `next` never names its take and `take` refuses it naming `order unhold`; `unhold` puts it back, takeable (unit: stack) (test: test_stack_hold.py::test_a_queued_cr_is_held_and_unheld_and_never_taken_while_held)
- a stack's long-gate waiver (`order waive stack`): a lower CR handed back ready with no gate and
  no `--no-gate` while the top is refused without its own, `handoff` printing the two `gate:`
  lines, `status`, `STATUS.md` and `STATUS.json` showing `waived → CR-k (#n)` and `validates …`,
  an `order add` on top moving the validation to the new CR, `order waive stack --note -` making a
  lower CR need its gate again while a CR already handed back keeps its waiver and the user's
  words, and a waiver of one CR of the stack not withdrawn alone; the refusals (outside a stack,
  a CR waiver with no `--follow-up` or a missing folder) and the `gate` object's states in pytest
  (unit: stack) (test: test_gate_waiver_orders.py::test_a_stack_waiver_is_refused_outside_stack_mode)
  (test: test_gate_waiver_orders.py::test_a_cr_waiver_needs_an_existing_backlog_folder)
  (test: test_gate_view.py::test_the_state_of_a_gate_read_from_the_gate_events_at_the_head);
- the three words of a ready CR (`ready locally`, `PR in draft`, `ready to merge`) with their
  icons 🟣, 🟤 and 🟢 in `status`, the STATUS files (`readiness`) and `handoff`, and the `stack` and
  `take stack` rows: the hand-back state and the PR's draft flag (`ready, PR draft (#n)`):
  `ship` reading the draft state from the forge, a CR the stack driver has not placed reading its word
  from its PR's base on the forge (`ready to merge` on the default branch or on the branch of a CR that is;
  `PR in draft` waiting for its turn out of draft, or on the CR under it; the chain's rule again with
  no recorded base and once `stack` places it), the hand-back line by word (for `PR in draft`, its PR's draft state and the CR (and PR) it waits
  on), a PR out of draft over a draft, `stack
  --out-of-draft` refused over a draft (nothing written) or on a CR that is working, `stack
  --out-of-draft` and `--draft` recorded, a CR taken back dropping the PR above it to `PR in
  draft`, a prepared release, a CR on an open CR's branch in a parallel batch, an old record with
  no draft state, a hand-edited ready CR with no `pr`, and no retired blue icon in any STATUS
  file; `forge-stack show` reads `ready to merge:` and check 4 compares the recorded draft state
  with the forge's (unit: stack);
- `forge-stack` (GitHub, against `fake_gh.py`, which also unstacks and reads and changes a PR's
  base, refusing the change while the PR is in an open stack): the stack as it stands (the bottom
  CRs with a PR, the others to come): `create` and `show` with two ready PRs and the release to
  come, naming the commit the user may merge below; a CR that joins as a draft on top (`rebuild`:
  unstack, retarget, create again; `drafts on top`, `to come:`; a working CR with a PR the stack driver has not placed, under `to come:`); `check 4` read against each CR's
  status; the complete stack (`stack complete, mergeable below`, no `to come:` line); `stack`
  naming only some CRs, refused when a dependency is left out; `rebuild` after an insertion
  (unstack, retarget, one new stack bottom to top, the release on top), after a partial merge
  (the first PR left to the default branch), stopped by a forge refusal and run again, stopped by
  a stack that stays open after five unstack tries (exit 4, `unstack_ignored`) and run again,
  the forge's empty unstack reply (`unstack_empty`: `rebuild` completes), the dissolved line on a
  failure after the unstack (its absence after the five tries) and `create` run after it, the
  unknown-state line when the create reply cannot be read (`create_unreadable`) and `show` run
  after it,
  idempotent with drafts as a line to act on, and refused on a GitLab link mixed into a GitHub
  stack (not all in one repository), on a link of neither shape, on a parallel batch and with no
  PR at the bottom of the stack; a dropped CR's PR still held by the forge's stack (`check 2: …
  dropped #n (<cr>): close it`, exit 2; `rebuild` unstacks naming it and posts the stack without
  it), a foreign PR still named `not in the batch's stack`; `stack` with no CR printing each
  row's `head` and `restack:` (the CR's last `restack:` note, else `restack: none`) and a last
  `context:` line (`not measured` with no transcript), which `take stack` does not print (unit:
  stack);
- `forge-stack` on GitLab (against `fake_glab.py`, which answers a merge request's read, the open
  MRs on a branch and a retarget from the state's `mrs`, and refuses the retarget with
  `retarget_refused`): the chain made by `create` (retarget off the record's base, bottom first,
  `--hostname`) and made again with nothing to retarget; `show` naming the commit, `to come:` and
  writing nothing; a CR that joins as a draft (`rebuild` retargets, no unstack); the three
  `check 4` forms; the wrong target (`check 3`), a foreign MR (`check 2`), a closed MR and an MR
  merged into the branch below (`check 1`, folded), an MR on the release's branch (`check 5`);
  the complete chain; a refused retarget (exit 4, the done lines first); `--stack` refused (unit:
  gitlab);
- direct mode: `preflight --direct` and `open --direct` (a session id needed), `order add` and
  `order qa` refused, a direct batch from `open` to the pause, two CRs added to the paused batch,
  which stays paused until the first `take` (with no seat recorded, its output ends with the
  `watch: not running` line that says to take the seat first, not indented, after the Driver's
  start lines), then paused again, and `close` (priced with one
  `Chief of Staff, steering the batch` row that keeps a turn which only names or reads a
  specification, a grill and specifications line and a whole-session line that holds the
  steering window and names it, `close` not blocked by the Chief of Staff's own transcript but by a Driver
  that writes), then a Foreman claiming a later epoch from another transcript: the steering
  switches and the old epoch is refused; the spec-writer and spec-critic transcripts on the grill
  line in pytest (unit: direct) (test:
  test_cost_reading.py::test_the_chief_lines_and_a_model_with_no_price) (test:
  test_cli_runs.py::test_a_direct_batch_is_recorded_shown_and_queues_added_work);
- a batch opened with no CR, born paused and ordinary (no `factory` key, no `Factory:` token in the
  brief, `status` saying `no CR yet` and how a CR joins it by `order add`), then the running batch
  in a direct batch: a CR being specified marked with `triage --running-batch` (nothing moves),
  `status` naming it `written` once specified, `order add` placing it in `1-pending` and clearing
  the mark, its end pausing the batch with the ordinary `next:` line (the retro offer, then the
  close offer), a second CR added before the close starting it again at the next `take`, `triage
  --ready` of a third CR leaving it in `3-ready`, and `order factory on` refused (unit: direct)
  (test: test_running_batch.py::test_any_other_destination_clears_the_mark);
- the seat: `seat take` refused to a second session, taken over only with `--over` naming the
  holder, the batch keeping both Chief of Staff transcripts, the new session claiming the epoch
  with the steering still direct, `seat leave` (unit: direct) (test:
  test_cli_runs.py::test_the_seat_is_one_file_held_until_taken_over_on_purpose);
- a CR that ends with no PR (CR-590): four CRs handed back `ready --no-pr`, each warning refusing
  nothing and recorded (`NOT VERIFIED`, no verdict, a commit of its own, a recorded PR), `status`
  and `judge` reading `findings ready` with the verdict and the warnings, `order accept` moving
  each to `3-done` with its `delivery.md` (`Result: done without a PR`, `Archive in the PR: no (no
  PR)`, the verdict, the kept branch and its commit, a recorded PR "not delivered by this CR"),
  the last accept pausing the batch; the cleanup removing the worktree and branch of the CR with
  no commit of its own and keeping and naming those with commits of their own or a head moved
  after the hand-back, `close` listing none of them among the leftovers to remove and naming them
  as kept; `close --yes` archiving each in `5-archives` with `delivery.md` and its findings, the
  record's `result: "done"` and words, the Completion table's `done` rows, and `last closed:`
  counting the done CRs apart, `validate` finding nothing in the done archives (unit: direct);
- `triage --done` (CR-590): an inbox item to `5-archives/<stamp>-<slug>/` whole, with
  `delivery.md` holding the justification from a file, no warning, the index reading it done; a
  former batch CR with a recorded PR and a branch with commits of its own archived all the same,
  both named in warnings and in `delivery.md`, the branch left, `validate` finding nothing in
  either archive (unit: direct);
- a Foreman restart (the stale epoch refused), a lost Driver taken over from `handoff`; a Foreman
  started in a linked worktree stopping at its worktree check, before it claims its epoch: no CR
  taken, one ask (unit: direct, qa-driver);
- `pause` refused while PRs are open, then the pause after the user's merges and the Foreman's
  cleanup; `land` no longer a command; the long gate serialized, and held while the suite of a
  gate whose command died still runs; a Driver's stop of its own running gate (`gate <cr> --stop`:
  recorded `stopped`, no pass, another CR's gate refused; its usage and `nothing to stop` in
  pytest) and a bare `cancel` refused without `--epoch` (in pytest), like every steering command
  (`foreman set`, `foreman transcript`, `status --stop-heartbeat`, `take`, `take stack`, `agents
  set`, `order done`, `pause`: exit 2, a message in the Foreman's number and not the word epoch,
  the record and the events untouched, in pytest), and a stale Foreman refused in the same words
  (unit: parallel, gates)
  (test: test_rail_refusals.py::test_a_steering_command_without_its_number_is_refused_and_writes_nothing)
  (test: test_gate_refusals.py::test_gate_stop_takes_no_command_and_gate_needs_one_and_nothing_running_is_not_an_error)
  (test: test_rail_refusals.py::test_a_ready_cr_goes_back_to_a_driver_only_with_a_note_and_cancel_needs_the_epoch);
- the long gate's queue running the next merge first (a stack's bottom CR, arriving last, passes
  before the CR waiting; the holder is not stopped), and a long gate (exact patch-ids) and a verdict (the same lines in their place, context aside; no new inspector or verifier owed) carried over a clean rebase
  (`ship` logs a `carry` event and `STATUS.md` shows `carried from <sha7>`; `handback` accepted with `gate_from` and `verdict_from`, no new gate and no new verdict; a restack of a ready CR carries again; CR-316's shape, a restack onto a rewritten branch of the CR under it, carries, and, that CR having moved since the run, the CR above reads its long gate box `[ ]`, run owed across it; a rebase resolved by hand, shipped with `--conflict`, is refused with `does not carry: the rebase resolved a conflict`; the old-git refusal and the patch-id cases in
  pytest) (unit: gates)
  (test: test_gate_queue_order.py::test_the_queue_runs_the_next_merge_then_the_moved_then_arrival)
  (test: test_gate_carry.py::test_a_git_older_than_2_39_refuses_the_carry_and_says_so);
- Claude cost by CR (one line in the main batch; the levels, the pages, the shares, the Chief of
  Staff's lines, an unpriced model and the audit in pytest); Copilot cost breakdown (`Agent
  <type>` lines) and by CR, estimated calls, updates and failures (unit: parallel) (test:
  test_cost_reading.py::test_the_levels_the_pages_the_pause_and_a_relay) (test:
  test_cost_copilot.py::test_copilot_cost_lists_the_foreman_then_each_agent_type_and_attributes_by_cr)
  (test: test_cost_copilot.py::test_copilot_cost_refuses_what_it_cannot_read);
- a planning surface (its own git repository, two projects, each clone and worktrees outside it,
  run on GitHub in its own unit): a command at the surface exits 2 naming the projects, a
  missing clone fails preflight, init makes the planning folder and its .gitignore; a batch in
  each project at once, a second open on one refused, one seat per project; `take` carries `cli:`
  with `--project`, `clone:` and `archive:` (`not in the PR` for a project that does not set it to `yes`); the
  surface's git lists the CR documents and never a local file (`batch.json`, `events.jsonl`,
  STATUS files, locks, `seat.json`, gate logs), the clone stays clean; `ship` says the archive is
  missing from the PR until it is there; `order merged` writes `delivery.md`; `rules` lists the
  project's instructions then the surface's; `close` archives the CR (unit: surface-board)
  (test: test_external_archive.py::test_an_external_surface_gets_the_planning_folder_and_the_project_stays_clean);
- a CR done with no PR in a planning surface whose project asks for the archive in the PR
  (CR-590): `triage --done` archives an item in the project's `5-archives` with its
  `delivery.md`, and a batch CR's `order accept` then `close --yes` archive it there with its
  `delivery.md` and findings, each saying `Archive in the PR: no (no PR)`; no planning folder
  appears in the clone (unit: surface-board);
- the surface's planning sync: a real `board --seat` on a surface with a bare origin prints its `planning sync:` line;
  a `file` then `triage` reach the origin within the shortened bound (`CHANTIER_WRITER_TEST_TIMES`);
  `seat` prints `planning sync: synced`; a commit pushed from a second clone is integrated, and the CR it brings into `1-inbox` is told once as `arrived@1` via `pull`; a change on both
  sides gives `planning sync: conflict` and `sync-conflict@1`, and the Chief of Staff's resolution is pushed
  with `sync-resumed@1`; `sync now` commits and pushes the configuration file a save left; with the
  board stopped `file` is refused with "the surface's planning sync is not running: nothing written" and
  nothing changes, while an isolated Griller's `file` and `summary set --unpublished` write and say
  `not published`, and a server started later publishes the CR and its recorded answer once; an
  in-project board has `planning sync == {"state":"off"}`, no `autosync` key and a
  route of the versions before protocol 1 (`/api/autosync`) answers 404 (unit: surface-board);
- an isolated Griller's server (CR-618): with no server, `seat` names `watch --no-seat`, which
  starts one with no seat; its planning sync publishes a filed CR and its recorded answer to the bare
  origin once; a Chief of Staff's watcher takes that server over and says so, one server serves
  after it, no commit is lost or rewritten, and the Griller's watcher tells it and links on
  (unit: surface-board) (test:
  test_watch_seatless.py::test_a_seat_holder_s_watcher_takes_over_a_seatless_server_only);
- the live terminal view (CR-418): with the real `board --seat` running over a batch with a working
  CR, `chantier live --once` and `chantier live --once --transport http` each exit 0 with the CR in
  Tasks, the Ready box drawn (and, on a screen wide enough for the left column, the Agents box), a
  Flow line's date and time, and `working 1` in the header, the planning folder's git status and
  `forge-journal.jsonl`
  unchanged; once the board has stopped, `live --once` exits 4 with `no board runs for this
  surface` (unit: surface-board) (test:
  test_live_link.py::test_live_once_prints_the_working_cr_and_its_lease_and_a_journal_line_comes_once);
- two sessions on one machine (CR-323): `status` and `preflight` list the other batches of the surface (`other batches on this surface: <project> <batch> <state>, steering <who>, <n> Drivers`, P14 informational, passing, and no P14 line in-project); one board per repository: a second `board --port 0` with a live board prints `board already running at` its link, also from another project of the surface with `--seat`, `GET /api/board` answers its `pid`, `board.json` holds the `server` entry while the board runs and no more once it has stopped, the key staying, and a `board.json` of an older version (a key, a live older `running` record) is migrated into it and deleted, the new board refused with the stop command (unit: surface-board) (test: test_board_running.py::test_a_new_board_reuses_refuses_or_starts_by_what_the_surface_already_runs);
- typed waits (CR-409): `wait add` records a merge, approval, pipeline and answer wait on a CR
  (ids w1..w4, the forge ones on its PR), `status` shows them on the CR's row, the forge reader tells the
  approval and pipeline waits the forge shows met in one `wait-cleared@1` line each, once
  whatever the cycles, the waits stay open until `wait clear` (needs `--epoch`), and the merge
  wait is told when the PR merges (unit: surface-board); on GitLab, a blocked hand-back with `--wait
  pipeline` records the wait on the head and the MR, the fake `glab` (`api graphql`) turns the head
  green, the forge reader tells it once and the Foreman clears it and takes the CR back, the approval half
  not played (not proved on GitLab) (unit: gitlab) (test: test_waits.py::test_a_blocked_handback_records_its_waits_and_the_steering_session_clears_them);
- the board's PRs (the `prs.get` op over HTTP, the fake `gh` answering its one `api
  graphql` query): one row per CR with a PR, read on the forge against the record; a PR merged on
  the forge and not recorded says so until `order merged`; a conflicting PR, a draft and a PR whose
  checks the forge has not computed (`being checked`, never `none`) told apart; every PR merged or
  closed is `all_done`, a CR added after brings a new row; the folder (but `forge-journal.jsonl`) and
  its git status unchanged and no call but `api graphql` queries (unit: surface-board);
- the merge the forge signals (CR-303, CR-358): the read that sees a PR merged on the fake forge and
  not in the record leaves one line in `forge-journal.jsonl` (once, `source: board`, ignored by git,
  the only file the page writes); `status` prints `forge saw merged: <cr> <pr> into <branch> at
  <time>; for the steering session: order merged <cr>`, and so does the Foreman's heartbeat form
  (`status --refresh --batch --epoch`) with the batch's orders unchanged; after `order merged` the
  line no longer prints (unit: surface-board);
- the forge reader and `chantier watch` (CR-358, CR-429), on a two-project surface with the fake `gh`,
  the test seams `CHANTIER_HUB_TEST_TIMES` and `CHANTIER_API_TEST_TIMES` shortening the cycle, the
  quiet and the board's waits, the surface's `chantier.yaml` naming a free `board.port`, the
  watchers background processes and the board a watcher starts killed through `board.json` at the
  step's end:
  - `status` of a running batch with no watcher prints `forge reader: none running` and, as its last
    line, `watch: not running: for the Chief of Staff, start in the background: <command>` (the
    command ends `watch --after 0 --stream`, the host being Claude Code, no `--batch`, then `; after the user's no, at each user
    message: <command> watch --once --after 0`); while watchers of the session run, it prints
    `watch: this session's watcher runs; pull path: <command>` and no `not running` line; after a
    watcher's end it ends with the line again; `--after` past the journal's end exits 1, and
    `watch --once` with no `--after` exits 1 (unit: surface-board) (test:
    test_watch_events.py::test_watch_refusals_and_the_pull_path,
    test_forge_reader.py::test_status_and_the_start_line_name_the_journal_the_hub_and_its_version,
    test_watcher_autostart.py::test_the_outputs_end_with_the_line_when_no_watcher_of_this_session_runs);
  - with no board, A's watcher, its session holding A's seat, starts one, detached: its start line
    ends `; started the board (PID <n>)`, the PID `board.json` names, and the board's `board:
    watches the planning files` line follows; B's watcher subscribes to the same board and starts
    none; the `forge` entry of `board.json` names the board's PID, never a watcher's, with a read per
    project; `status` prints `forge reader: PID <board pid>, the Chantier Board, last read <t>`; each
    cycle makes one `api graphql` call per project with an open PR (unit: surface-board) (test:
    test_watch_board.py::test_the_seat_rule_with_and_without_a_running_board,
    test_watch_board.py::test_the_start_is_detached_on_each_system,
    test_watch_board.py::test_the_boards_lines_follow_the_start_line,
    test_forge_reader.py::test_a_hub_cycle_reads_only_what_there_is_to_read_and_is_due_every_twenty_seconds);
  - A's PR merged on the forge: A's watcher ends with `forge saw merged: ... order merged <cr>` and
    `watch: <batch> still running: for the Chief of Staff, start again in the background now:
    <command> watch --after 1 --stream`, the merge written once (`source: forge`); B's watcher keeps running
    and the board keeps reading the forge; neither project's record changes (unit: surface-board)
    (test: test_forge_reader_cycle.py::test_a_hub_cycle_writes_each_event_once,
    test_watch_events.py::test_a_watcher_ends_twenty_seconds_after_the_last_line_that_wakes);
  - two of A's merges within the quiet give one end with both lines, for a `--for role:griller`
    watcher too; a watcher restarted with `--after <n>` subscribes, starts no board and replays
    nothing (unit: surface-board) (test:
    test_watch_events.py::test_a_watcher_ends_twenty_seconds_after_the_last_line_that_wakes,
    test_watch_board.py::test_a_lost_link_is_opened_again_from_the_cursor_and_repeats_no_line);
    the unit's watchers run with a 600 s stale bound (`CHANTIER_FORGE_TEST_TIMES`'s fourth field), so a
    slow forge read on a loaded machine adds no `watch: forge check` line to what a check compares;
  - a ready PR's checks failing print `forge saw checks red` at the watcher's end and never in
    `status` (unit: surface-board) (test:
    test_forge_reader.py::test_status_and_the_start_line_name_the_journal_the_hub_and_its_version);
  - `order merged <cr>` twice: the second answers `<cr> already merged` and records no order
    (unit: surface-board);
  - CR-484, one board per surface: `board` started by hand and a watcher that spawns a board,
    started together, leave one serving process (`board.json`'s `server` PID lives, no second
    `board` of the surface runs), a `forge` entry that names a PID and no `idle` beside the running
    watcher, a merge journalled once and told, and, after `board --restart`, the next merge told
    once to a watcher subscribed before it (unit: surface-board) (test:
    test_board_claim.py::test_a_start_that_loses_the_claim_joins_the_board_that_won_it,
    test_watch_confirm.py::test_a_restarted_server_gets_the_watchers_link_again_from_its_cursor);
  - with every watcher ended and no page open, the board still runs, its `forge` entry says `idle`,
    `status` prints `forge reader: PID <n>, the Chantier Board, idle (no client subscribed)` and the
    fake `gh` is called no more (unit: surface-board) (test:
    test_board_idle.py::test_the_hub_reads_the_forge_only_while_a_client_observes,
    test_forge_reader.py::test_the_hub_line_names_the_surface_server_and_says_idle_while_no_client_is_subscribed);
  - a merge the board's PRs page reads first: the page writes the line (`source: board`), a watcher
    wakes on it, and the forge reader, observed again, reads the forge at once and writes no second line
    (unit: surface-board) (test: test_forge_reader.py::test_the_board_and_the_hub_share_the_journal_once,
    test_board_idle.py::test_a_client_observes_with_a_socket_sub_or_a_recent_long_poll);
  - A's batch paused (every CR merged or dropped): A's watcher keeps running, and `status` still
    holds the `pull path` line; a board write on A (`new`) ends it with the `board wrote (new)`
    line and the restart of its batch; `watch --once --after 5` prints the same line, then
    `watch: cursor 6; next, at the user's next message: <command> watch --once --after 6`, and
    takes no lock; a board write on the other project does not end A's watcher and lands in that
    project's journal only; another session's `seat take` ends A's watcher with `watch: the seat of
    demo is another session's now; ended`, and the board A's watcher started, which follows that
    seat, stops (unit: surface-board) (test:
    test_watch_events.py::test_watch_refusals_and_the_pull_path,
    test_watch_events.py::test_the_pull_path_prints_the_lines_past_the_cursor_and_takes_no_lock,
    test_watch_events.py::test_the_seat_of_another_session_ends_the_watcher_with_its_line,
    test_watch_events.py::test_the_board_and_config_lines_are_never_duplicates_and_status_holds_none,
    test_watch_stream.py::test_a_net_ask_that_fails_once_the_seat_moved_holds_no_line);
  - a watcher of a project with no seat and no board ends with `watch: no seat for <project>, so no
    board started; ended: ...`, exit 1, and starts no board (unit: surface-board) (test:
    test_watch_board.py::test_the_seat_rule_with_and_without_a_running_board);
  - a board started by hand with `--forge-always`: a watcher of a project with no seat subscribes to
    it; a journal of version 0 lines is kept as written; with no client subscribed the forge reader still
    calls the fake `gh` each cycle; a PR merged after A's pause writes no line for A and the forge reader no
    longer reads its PRs; the other project's merge is written once by the forge reader and `watch --once
    --after 2` prints it (unit: surface-board) (test:
    test_board_idle.py::test_with_the_forge_always_the_hub_reads_with_no_client,
    test_board_idle.py::test_the_two_flags_together_are_a_usage_error);
  - the streaming watcher (CR-476), on a third project with a running batch of three CRs: one
    `watch --stream` watcher prints two `forge saw merged` blocks, each closed by `watch: <batch>
    told up to cursor <n>; still watching (...)`, and still runs after the second; the batch then
    paused with one PR open, it runs on past its quick idle end, the forge reader reads that PR and its
    merge gives a third block (`source: forge`), and it still runs past the idle end; another
    session's `seat take` ends it with the seat line (unit: surface-board) (test:
    test_watch_stream.py::test_a_streaming_watcher_tells_each_block_and_runs_on_until_the_seat_moves,
    test_watch_stream.py::test_the_idle_end_waits_for_no_batch_in_flight,
    test_forge_reader.py::test_the_hub_reads_a_paused_batch_while_one_of_its_prs_is_open);
  - the Foreman's watcher (CR-479), on the same third project, its batch running with a recorded
    Foreman session and another session's seat: its `watch --stream` subscribes to the running board
    and starts none; on a CR's merge it prints the `forge saw merged ... for the steering session`
    block and stays alive; the Foreman's `order merged <cr> --epoch 1` records it and the Chief of
    Staff's `status` shows the CR merged and `foreman watch: running`; the batch paused with one PR
    open, a board write in the same window is not printed and the forge's merge of that PR gives a
    second block; a record naming another Foreman ends it with its line (unit: surface-board)
    (test:
    test_watch_foreman.py::test_the_foremans_watcher_tells_its_batchs_four_kinds_and_runs_on,
    test_watch_foreman.py::test_the_foremans_watcher_ends_with_its_line_when_the_batch_no_longer_records_it);
  - a Driver's message to the steering session (CR-497), on the same Foreman's watcher: a
    `msg steering note` is delivered to it and wakes nothing, a `msg steering blocked` wakes it and
    one block tells the note then the blocked message; the Foreman's `inbox --epoch 1` lists both and
    `inbox --read all` marks them read; once the record names another Foreman, `msg` exits 2
    `not delivered: no watcher subscribed` and the `msg@1` line stays in the journal, addressed to
    that Foreman's session (unit: surface-board)
    (test:
    test_msg_steering.py::test_a_message_wakes_the_foremans_watcher_by_its_kind_and_no_other,
    test_msg_steering.py::test_with_no_watcher_subscribed_the_line_is_kept_and_msg_exits_2);
  - a stack left overdue (CR-554), on a fourth project: a stack batch with two CRs ready with a PR,
    no stack driver and their ready hand-backs 31 minutes old; the Chief of Staff's `watch --stream`
    tells one `watch: stack overdue: ...; for the Chief of Staff: tell the Foreman ...` line in one
    block and no second, beside one `watch: slot idle since <HH:MM>: <cr> takeable` line for the
    third CR, left queued with the whole story 31 minutes old; the Foreman's watcher prints neither, and `status` prints the same words
    (unit: surface-board) (test:
    test_watch_stack.py::test_the_chief_of_staffs_watcher_tells_a_stack_overdue_once_per_cr_and_records_nothing);
  - the journal is ignored by git (`git check-ignore`), the record (`batch.json`, `events.jsonl`)
    is unchanged by the forge reader, a forge error lands in the `forge` entry and not in the journal, and no `gh`
    call is made but read-only `api graphql` queries (unit: surface-board) (test:
    test_forge_reader.py::test_a_forge_error_lands_in_the_hub_record_not_in_the_journal,
    test_board_server.py::test_a_hub_entry_that_cannot_be_written_is_written_at_the_next_cycle);
  - an outside poller (CR-410): two CRs name one Jira link on their `issue:` lines (one in the inbox,
    one triaged to `2-backlog/P2/`); `interests --kind issue --json` lists the link twice
    (`tracker` `jira`, `read_by` `outside`, exit 0); a board started by hand and a watcher
    subscribed to it, `journal add issue@1 --json -` with the payload on stdin writes `journal: seq
    <n> issue@1 commented on <link> (<folders>)` and the watcher ends on `tracker saw commented on
    <link> (<folders>): "<text>"; for the Chief of Staff: tell the user in one line, record
    nothing`; the same add again says `journal: already there (seq <n>)`; a ref no CR names (exit
    2), a payload with a `cr` key (exit 1) and the type `merged@1` (exit 2) are refused, the journal
    unchanged each time; the fake `gh` is never called (unit: surface-board) (test:
    test_outside_poller.py::test_journal_add_writes_the_event_once,
    test_outside_poller.py::test_journal_add_refuses_what_it_must_and_writes_nothing,
    test_forge_reader.py::test_the_hub_never_collects_the_issues_provider);
  - `board` and `web` (CR-456, unit: surface-board): the first server starts on the default walk, and a second surface's `board` takes the next free port from
    8765 and prints `board: port 8765 is held by ...: this one takes port <n>`, each server answers with its own cookie
    only; `web` on a running server prints `board already running at`; after the server is killed it starts
    `board --stop-idle` with no `--seat`, prints `board on` and the idle-stop line, and the server answers
    `board.get`; a watcher's board still runs `board --seat ... --stop-idle`;
  - remote commands (CR-458, unit: surface-board): `login <private link>` stores the profile for the served project and prints
    no key; through it a `file` lands in the server's inbox, a `note` shows in the record, and a `status` prints what
    `status --profile local` prints less the `watch:` line (the planning sync's path count and the ages, which may move
    between the two reads, apart); `gate` is refused (exit 1), naming the way out, a login with
    `--environment`; `login <read link> --profile ro
    --no-default` then a `note --profile ro` is refused with nothing written; `logout` ends the profiles; with the server
    stopped and a profile set, a remote `status` exits 4 with its `error: remote:` line and a command for another
    project still runs here;
  - a CR whose Driver works on a second machine, a second clone with its own profiles (CR-681, unit: remote-driver):
    `take --environment` makes the main machine's `brief` end with the command that machine runs, which gives its paths
    and the CR's files; a move prints what stays behind and changes nothing on the machine left; a pass at a head never
    pushed does not carry from there and `ship` says why; a pass and a verdict at a pushed head carry over a rebase as on
    the main machine, and but for that one carry the CR's events are those of a CR on the main machine; after the
    hand-backs the main machine restacks and pushes the CR from its own worktree (test:
    test_remote_delivery.py::test_the_base_is_the_one_the_machine_sits_on). CR-682: two CRs there ask for the gate
    together, `status` says which runs and which waits, and both are recorded one after the other; a gate that ends
    while the Board is stopped exits 4 with its result kept, `gate --resend` records it with no second run, and the CR
    goes on to its ready hand-back (test:
    test_remote_steps.py::test_a_gate_elsewhere_waits_its_turn_on_its_own_machine,
    test_remote_steps.py::test_a_result_the_board_did_not_get_is_sent_again);
  - with the second machine described at one slot (CR-683, unit: remote-driver): a first CR runs there, a second
    waits with `take --later`, a third runs on the main machine, and `next` names the second again once the first
    hands back, when it is taken there (test: test_environments.py::test_the_limits_a_take_meets,
    test_environments.py::test_a_cr_waits_is_named_again_or_checked_until_a_take);
  - the Chantier Board (CR-386, CR-429), on the same surface: `chantier board --port 0` started by
    hand prints `board: watches the planning files`, `board.json` names its PID in `board` and in
    `forge` with its file watch, `status` prints `forge reader: PID <board pid>, the Chantier Board, idle
    (no client subscribed)`, and no `board.json` or `forge.json` is left; a `project` subscription
    over a WebSocket gets an event for a CR filed by the CLI, and a `backlog.move` over HTTP reaches
    it as an event with a new `rev` within 3 s; a second `board --port 0` prints `board already
    running at`, also with `--seat` from the other project; a `board.json` prepared with a key and a
    live older `running` record refuses `board` with the stop command and its key lands in
    `board.json`; a watcher of A started while the board runs subscribes, starts no board, and ends
    on A's merge with `forge saw merged: ... order merged <cr>`, the line written once with
    `source: "forge"`; the board killed hard, the running watcher starts a new one, `status` names the
    new PID with a `last read`, and the next merge still wakes it; the board a watcher started
    outlives the watcher and stops once its seat is released; with no batch in flight (A's batch
    written paused, its CRs merged, the record put back after), a watcher with no event ends with
    `watch: no event for <name> in 2 h; ended, ...`, then its board stops by itself with no
    subscriber, its planning sync's final cycle having pushed the CR filed just before; the record is
    unchanged by the server and the git folder's `chantier/` holds only `board.json`,
    `board.json.lock`, `board-forge.lock`, `board-sync.lock`, `board-sync.wake` and the
    `watch-<project>/<session>.lock` files (unit: surface-board) (test:
    test_board_idle.py::test_the_start_line_says_the_file_watch,
    test_file_watch.py::test_the_push_loop_walks_nothing_per_pass_and_one_settle_moves_the_topics,
    test_file_watch.py::test_the_notification_backend_sees_a_write,
    test_board_idle.py::test_an_idle_board_stops_and_its_writer_runs_before_its_entry_goes,
    test_watch_board.py::test_a_watcher_with_no_event_that_wakes_ends_after_the_idle_end,
    test_watch_board.py::test_a_refusal_a_silent_board_or_a_board_gone_ends_the_watcher,
    test_board_server.py::test_two_writers_of_server_json_lose_neither_entry,
    test_board_running.py::test_new_key_keeps_the_running_record_and_the_exit_removes_only_its_own);
- the two limits `specifying.parallel` and `batch.slots` (CR-383): the board's `config.put` op writes
  the project folder's file and says, role-free, `slots 4 -> 6: <batch> keeps <n> until an order
  slots` and `specifying 4 -> 1: from the next start`, with no `applies at the next batch` line;
  each save writes one `config@1` line per changed key in the forge journal (`source: board`; a role's
  model too, keyed `hosts.<host>.roles.<role>.model`) and a running `chantier watch` ends on it with the `config changed on the board` line; `status` prints the slots line once
  and the specifying one never, and no longer after an `order slots`; with `specifying.parallel` 1
  and a `work/specifying` marker, `playbook` prints `limits:` with `[surface project]`, `markers 1
  (<slug>)` and `specifying at the limit`; `open` with no `--slots` takes the project folder's
  `batch.slots` and names `[surface project]` (unit: surface-board) (test:
  test_limits.py::test_the_board_saves_a_limit_keeps_comments_journals_one_line_and_removes_it,
  test_limits.py::test_a_put_of_both_limits_and_a_role_edit_writes_three_lines_and_status_follows_the_orders,
  test_limits.py::test_open_and_the_playbook_take_the_limits_from_the_layers,
  test_forge_reader.py::test_a_config_line_ends_the_watcher_and_is_told_in_its_form,
  test_board_config.py::test_a_save_writes_one_config_line_per_changed_key_and_a_dry_run_none);
- addressed events (CR-385): every line of `forge-journal.jsonl` the forge reader and the board write is
  version 2, `v`, `seq`, `t`, `type`, `source` and `audience: ["project"]` first, with no `by`; a
  journal of version 0 lines (a `by`, no `v`) keeps them as written, a board write appends its
  version 2 line after them and the watcher started with the printed `--after` prints it once; a
  default watcher and one started with `--for role:griller` (its start line lists `for project,
  ... role:griller`) both end on a forge merge, which is for the project; with `events.wake_every:
  2m` in the surface project's `chantier.yaml`, `playbook` prints `events: wake every 2m [surface
  project]` after the limits (the shipped `20s` with no label) (unit: surface-board) (test:
  test_event_audience.py::test_an_append_writes_a_version_two_line_for_the_project,
  test_event_audience.py::test_a_version_zero_line_reads_as_the_projects_and_a_newer_one_wakes_no_one,
  test_event_audience.py::test_a_watcher_ends_on_the_lines_for_it_and_passes_the_others,
  test_event_audience.py::test_playbook_prints_the_wake_rule_with_its_layer);
- the board's backlog writes (the `backlog.move` op, a refused one): each write that changes something
  appends one `board@1` line to the project's `forge-journal.jsonl` (`source: board`, `wakes` true for a
  move, ignored by git), a refused one none (unit: surface-board) (test:
  test_board_journal.py::test_each_backlog_write_adds_one_board_line_to_its_projects_forge_journal,
  test_board_journal.py::test_a_refusal_a_rescan_and_another_project_leave_no_line_here);
- the board's running-batch lane (CR-427; the scenario's batch is open): `backlog.move` to
  `running-batch` of a backlog CR carrying `work/specifying` writes `work/running-batch` naming the
  batch and moves no folder, appends one `board@1` line with the action `running-batch`, shows the
  item with `running_batch: <batch>` in `project.state` and on `status`'s `running batch:` line; a
  CR with answers and no specification is marked too (200, the mark and an unmoved folder), then
  dropped on its own column to clear the mark; the marked CR moved back to `P2` loses its mark.
  The no-open-batch drop has no step here: its cover is the in-process test (unit: surface-board) (test:
  test_board_running_lane.py::test_a_drop_that_marks_nothing);
- the server's API, protocol 1 (CR-406), against the real `chantier board` process, its times
  shortened by `CHANTIER_API_TEST_TIMES` (`1:6:5:5`), through `websockets.sync.client` and `http.client`:
  a WebSocket with the cookie from the board's own origin gets `welcome` (the ops and topics counted
  are those of `protocol.OPS` and `protocol.TOPICS`, the probe's PID); a `project` subscription gets
  its event, then `chantier file` run as a command in the same project makes an event with a new rev
  within the push loop's look plus 2 s;
  `backlog.move` over the socket moves the folder and writes one `board@1` line, which an `events`
  subscription receives; over HTTP `board.get`, a write (`backlog.move`) and a long-poll that answers
  when `chantier file` runs; the cookie from a foreign origin answers 401 on HTTP and on the upgrade,
  the key in a header from a foreign origin is accepted on both; a `hello` with a wrong key gets an
  `error` frame and the close code 4401; `GET /api/board` holds the probe's six fields and
  `protocols: [1]`; a route of the versions before protocol 1 answers 404, a `POST` with the cookie
  too; the board stopped closes the open socket with 1001; the cases that read the board
  (`remote_board`'s state, tree, file and costs checks and its seat count, `forge_hub`'s PRs read and
  write, `external_surface`'s two projects and refused paths, `surface_config_page`'s `config.get` and
  `config.put`) call the ops over `/api/v1/call/<op>` (unit: surface-board) (test:
  test_server_api.py::test_the_key_and_the_origin,
  test_server_api.py::test_an_old_route_answers_404_even_for_a_post_a_cookie_carries,
  test_server_api_ws.py::test_a_socket_says_hello_gets_welcome_and_watches_a_project,
  test_server_api_ws.py::test_a_stopping_server_closes_each_socket_with_1001);
- the board's exposure (CR-426): `board --port 0` with no `--host` and no `chantier.yaml` listens on
  127.0.0.1 (`board.json` records it, one start line); with `board.host: network` it accepts either
  outcome, as the runner's network decides: the link on a network address (`board.json` records
  0.0.0.0, then the `on this machine:` link, then the `board: listens on the local network (` line),
  or the link on 127.0.0.1 and the `board: no local network address found; on this machine only` line;
  `board.host: 127.0.0.1` in `chantier.yaml` is refused by `playbook` and `board` (exit 2) with the
  message pointing to `--host`; a second `board --new-key` on a running board prints another key, the
  first link answers 401 and the new one 303 with `Max-Age=2592000` (unit: surface-board) (test:
  test_board_exposure.py::test_the_default_is_this_machine_and_network_is_found_at_each_start);
- the board's UI folder (CR-411): `board --ui <folder>` serves that folder's `index.html` with the
  policy and its `app.js`, and none of the shipped client's files; `--ui none` answers the 404 line
  outside `/api/` while `board.get` answers over HTTP; a folder with no `index.html` is refused
  with the usage exit (1) and records no board entry; `--ui` on a running board prints the `--ui not applied` line,
  exits 0, and leaves the shipped client served (unit: surface-board) (test:
  test_board_ui.py::test_a_folder_is_served_by_its_files_and_types_inside_it_only,
  test_board_ui.py::test_with_no_ui_the_page_is_a_404_line_and_the_api_answers,
  test_board_ui.py::test_a_ui_that_is_not_a_folder_with_an_index_is_refused_and_nothing_is_written,
  test_board_ui.py::test_ui_on_a_board_already_running_is_not_applied_and_said);
- prepared-CR filing, lifecycle moves, collisions and rollback: `triage` between the inbox, the
  backlog and `3-ready`, a failed `open` restoring what it moved, `restore`, the next batch
  number read from the records (unit: series-deps, qa-driver) (test:
  test_triage_moves.py::test_triage_moves_between_the_folders_and_refuses_what_is_not_a_move)
  (test: test_opening_and_restore.py::test_an_opening_that_fails_names_why_and_restores_what_it_moved)
  (test: test_opening_and_restore.py::test_restore_puts_a_trashed_cr_back_whole_and_refuses_a_clash_or_an_archive);
- releases: added to a running batch (`order add --release`), each waits for the open CRs and
  the releases before it, a later CR joining the waits of those not started; `order after` changes
  them until the release acts (a CR added after its start gets the `order after` line, and the
  edit then prints the relay line), never once it has acted, never dropping an earlier release; no confirmation of the version; two
  releases run in turn, in the order added; in a stack or a series a release stands above what it
  waits for, starts on the branch of the open CR under it once those are ready and stacked
  (refused before, naming the CR and its head), `ready` and not blocked while it waits for its
  merge, and a CR added after its start sits above it and starts on its branch; in a parallel
  batch it starts once the CRs it waits for are merged, and a ready CR a running release does not
  wait for reads `do not merge: <release> does not wait for it: order after <release> --add
  <cr>`, in its line and its label; in a stack, two releases at their places
  (`stack` refusing a CR on the wrong side), a release that never acted leaving to `3-ready` with
  `order drop`, and a release PR its grant covers held a draft (`stack --out-of-draft` refused)
  while the stack under it is merged, then merged alone after `release go`;
  `--fix-for` accepted; `order merged` and `order confirm` refused while a CR it waits for is open; an
  irreversible action refused until the release PR is merged (an approval never covers it), then
  `go` because of the merge, with no approval; a procedure with no release PR, whose go is the
  user's word (`order confirm`); a change of content under a prepared release; a fix CR that stops every `go` until it merges and a new attempt, and
  a grant, on the release's own entry (the Foreman merging the fix and the release PR with the
  forge's CLI after `release go`, recorded with `order merged --epoch`; a merge the forge refuses;
  the release's own amount spent and raised by `order grant <release> --note budget=...`; the
  number of releases); an approval recorded while the release PR waits for its merge takes no Driver, is
  not spent by a merge under the grant, and the Driver started at the merge sees it (`approvals
  unused:`); a `wait:` note recorded right after the merge leaves the take at the merge reading
  `merged:`; a publication refused by the host and done by the user: the release `blocked
  approval: publish:` goes back to a Driver on the steering session's `order note ... "publication
  done: ..."`, with no new attempt, and ends `3-done` (unit: release);
- a release and its fix ending with no PR (CR-590): the fix's `handback --no-pr` warns, with no
  verdict, that the release will no longer wait for it and that no code was fixed, then `order
  accept` ends it done; the release's `handback --no-pr` warns that a release that published ends
  with its release link or tag, without `--no-pr`; each warning recorded, none refusing; the
  release with no release PR above passes unchanged (unit: release);
- the event log, and the forge's call log: only the agents called it (unit: parallel);
- a paused batch: `pause` printing the cost to date (the whole summary, not cut), recorded with a
  to-date line and one total in `STATUS.md`, a second `pause` refused, `order add` leaving it
  paused, `take` setting it running again, `close` on a running batch saying `pause` comes first,
  a call made after `pause` counted (unit: parallel) (test:
  test_cost_reading.py::test_the_levels_the_pages_the_pause_and_a_relay);
- closing on the user's word: `close` refusing, with and without `--yes`, a CR not merged, an
  open order, a stack agent, a Foreman whose last call waits on a tool (its file aged 10
  minutes), a held agent (a CR's or a QA order's `agent`) whose last record is a tool's result
  or whose last line is cut JSON, a held id with no transcript (passed by `--stopped`, the total then `at least` naming the
  Driver, or cleared by `agents set <cr> -`),
  the current Foreman of two recorded, a missing Foreman transcript, and, on a Copilot batch, a held
  agent whose lease is live or that has no lease (`not measured (no lease)`), passing once its
  lease is not confirmed; passing an agent that handed back
  or ended its turn though its file was just written; passing, with the unrecorded subagents
  that run or cannot be read (and a held Driver's own subagent, an earlier Foreman's main
  transcript) listed apart under a heading and never judged, ended ones not listed; `--stopped`
  passing a held running agent on its stem or its bare id (writing nothing without `--yes`), the
  current Foreman's session id, refused for a subagent the batch does not hold, an earlier
  Foreman's session id, an unknown name, an ended agent and the
  stack agent, and never past another held running agent or a record cause; passing too a held
  agent whose transcript cannot be read (cut: the final cost then needs `--unpriced`); a
  pricing failure refused the same way, naming the cause, `close` again once fixed, and
  `close --unpriced` then `close --unpriced --yes` on the user's yes; `--unpriced` showing
  `Spent: unknown: <cause>` and deleting nothing without `--yes`, passing a failed Copilot
  `copilot-session-usage` run with a cause that holds no path, refused on a batch whose cost can
  be priced and never past a record cause (test:
  test_cost_t3code.py::test_unpriced_passes_only_the_pricing_refusal); the declaration kept in the record
  (`stopped_agents`), under Cost in `batch-NN.md` and in what `close --yes` prints, and absent
  from a record closed without the flag; a reopened batch named as such; then the final cost
  printed (with a call made after the last `pause`) and the folder deleted by `close --yes`, the
  dropped CR's worktree and branch by the Chief of Staff's git (unit: parallel);
- the batch's record: `open` writes `5-archives/batches/batch-NN.json` as running; `close` names
  the record and the retro's destination, touching nothing without `--yes`, on an archive
  collision or on a planted `batch-NN.md` (exit 3, all put back); then the closed JSON (cost,
  CRs, archives) and the Markdown (table, cost, the retro byte for byte), no `retro.md` in any
  CR archive, the records neither listed nor counted on the board; no retro printing `retro: no
  retro`; `status`'s `last closed` line and the no-batch refusal's tail; the next number read
  from the records (unit: parallel) (test:
  test_opening_and_restore.py::test_the_next_batch_number_is_read_from_the_records);
- in external mode, the batch's records in the surface, never in the CR's PR archive (unit:
  surface-board);
- `chantier validate` on a planning folder with eleven filed CRs and no summary: exit 0, the counts
  line first, every gap printed (more than ten lines), each `no summary` line the matching
  `summary lint` line behind `gap `; on a closed batch's surface (archives with `delivery.md`,
  the batches' records) exit 0 and no `error` line; its findings and refusals (unit: surface-board)
  (test: test_validate.py::test_what_chantier_misreads_is_an_error_and_exits_3).

## Adding a case

A new check goes in one of two places, and nowhere else.

- It joins a case of an existing unit, or a new case in that unit's list in `UNITS`, when it
  needs a batch to run: a scripted Foreman or Driver, a forge, a worktree, a close. Read the
  unit's budget: a case that pushes a unit over it only warns, but the budget is what keeps the
  whole run short, so the unit's literal is edited with the case.
- It goes to pytest, in `skills/chantier/scripts/cli/tests/`, when it is a refusal or a figure
  the CLI gives on a prepared state: write the state (a `batch.json` edited, a transcript on
  disk), call the CLI in-process with the `chantier` fixture, parametrize, and keep `just test`
  within its budget (see AGENTS.md).

Never a new unit without the user's word: a unit is a new process and a new world, and its
budget joins the wall time. A unit over its budget warns and only a hung unit fails.

Every new check maps to its bullet in the coverage list above, with `(unit: <name>)` or `(test:
<file>::<test>)`; `test_scenario_coverage.py` fails when a bullet names a unit or a test that
does not exist. Add a bullet when the check is a new behaviour.
