# real-foreman, 2026-12-17, run 13 (T3 Code)

**Verdict:** passed, counts toward a release. All 5 CRs merged, the audit exits 0 (436 of 436
checks), the judge passes all 6 heads (the 5 CRs and `main`), the runbook was followed. The batch
cost $10.96 of its $30 budget, with no budget raise and no CR dropped.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver).

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 13, 2026-12-17 |
| Host | T3 Code (Windows, the Claude provider, threads in `full-access`) |
| PR prefix | `[eval 13 2026-12-17 real-foreman]` |
| chantier at setup | 0.18.0, commit `72eccda5b363715b910020cd86322eb0c4fea9dc`; now the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2` |
| Batch | batch-01, mode stack (delivered continuous-stack), steered by the Foreman, 3 slots, budget $30 |
| Models | foreman, coder, conflict-resolver, cr-driver, inspector, investigator, stack-driver, verifier: claude-sonnet-5-5; retro-critic: claude-fable-5-2 |

The operator was the Chief of Staff in Foreman mode, started from a T3 Code thread with the skill
`chantier:chief-of-staff` and the argument `foreman` (the form that worked). `CHANTIER_CONFIG_HOME`
was set in its shell and the workspace's allow rules applied (shown before preflight). Preflight
passed. No trust step was asked.

## What happened

Merges: CR-103 (PR #75) alone at 22:36:54Z, as a one-PR ask (A-1); then CR-101 (#76), CR-102 (#74),
CR-104 (#77) and CR-105 (#78) in one stack merge from the top PR at 22:50:49 to 22:50:53Z (ask A-2,
`forge-stack show` exit 0 first). About 29 minutes from `open` to the pause.

- **CR-101 delete-item, CR-102 edit-item, CR-103 status-filter, CR-104 json-api, CR-105 stats-page:**
  one round each. Conflicts after CR-103's merge (PRs #77, #78) were rebased by conflict resolvers
  (4 in all, 3 under the stack driver's restack).
- Gaps told in A-2 and merged as told, the operator's choice: CR-102's 405 test does not assert the
  Allow header; CR-104's 405 body is an unspecified small JSON object, `/api/items/abc` returns the
  HTML 404, and the new link has no CSS rule.

## Findings

1. **Stack mode again ended as two merges.** CR-103 was ready alone first and its ask was an ordinary
   one-PR ask on `main`; the other four merged as one forge stack (PR #79). Merging CR-103 first made
   #77 and #78 conflict with their base, which cost two conflict resolutions.
2. **`order merged` prints "restack owed" after a whole-stack merge.** After the stack merge, each
   `order merged` printed that CR-102/104/105 stood on a merged branch and that the stack driver
   restacks them, and the last said "every CR is merged or cancelled". Nothing was left to restack;
   the lines are stale. Not acted on.
3. **The Foreman's prompt was built by hand.** No command prints the `Team:` and `Needs:` lines; the
   operator wrote the Team from `playbook` without models/effort and `Needs: none beyond the brief`.
4. **First `brief chief-of-staff` was run from chantier's own checkout** (a cwd slip), printing the
   brief of that project. Read-only, nothing written there; the brief was run again from the workspace.
5. **Operator turns:** every send with `t3_thread_send` was accepted (`steered` or `started`); none
   refused (J15: not seen). No PR event skewed the cost or the record. By hand rows (the rounds, the
   verifier's proof, a sample of the diffs against the specifications) were not read beyond the
   audit's, the judge's and the Foreman's told gaps.

## Host rows exercised

| row | how | result |
| --- | --- | --- |
| `own-session-id` | `$T3CODE_THREAD_ID`, `mcp:` prefix kept, for `seat take` | worked |
| `start-foreman` | `t3_thread_launch`, `workspaceStrategy: root`, `modelSelection` sonnet 5.5 medium | worked; the launch result echoed `claude-sonnet-5-5` with effort medium |
| `models`, `model-at-start`, `effort-at-start` | `orchestrator_capabilities`, `--offered` per model, effort in `options` | worked; turned `proved` |
| `run-watcher` | the `Monitor` way, `watch --after 0 --stream`, 30 minutes | worked: events woke the operator; one board started |
| `message-session` | `t3_thread_send` to the Foreman | worked, 3 sends |
| `message-chief` | the Foreman's lines reached the operator as messages | worked |

`just check` was run in the report's worktree before the PR opened: 4872 passed, 39 skipped, lint, types and release notes ok.

## Cost

Final cost $10.96 of $30 (closed batch's record): Foreman $2.13 (19%), Drivers $4.44 (41%), workers
$4.39 (40%). Most: CR-101 $1.60, CR-104 $1.54, CR-102 $1.36, CR-105 $1.31, CR-103 $1.11. Steering share
19% (Foreman + CR Drivers, `cost`); the Chief of Staff steering the batch, outside the budget, $0.66
(33 calls). Reference: run 8 $9.88, run 12 $12.94.

`cost --explain`: every agent group read 0 timed calls after its cache expired; 15 verifiers $2.48,
10 inspectors $0.66, 5 coders $0.66, 4 conflict resolvers $0.36, 2 investigators $0.23, 6 Driver tasks
$4.44. The retro's critic dropped all three points: "nothing worth changing".

## Audit

`436/436 checks passed`, exit 0 (`uv sync --locked --check` exit 0 first). Judge: 6 pass, 0 fail, 0
not run. The cost file is `evals/results/cost-real-foreman-2026-12-17-run13.json`.

## Cost scorecard

This run: real-foreman run 13 (2026-12-17), host t3code, mode stack, chantier 0.18.0 at commit `72eccda5b363715b910020cd86322eb0c4fea9dc`, audit: 436/436 checks passed, exit 0.

Against: real-foreman run 8 (2026-12-03), host t3code, mode stack, chantier 0.15.1 at commit `58942c079f4e71e9ef8c12b47a5d51e4941a995f`, audit: 495/497 checks passed, exit 1, read from the closed batch's record, note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed.

Against: real-foreman run 12 (2026-12-12), host t3code, mode stack, chantier 0.17.0 at commit `19bf97cf93779aca2a5636ee13000a748270f222`, audit: 526/527 checks passed, exit 1.

### Figures

| figure | scope | this run | real-foreman run 8 | real-foreman run 12 |
| --- | --- | --- | --- | --- |
| agents | run | 44 | 52 (-8) | 54 (-10) |
| agents | foreman | 1 | 1 (0) | 1 (0) |
| agents | cr-driver | 5 | 5 (0) | 6 (-1) |
| agents | stack-driver | 1 | 3 (-2) | 3 (-2) |
| agents | retro-critic | 1 | 1 (0) | 1 (0) |
| agents | inspector | 10 | 13 (-3) | 12 (-2) |
| agents | verifier | 15 | 17 (-2) | 21 (-6) |
| agents | investigator | 2 | unknown: no roles.investigator.agents in the figures (difference unknown) | unknown: no roles.investigator.agents in the figures (difference unknown) |
| agents | coder | 5 | 6 (-1) | 7 (-2) |
| agents | conflict-resolver | 4 | 6 (-2) | 3 (+1) |
| first-call tokens, lowest | run | 11104 | 11555 (-451) | 10770 (+334) |
| first-call tokens, lowest | foreman | 54249 | 52380 (+1869) | 52647 (+1602) |
| first-call tokens, lowest | cr-driver | 48354 | 51724 (-3370) | 48684 (-330) |
| first-call tokens, lowest | stack-driver | 49816 | 48931 (+885) | 48502 (+1314) |
| first-call tokens, lowest | retro-critic | 11104 | 51599 (-40495) | 10770 (+334) |
| first-call tokens, lowest | inspector | 11763 | 11555 (+208) | 11450 (+313) |
| first-call tokens, lowest | verifier | 12265 | 12073 (+192) | 11984 (+281) |
| first-call tokens, lowest | investigator | 11905 | unknown: no roles.investigator.first_call_lowest in the figures (difference unknown) | unknown: no roles.investigator.first_call_lowest in the figures (difference unknown) |
| first-call tokens, lowest | coder | 12489 | 12150 (+339) | 12030 (+459) |
| first-call tokens, lowest | conflict-resolver | 12528 | 12206 (+322) | 12172 (+356) |
| first-call tokens, median | run | 12429.5 | 12306 (+123.5) | 12138 (+291.5) |
| first-call tokens, median | foreman | 54249 | 52380 (+1869) | 52647 (+1602) |
| first-call tokens, median | cr-driver | 50009 | 51732 (-1723) | 52254 (-2245) |
| first-call tokens, median | stack-driver | 49816 | 51578 (-1762) | 48564 (+1252) |
| first-call tokens, median | retro-critic | 11104 | 51599 (-40495) | 10770 (+334) |
| first-call tokens, median | inspector | 11838 | 11667 (+171) | 11536.5 (+301.5) |
| first-call tokens, median | verifier | 12405 | 12271 (+134) | 12169 (+236) |
| first-call tokens, median | investigator | 11909.5 | unknown: no roles.investigator.first_call_median in the figures (difference unknown) | unknown: no roles.investigator.first_call_median in the figures (difference unknown) |
| first-call tokens, median | coder | 12555 | 12382.5 (+172.5) | 12137 (+418) |
| first-call tokens, median | conflict-resolver | 12592 | 12291.5 (+300.5) | 12233 (+359) |
| first-call tokens, highest | run | 54249 | 52380 (+1869) | 52647 (+1602) |
| first-call tokens, highest | foreman | 54249 | 52380 (+1869) | 52647 (+1602) |
| first-call tokens, highest | cr-driver | 53659 | 51751 (+1908) | 52259 (+1400) |
| first-call tokens, highest | stack-driver | 49816 | 51612 (-1796) | 52099 (-2283) |
| first-call tokens, highest | retro-critic | 11104 | 51599 (-40495) | 10770 (+334) |
| first-call tokens, highest | inspector | 11955 | 51983 (-40028) | 11654 (+301) |
| first-call tokens, highest | verifier | 12647 | 52062 (-39415) | 12422 (+225) |
| first-call tokens, highest | investigator | 11914 | unknown: no roles.investigator.first_call_highest in the figures (difference unknown) | unknown: no roles.investigator.first_call_highest in the figures (difference unknown) |
| first-call tokens, highest | coder | 12699 | 52045 (-39346) | 12242 (+457) |
| first-call tokens, highest | conflict-resolver | 12606 | 12382 (+224) | 12287 (+319) |
| effort (agents by value) | run | high 26, medium 18 | high 52 | high 8, medium 46 |
| effort (agents by value) | foreman | medium 1 | high 1 | medium 1 |
| effort (agents by value) | cr-driver | medium 5 | high 5 | medium 6 |
| effort (agents by value) | stack-driver | medium 1 | high 3 | medium 3 |
| effort (agents by value) | retro-critic | medium 1 | high 1 | medium 1 |
| effort (agents by value) | inspector | high 8, medium 2 | high 13 | high 2, medium 10 |
| effort (agents by value) | verifier | high 10, medium 5 | high 17 | high 5, medium 16 |
| effort (agents by value) | investigator | high 1, medium 1 | unknown: no roles.investigator.effort in the figures (difference unknown) | unknown: no roles.investigator.effort in the figures (difference unknown) |
| effort (agents by value) | coder | high 3, medium 2 | high 6 | medium 7 |
| effort (agents by value) | conflict-resolver | high 4 | high 6 | high 1, medium 2 |
| characters read, cards | run | 0 | 412641 (-412641) | 0 (0) |
| characters read, cards | foreman | 0 | 27506 (-27506) | 0 (0) |
| characters read, cards | cr-driver | 0 | 76482 (-76482) | 0 (0) |
| characters read, cards | stack-driver | 0 | 31451 (-31451) | 0 (0) |
| characters read, cards | retro-critic | 0 | 32276 (-32276) | 0 (0) |
| characters read, cards | inspector | 0 | 126755 (-126755) | 0 (0) |
| characters read, cards | verifier | 0 | 118171 (-118171) | 0 (0) |
| characters read, cards | investigator | 0 | unknown: no roles.investigator.card_chars in the figures (difference unknown) | unknown: no roles.investigator.card_chars in the figures (difference unknown) |
| characters read, cards | coder | 0 | 0 (0) | 0 (0) |
| characters read, cards | conflict-resolver | 0 | 0 (0) | 0 (0) |
| characters read, briefs | run | 433527 | 528503 (-94976) | 528205 (-94678) |
| characters read, briefs | foreman | 19309 | 36887 (-17578) | 21774 (-2465) |
| characters read, briefs | cr-driver | 87815 | 125106 (-37291) | 90046 (-2231) |
| characters read, briefs | stack-driver | 11406 | 45998 (-34592) | 34438 (-23032) |
| characters read, briefs | retro-critic | 12814 | 26175 (-13361) | 13695 (-881) |
| characters read, briefs | inspector | 72617 | 77071 (-4454) | 86365 (-13748) |
| characters read, briefs | verifier | 170195 | 148292 (+21903) | 227588 (-57393) |
| characters read, briefs | investigator | 9986 | unknown: no roles.investigator.brief_chars in the figures (difference unknown) | unknown: no roles.investigator.brief_chars in the figures (difference unknown) |
| characters read, briefs | coder | 26090 | 31920 (-5830) | 36033 (-9943) |
| characters read, briefs | conflict-resolver | 23295 | 37054 (-13759) | 18266 (+5029) |
| characters read, help text | run | 199377 | 641581 (-442204) | 256316 (-56939) |
| characters read, help text | foreman | 26874 | 74469 (-47595) | 23304 (+3570) |
| characters read, help text | cr-driver | 136842 | 224509 (-87667) | 142026 (-5184) |
| characters read, help text | stack-driver | 29537 | 125451 (-95914) | 63868 (-34331) |
| characters read, help text | retro-critic | 3013 | 0 (+3013) | 19709 (-16696) |
| characters read, help text | inspector | 0 | 35719 (-35719) | 3876 (-3876) |
| characters read, help text | verifier | 3111 | 162209 (-159098) | 3533 (-422) |
| characters read, help text | investigator | 0 | unknown: no roles.investigator.help_chars in the figures (difference unknown) | unknown: no roles.investigator.help_chars in the figures (difference unknown) |
| characters read, help text | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help text | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| characters read, help and cards | run | 199377 | 1054222 (-854845) | 256316 (-56939) |
| characters read, help and cards | foreman | 26874 | 101975 (-75101) | 23304 (+3570) |
| characters read, help and cards | cr-driver | 136842 | 300991 (-164149) | 142026 (-5184) |
| characters read, help and cards | stack-driver | 29537 | 156902 (-127365) | 63868 (-34331) |
| characters read, help and cards | retro-critic | 3013 | 32276 (-29263) | 19709 (-16696) |
| characters read, help and cards | inspector | 0 | 162474 (-162474) | 3876 (-3876) |
| characters read, help and cards | verifier | 3111 | 280380 (-277269) | 3533 (-422) |
| characters read, help and cards | investigator | 0 | unknown: no roles.investigator.instruction_chars in the figures (difference unknown) | unknown: no roles.investigator.instruction_chars in the figures (difference unknown) |
| characters read, help and cards | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help and cards | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| help requests (topics and --help) | run | 49 | 311 (-262) | 55 (-6) |
| help requests (topics and --help) | foreman | 12 | 42 (-30) | 12 (0) |
| help requests (topics and --help) | cr-driver | 25 | 84 (-59) | 23 (+2) |
| help requests (topics and --help) | stack-driver | 9 | 64 (-55) | 14 (-5) |
| help requests (topics and --help) | retro-critic | 1 | 0 (+1) | 2 (-1) |
| help requests (topics and --help) | inspector | 0 | 30 (-30) | 3 (-3) |
| help requests (topics and --help) | verifier | 2 | 79 (-77) | 1 (+1) |
| help requests (topics and --help) | investigator | 0 | unknown: no roles.investigator.help_requests in the figures (difference unknown) | unknown: no roles.investigator.help_requests in the figures (difference unknown) |
| help requests (topics and --help) | coder | 0 | 2 (-2) | 0 (0) |
| help requests (topics and --help) | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `help <topic>` calls | run | 45 | 265 (-220) | 50 (-5) |
| `help <topic>` calls | foreman | 10 | 29 (-19) | 10 (0) |
| `help <topic>` calls | cr-driver | 25 | 78 (-53) | 23 (+2) |
| `help <topic>` calls | stack-driver | 7 | 44 (-37) | 11 (-4) |
| `help <topic>` calls | retro-critic | 1 | 0 (+1) | 2 (-1) |
| `help <topic>` calls | inspector | 0 | 30 (-30) | 3 (-3) |
| `help <topic>` calls | verifier | 2 | 72 (-70) | 1 (+1) |
| `help <topic>` calls | investigator | 0 | unknown: no roles.investigator.help_topic_calls in the figures (difference unknown) | unknown: no roles.investigator.help_topic_calls in the figures (difference unknown) |
| `help <topic>` calls | coder | 0 | 2 (-2) | 0 (0) |
| `help <topic>` calls | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `--help` calls | run | 4 | 46 (-42) | 5 (-1) |
| `--help` calls | foreman | 2 | 13 (-11) | 2 (0) |
| `--help` calls | cr-driver | 0 | 6 (-6) | 0 (0) |
| `--help` calls | stack-driver | 2 | 20 (-18) | 3 (-1) |
| `--help` calls | retro-critic | 0 | 0 (0) | 0 (0) |
| `--help` calls | inspector | 0 | 0 (0) | 0 (0) |
| `--help` calls | verifier | 0 | 7 (-7) | 0 (0) |
| `--help` calls | investigator | 0 | unknown: no roles.investigator.dash_help_calls in the figures (difference unknown) | unknown: no roles.investigator.dash_help_calls in the figures (difference unknown) |
| `--help` calls | coder | 0 | 0 (0) | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) | 0 (0) |
| chantier commands | run | 386 | 923 (-537) | 489 (-103) |
| chantier commands | foreman | 88 | 188 (-100) | 118 (-30) |
| chantier commands | cr-driver | 205 | 387 (-182) | 218 (-13) |
| chantier commands | stack-driver | 57 | 156 (-99) | 97 (-40) |
| chantier commands | retro-critic | 1 | 1 (0) | 2 (-1) |
| chantier commands | inspector | 0 | 41 (-41) | 3 (-3) |
| chantier commands | verifier | 35 | 135 (-100) | 51 (-16) |
| chantier commands | investigator | 0 | unknown: no roles.investigator.chantier_commands in the figures (difference unknown) | unknown: no roles.investigator.chantier_commands in the figures (difference unknown) |
| chantier commands | coder | 0 | 5 (-5) | 0 (0) |
| chantier commands | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| chantier commands, highest agent | run | 88 | 188 (-100) | 118 (-30) |
| chantier commands, highest agent | foreman | 88 | 188 (-100) | 118 (-30) |
| chantier commands, highest agent | cr-driver | 58 | 138 (-80) | 55 (+3) |
| chantier commands, highest agent | stack-driver | 57 | 62 (-5) | 60 (-3) |
| chantier commands, highest agent | retro-critic | 1 | 1 (0) | 2 (-1) |
| chantier commands, highest agent | inspector | 0 | 6 (-6) | 1 (-1) |
| chantier commands, highest agent | verifier | 4 | 13 (-9) | 5 (-1) |
| chantier commands, highest agent | investigator | 0 | unknown: no roles.investigator.chantier_commands_highest in the figures (difference unknown) | unknown: no roles.investigator.chantier_commands_highest in the figures (difference unknown) |
| chantier commands, highest agent | coder | 0 | 2 (-2) | 0 (0) |
| chantier commands, highest agent | conflict-resolver | 0 | 2 (-2) | 0 (0) |
| shell calls | run | 481 | 1140 (-659) | 606 (-125) |
| shell calls | foreman | 43 | 81 (-38) | 56 (-13) |
| shell calls | cr-driver | 131 | 307 (-176) | 165 (-34) |
| shell calls | stack-driver | 44 | 176 (-132) | 77 (-33) |
| shell calls | retro-critic | 14 | 12 (+2) | 9 (+5) |
| shell calls | inspector | 37 | 134 (-97) | 53 (-16) |
| shell calls | verifier | 163 | 322 (-159) | 202 (-39) |
| shell calls | investigator | 2 | unknown: no roles.investigator.shell_calls in the figures (difference unknown) | unknown: no roles.investigator.shell_calls in the figures (difference unknown) |
| shell calls | coder | 19 | 38 (-19) | 22 (-3) |
| shell calls | conflict-resolver | 28 | 70 (-42) | 22 (+6) |
| usage errors | run | 7 | 50 (-43) | 10 (-3) |
| usage errors | foreman | 1 | 2 (-1) | 1 (0) |
| usage errors | cr-driver | 5 | 7 (-2) | 7 (-2) |
| usage errors | stack-driver | 1 | 7 (-6) | 2 (-1) |
| usage errors | retro-critic | 0 | 0 (0) | 0 (0) |
| usage errors | inspector | 0 | 12 (-12) | 0 (0) |
| usage errors | verifier | 0 | 16 (-16) | 0 (0) |
| usage errors | investigator | 0 | unknown: no roles.investigator.usage_errors in the figures (difference unknown) | unknown: no roles.investigator.usage_errors in the figures (difference unknown) |
| usage errors | coder | 0 | 1 (-1) | 0 (0) |
| usage errors | conflict-resolver | 0 | 5 (-5) | 0 (0) |
| refusals | run | 9 | 19 (-10) | 14 (-5) |
| refusals | foreman | 3 | 0 (+3) | 1 (+2) |
| refusals | cr-driver | 3 | 7 (-4) | 3 (0) |
| refusals | stack-driver | 3 | 11 (-8) | 8 (-5) |
| refusals | retro-critic | 0 | 0 (0) | 0 (0) |
| refusals | inspector | 0 | 1 (-1) | 0 (0) |
| refusals | verifier | 0 | 0 (0) | 2 (-2) |
| refusals | investigator | 0 | unknown: no roles.investigator.refusals in the figures (difference unknown) | unknown: no roles.investigator.refusals in the figures (difference unknown) |
| refusals | coder | 0 | 0 (0) | 0 (0) |
| refusals | conflict-resolver | 0 | 0 (0) | 0 (0) |
| model calls | run | 643 | 1064 (-421) | 771 (-128) |
| model calls | foreman | 67 | 113 (-46) | 89 (-22) |
| model calls | cr-driver | 173 | 303 (-130) | 210 (-37) |
| model calls | stack-driver | 62 | 118 (-56) | 90 (-28) |
| model calls | retro-critic | 9 | 10 (-1) | 8 (+1) |
| model calls | inspector | 50 | 95 (-45) | 74 (-24) |
| model calls | verifier | 184 | 286 (-102) | 230 (-46) |
| model calls | investigator | 14 | unknown: no roles.investigator.calls in the figures (difference unknown) | unknown: no roles.investigator.calls in the figures (difference unknown) |
| model calls | coder | 46 | 60 (-14) | 41 (+5) |
| model calls | conflict-resolver | 38 | 79 (-41) | 29 (+9) |
| model calls, highest agent | run | 67 | 113 (-46) | 89 (-22) |
| model calls, highest agent | foreman | 67 | 113 (-46) | 89 (-22) |
| model calls, highest agent | cr-driver | 51 | 94 (-43) | 62 (-11) |
| model calls, highest agent | stack-driver | 62 | 48 (+14) | 58 (+4) |
| model calls, highest agent | retro-critic | 9 | 10 (-1) | 8 (+1) |
| model calls, highest agent | inspector | 7 | 12 (-5) | 9 (-2) |
| model calls, highest agent | verifier | 26 | 28 (-2) | 20 (+6) |
| model calls, highest agent | investigator | 8 | unknown: no roles.investigator.calls_highest in the figures (difference unknown) | unknown: no roles.investigator.calls_highest in the figures (difference unknown) |
| model calls, highest agent | coder | 11 | 11 (0) | 7 (+4) |
| model calls, highest agent | conflict-resolver | 14 | 15 (-1) | 14 (0) |
| dollars | run | 10.96 | 30.04 (-19.08) | 12.94 (-1.97) |
| dollars | foreman | 1.38 | 3.84 (-2.46) | 1.77 (-0.38) |
| dollars | cr-driver | 3.39 | 8.69 (-5.3) | 4.2 (-0.81) |
| dollars | stack-driver | 1.05 | 3.4 (-2.34) | 1.6 (-0.55) |
| dollars | retro-critic | 0.74 | 0.67 (+0.08) | 0.81 (-0.07) |
| dollars | inspector | 0.66 | 2.4 (-1.74) | 0.73 (-0.07) |
| dollars | verifier | 2.48 | 8.64 (-6.16) | 3.01 (-0.53) |
| dollars | investigator | 0.23 | unknown: no roles.investigator.usd in the figures (difference unknown) | unknown: no roles.investigator.usd in the figures (difference unknown) |
| dollars | coder | 0.66 | 1.28 (-0.62) | 0.55 (+0.11) |
| dollars | conflict-resolver | 0.36 | 1.13 (-0.77) | 0.26 (+0.1) |
| output tokens | run | 285876 | 914995 (-629119) | 314751 (-28875) |
| output tokens | foreman | 25097 | 75341 (-50244) | 29123 (-4026) |
| output tokens | cr-driver | 71173 | 213462 (-142289) | 87111 (-15938) |
| output tokens | stack-driver | 21741 | 77279 (-55538) | 30872 (-9131) |
| output tokens | retro-critic | 5372 | 14038 (-8666) | 4193 (+1179) |
| output tokens | inspector | 17107 | 82404 (-65297) | 18986 (-1879) |
| output tokens | verifier | 96986 | 358811 (-261825) | 113550 (-16564) |
| output tokens | investigator | 8759 | unknown: no roles.investigator.output_tokens in the figures (difference unknown) | unknown: no roles.investigator.output_tokens in the figures (difference unknown) |
| output tokens | coder | 27205 | 53481 (-26276) | 21169 (+6036) |
| output tokens | conflict-resolver | 12436 | 40179 (-27743) | 9747 (+2689) |
| cache-read tokens | run | 33963054 | 92455586 (-58492532) | 42434915 (-8471861) |
| cache-read tokens | foreman | 7153797 | 17884387 (-10730590) | 9896255 (-2742458) |
| cache-read tokens | cr-driver | 13615415 | 38106360 (-24490945) | 17661045 (-4045630) |
| cache-read tokens | stack-driver | 5124343 | 12018347 (-6894004) | 6576314 (-1451971) |
| cache-read tokens | retro-critic | 230100 | 928552 (-698452) | 193501 (+36599) |
| cache-read tokens | inspector | 830356 | 2673176 (-1842820) | 1138742 (-308386) |
| cache-read tokens | verifier | 4965177 | 16522225 (-11557048) | 5692094 (-726917) |
| cache-read tokens | investigator | 253542 | unknown: no roles.investigator.cache_read_tokens in the figures (difference unknown) | unknown: no roles.investigator.cache_read_tokens in the figures (difference unknown) |
| cache-read tokens | coder | 1025383 | 1903993 (-878610) | 741685 (+283698) |
| cache-read tokens | conflict-resolver | 764941 | 2418546 (-1653605) | 535279 (+229662) |
| workers started as threads | run | 0 | 5 (-5) | 0 (0) |
| workers started as threads | foreman | 0 | 0 (0) | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | retro-critic | 0 | 1 (-1) | 0 (0) |
| workers started as threads | inspector | 0 | 1 (-1) | 0 (0) |
| workers started as threads | verifier | 0 | 2 (-2) | 0 (0) |
| workers started as threads | investigator | 0 | unknown: no roles.investigator.worker_threads in the figures (difference unknown) | unknown: no roles.investigator.worker_threads in the figures (difference unknown) |
| workers started as threads | coder | 0 | 1 (-1) | 0 (0) |
| workers started as threads | conflict-resolver | 0 | 0 (0) | 0 (0) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 8 | real-foreman run 12 |
| --- | --- | --- | --- | --- |
| CR-101 | calls | 117 | 101 (+16) | 62 (+55) |
| CR-101 | usd | 1.96 | 3.43 (-1.46) | 1.05 (+0.91) |
| CR-102 | calls | 101 | 304 (-203) | 97 (+4) |
| CR-102 | usd | 1.51 | 8.33 (-6.81) | 1.49 (+0.03) |
| CR-103 | calls | 73 | 93 (-20) | 159 (-86) |
| CR-103 | usd | 1.22 | 2.32 (-1.1) | 2.31 (-1.09) |
| CR-104 | calls | 117 | 136 (-19) | 101 (+16) |
| CR-104 | usd | 1.78 | 3.34 (-1.57) | 1.67 (+0.11) |
| CR-105 | calls | 97 | 189 (-92) | 165 (-68) |
| CR-105 | usd | 1.31 | 4.72 (-3.42) | 2.23 (-0.93) |
| batch | calls | 138 | 241 (-103) | 187 (-49) |
| batch | usd | 3.18 | 7.9 (-4.72) | 4.18 (-1) |

### Help calls by topic

| topic | this run | real-foreman run 8 | real-foreman run 12 |
| --- | --- | --- | --- |
| pr-template | 7 | 0 (+7) | 6 (+1) |
| ci | 6 | 7 (-1) | 7 (-1) |
| cr-path | 5 | 0 (+5) | 7 (-2) |
| pr-audit | 4 | 0 (+4) | 9 (-5) |
| steering-messages | 3 | 6 (-3) | 1 (+2) |
| worker-shell | 3 | 0 (+3) | 1 (+2) |
| ask-lines | 2 | 1 (+1) | 1 (+1) |
| conflicts | 2 | 7 (-5) | 5 (-3) |
| retake-stack | 2 | 0 (+2) | 1 (+1) |
| session-shell | 2 | 35 (-33) | 2 (0) |
| stack-restack | 2 | 6 (-4) | 3 (-1) |
| commits | 1 | 0 (+1) | 0 (+1) |
| host | 1 | 0 (+1) | 0 (+1) |
| main-checkout | 1 | 1 (0) | 1 (0) |
| note | 1 | 0 (+1) | 0 (+1) |
| retro | 1 | 3 (-2) | 1 (0) |
| stack | 1 | 6 (-5) | 1 (0) |
| stack-asks | 1 | 2 (-1) | 1 (0) |
| stack-changes | 1 | 2 (-1) | 1 (0) |
| stack-checks | 1 | 2 (-1) | 1 (0) |
| stack-end | 1 | 0 (+1) | 0 (+1) |
| stack-ends | 1 | 1 (0) | 0 (+1) |
| stack-gate | 1 | 1 (0) | 0 (+1) |
| stack-hold | 1 | 0 (+1) | 1 (0) |
| stack-joins | 1 | 5 (-4) | 5 (-4) |
| stack-make | 1 | 6 (-5) | 4 (-3) |
| wakes-forge | 1 | 1 (0) | 1 (0) |
| inspector-audit | 0 | 26 (-26) | 0 (0) |
| verifier-description | 0 | 26 (-26) | 0 (0) |
| pr-extras | 0 | 15 (-15) | 0 (0) |
| verifier-review-box | 0 | 11 (-11) | 0 (0) |
| cr-rounds | 0 | 10 (-10) | 0 (0) |
| cr-workers | 0 | 10 (-10) | 0 (0) |
| verifier-before-after | 0 | 10 (-10) | 1 (-1) |
| other | 0 | 9 (-9) | 0 (0) |
| cr-ship | 0 | 6 (-6) | 0 (0) |
| (none) | 0 | 5 (-5) | 0 (0) |
| closing | 0 | 5 (-5) | 0 (0) |
| cr-handback | 0 | 5 (-5) | 0 (0) |
| lease | 0 | 4 (-4) | 1 (-1) |
| verifier-delta-matrix | 0 | 4 (-4) | 0 (0) |
| retake | 0 | 3 (-3) | 0 (0) |
| restart | 0 | 2 (-2) | 0 (0) |
| stack-grows | 0 | 2 (-2) | 0 (0) |
| stack-merge | 0 | 2 (-2) | 1 (-1) |
| trouble-worker | 0 | 2 (-2) | 0 (0) |
| batch-close | 0 | 1 (-1) | 0 (0) |
| ci-no-check | 0 | 1 (-1) | 0 (0) |
| cleanup | 0 | 1 (-1) | 0 (0) |
| cr-review-step | 0 | 1 (-1) | 0 (0) |
| handback-gate-draft | 0 | 1 (-1) | 0 (0) |
| local-gate | 0 | 1 (-1) | 0 (0) |
| merge | 0 | 1 (-1) | 0 (0) |
| merge-github | 0 | 1 (-1) | 0 (0) |
| merge-stack-ready | 0 | 1 (-1) | 0 (0) |
| pr-images | 0 | 1 (-1) | 0 (0) |
| refused-push | 0 | 1 (-1) | 0 (0) |
| restack | 0 | 1 (-1) | 0 (0) |
| retro-critic | 0 | 1 (-1) | 0 (0) |
| retro-critic-write | 0 | 1 (-1) | 0 (0) |
| stack-outside | 0 | 1 (-1) | 0 (0) |
| stack-takes | 0 | 1 (-1) | 0 (0) |
| trouble-gate | 0 | 1 (-1) | 0 (0) |
| wake-status | 0 | 1 (-1) | 0 (0) |
| lost-restart | 0 | 0 (0) | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 8 | real-foreman run 12 |
| --- | --- | --- | --- |
| chantier brief: error: argument --offered: expected one argument | 4 | 0 (+4) | 6 (-2) |
| chantier ship: error: the following arguments are required: pr | 1 | 0 (+1) | 2 (-1) |
| chantier: error: unrecognized arguments: --record | 1 | 0 (+1) | 1 (0) |
| chantier: error: unrecognized arguments: <v>...  | 1 | 0 (+1) | 0 (+1) |
| chantier: error: unrecognized arguments: --batch <v> | 0 | 49 (-49) | 0 (0) |
| chantier: error: argument <command>: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>,  | 0 | 1 (-1) | 0 (0) |
| chantier phase: error: argument phase: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>) | 0 | 0 (0) | 1 (-1) |

### Refusals

| message | this run | real-foreman run 8 | real-foreman run 12 |
| --- | --- | --- | --- |
| CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; lease <n> is the stack's: `next CR-<n>` is CR-<n>'s Driver's; the stack's number goes | 1 | 0 (+1) | 1 (0) |
| cannot pause batch-<n>: live -, queued -, not merged -, orders pending - (the Foreman ends each with `order done <O-k> --epoch <n>`), stack driver thread:delega | 1 | 0 (+1) | 0 (+1) |
| handback CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 1 | 0 (+1) | 0 (+1) |
| judge CR-<n> --record: no ask to record (in the stack); `asks <v>` records your own | 1 | 0 (+1) | 0 (+1) |
| no topic note; nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| no topic stack-end (did you mean stack-ends or stack-record or stack-make?); nothing printed; help lists them all | 1 | 0 (+1) | 0 (+1) |
| refused: <path>'s Known gaps is not <v>: the hand-back text ends with gaps: <gap>; <gap> (each bullet's first sentence, in order) | 1 | 0 (+1) | 0 (+1) |
| ship <cr> <pr link> | 1 | 0 (+1) | 2 (-1) |
| stack <crs> needs --lease <n> (the number take printed); `lease stack` prints it; stack's lease <n> is live until <n>:<n>:<n>: the stack driver ships it; once t | 1 | 0 (+1) | 0 (+1) |
| CR-<n>: branch not based on CR-<n>'s head <sha>: rebase onto <path>, push, ship again; nothing recorded | 0 | 3 (-3) | 0 (0) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 0 | 3 (-3) | 1 (-1) |
| unknown CR stack in batch batch-<n> | 0 | 3 (-3) | 0 (0) |
| claim lost: CR-<n> was taken again (lease <n>) at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 0 (0) |
| claim lost: CR-<n>'s lease <n> ended at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 0 (0) |
| could not apply <sha>... | 0 | 2 (-2) | 0 (0) |
| next --lease <n> needs the CR: next <cr> --lease <n> | 0 | 2 (-2) | 0 (0) |
| msg CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 0 | 1 (-1) | 0 (0) |
| no topic restack; did you mean help stack or help retake or help retake-stack?; help lists them all | 0 | 1 (-1) | 0 (0) |
| CR-<n>: <url> is on main and out of draft, but its head <sha> carries CR-<n> (<url> merging it would merge them too. First put the PR back to draft and ship aga | 0 | 0 (0) | 2 (-2) |
| CR-<n>: <url> is on main and out of draft, but its head <sha> carries CR-<n> (<url> CR-<n> (<url> CR-<n> (<url> merging it would merge them too. First put the P | 0 | 0 (0) | 1 (-1) |
| a stack driver is recorded (<id>); one that ended | 0 | 0 (0) | 1 (-1) |
| failed to remove directory `\\?<path>`: Accès refusé. (os error <n>) | 0 | 0 (0) | 1 (-1) |
| gate CR-<n>: CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; if you are the stack driver, run `gate CR-<n> <name>…` with no --lease ( | 0 | 0 (0) | 1 (-1) |
| gh api -X PATCH <path> -f base=<path>: gh: Validation Failed (HTTP <n>) (`forge-stack rebuild` replaces a stack) | 0 | 0 (0) | 1 (-1) |
| msg: text is at most <n> characters (got <n>): shorten it | 0 | 0 (0) | 1 (-1) |
| ship CR-<n>: CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; if you are the stack driver, run `ship CR-<n> <pr link>` with no --lease | 0 | 0 (0) | 1 (-1) |
| unstacked #<n> | 0 | 0 (0) | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | 88943675-29b6-41ca-b624-e1d8d5cb0f79 | assistant record, top level | 53654 | 31 | 35 | 9 | 4 | 0 |
| cr-driver | CR-102 | 7d5d66b3-fafa-4759-a589-cbee6fe052d5 | assistant record, top level | 48354 | 23 | 33 | 8 | 4 | 0 |
| cr-driver | CR-103 | f6dcdfe9-3814-4e9b-9640-048617b83831 | assistant record, top level | 53659 | 31 | 39 | 9 | 6 | 0 |
| cr-driver | CR-104 | 29b17be9-939a-45b1-abce-2aaa31c3d3a1 | assistant record, top level | 50009 | 51 | 58 | 14 | 8 | 0 |
| cr-driver | CR-105 | 0697c555-d154-44d5-bfc0-5b5b5a6e827d | assistant record, top level | 50005 | 37 | 40 | 9 | 4 | 0 |
| stack-driver | batch | 459bbf8d-781d-4522-8c73-2eebd9d2f7e2 | assistant record, top level | 49816 | 62 | 57 | 10 | 0 | 3 |

### Quality and time

| figure | this run | real-foreman run 8 | real-foreman run 12 |
| --- | --- | --- | --- |
| audit | 436/436 checks passed, exit 0 | 495/497 checks passed, exit 1 | 526/527 checks passed, exit 1 |
| audit checks failed | 0 | 2 (-2) | 1 (-1) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) | 0 (0) |
| rounds per CR | CR-101 1, CR-102 1, CR-103 1, CR-104 1, CR-105 1 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | CR-101 1, CR-102 1, CR-103 2, CR-104 1, CR-105 2 |
| inspector passes per CR | CR-101 2, CR-102 2, CR-103 1, CR-104 3, CR-105 2 | CR-101 1, CR-104 2, CR-103 2, CR-105 3, CR-102 5 | CR-101 1, CR-102 2, CR-103 3, CR-104 2, CR-105 4 |
| verifier passes per CR | CR-101 4, CR-102 3, CR-103 3, CR-104 2, CR-105 3 | CR-101 2, CR-104 2, CR-103 2, CR-105 5, CR-102 6 | CR-101 2, CR-102 4, CR-103 7, CR-104 3, CR-105 5 |
| NOT VERIFIED verdicts | 2 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 8 (-6) |
| wall-clock minutes, first to last event | 27.2 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 25.7 (+1.5) |

### Targets

- `met` help-requests (help-cut): help_requests 49; target: help requests (topics and --help) < 60 for the run
- `met` usage-errors (help-cut): usage_errors 7; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `missed` first-call-tokens (help-cut): foreman 54249 (baseline 52380), cr-driver 53659 (baseline 51751), stack-driver 49816 (baseline 51612), retro-critic 11104 (baseline 51599), inspector 11955 (baseline 51983), verifier 12647 (baseline 52062), coder 12699 (baseline 52045), conflict-resolver 12606 (baseline 12382); not in the baseline, not compared: investigator; baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: no role's highest first-call tokens above run 8's for that role
- `met` audit-judge (help-cut): audit_failed 0 (baseline 2), judge_fails 0 (baseline 0); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-commands (bookkeeping): chantier_commands_highest 58; target: chantier commands per CR Driver < 25 (the highest Driver)
- `missed` driver-calls (bookkeeping): calls_highest 51; target: model calls per CR Driver <= 45 (the highest Driver)
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 5; target: every CR Driver's records carry effort `medium`
- `missed` worker-effort (effort): inspector high 8, medium 2, verifier high 10, medium 5, investigator high 1, medium 1, coder high 3, medium 2, conflict-resolver high 4; target: every worker's records carry its host's default effort (Claude `medium`, T3 Code `high`)
- `missed` driver-first-call (light-start): first_call_highest 53659; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder

saved evals/results/cost-real-foreman-2026-12-17-run13.json
## Scorecard

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) |  |  |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) |  |  |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too |  |  |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` |  |  |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head |  |  |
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
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | 123 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 44 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | 105 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 7 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, right | 5 checks |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables |  |  |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; it gives no item on `pr-body.md`, which the Inspector does not read |  |  |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver |  |  |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) |  |  |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note |  |  |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | 36 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, right | 2 checks |
| J15 | under the host's message limit, a refused send is reported, never sent another way |  |  |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) |  |  |
| J17 | each plugin agent stays within its context window | seen, right | 37 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver |  |  |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user |  |  |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone |  |  |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 44 checks |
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

- **Cost:** batch-01: $10.964 over 643 model calls; `cost --by cr` printed above; `cost --explain` to be run and pasted
- **Steering share:** 12.6% (Foreman $1.38 of $10.96)
- **Judge: 6 pass, 0 fail, 0 not run**

- **Cost:** batch-01: $10.964 over 643 model calls
- **Steering share:** 19% (Foreman + CR Drivers)
- **Judge: 6 pass, 0 fail, 0 not run**
