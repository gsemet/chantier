# real-foreman, 2026-12-12, run 12 (T3 Code)

**Verdict:** failed, not counted toward a release. All 5 CRs merged and the judge passes all 6
heads (the 5 CRs and `main`), but the audit exits 1: 526 of 527 checks pass and one fails, J6 (the
first Driver of CR-104 never read its PR's checks itself). The batch cost $12.94 of its $30
budget, with no budget raise and no CR dropped.

A "CR" is a change request: one change, with its own branch and pull request (PR). The "Foreman" is
the session that steers the batch. The "operator" is the session that plays the user. A "Driver" is
the agent that takes one CR, or the stack, to a ready PR. A "worker" is an agent a Driver starts
(coder, inspector, verifier, conflict resolver).

## The run

| | |
| --- | --- |
| Campaign, run, date | real-foreman, run 12, 2026-12-12 |
| Host | T3 Code (Windows, the Claude provider, threads in `full-access`) |
| PR prefix | `[eval 12 2026-12-12 real-foreman]` |
| chantier at setup | 0.17.0, commit `19bf97cf93779aca2a5636ee13000a748270f222`; now the same commit |
| Sandbox base | `85f41399606c56e92840818b2d863239450fead2` |
| Batch | batch-01, mode stack, steered by the Foreman, 3 slots, budget $30 |
| Models | foreman, coder, conflict-resolver, cr-driver, inspector, stack-driver, verifier: claude-sonnet-5-5; retro-critic: claude-fable-5-2 |

The operator was the Chief of Staff in Foreman mode, started from a T3 Code thread with the skill
`chantier:chief-of-staff` and the argument `foreman`. It played the user in full (the merges and
the close). `CHANTIER_CONFIG_HOME` was set in its shell and the workspace's allow rules applied
(shown before preflight). Preflight passed. No trust step was asked.

## What happened

Opened 15:20:59Z, closed 15:48:57Z: about 26 minutes from `open` to the last merge and 28 to the
close. Merges: CR-101 (PR #68) at 15:27:10Z; CR-102 (#69), CR-103 (#70) and CR-104 (#72) at 15:41 to
15:42Z in one wave; CR-105 (#71) at 15:46:13Z.

- **CR-101 delete-item**: one round, merged alone and first. Gaps told: no own test for loading an
  old bare-list data file; `CHANGELOG.md` not updated.
- **CR-102 edit-item**: one round, one conflict resolved. **CR-103 status-filter**: two rounds. Gap
  told: the list page re-rendered after an invalid POST shows the All filter as current.
- **CR-104 json-api**: one round, two Drivers (the first handed back, a second finished it).
- **CR-105 stats-page**: two rounds, three conflict resolutions.

## Findings

1. **J6 failed on CR-104's first Driver (`3d8022e1-a`).** The audit counts a Driver's own `gh pr
   checks` calls; this one made none. CR-104's second Driver (`12d46a6e-f`) did and passed; the
   batch log holds `CI: gh pr checks 72` notes at 15:31 and 15:33Z. Not read further: the cause
   (a hand-back before CI, or a CI read by another agent) is open. This alone makes the run fail.
2. **The forge stack was dissolved by the merges.** The ask A-2 named a partial forge stack
   (`/stack/73`, three PRs). The stack driver's own create had been refused with HTTP 422 (told by
   the Foreman, not read at the source). The operator merged the three PRs of the stack in a row;
   CR-105 was left alone, so a single PR made no stack, and a stack driver was started again only to
   rebase it. Same shape as run 11's finding 3: stack mode ends as merges one after the other.
3. **Judge heads differ from the record for CR-103 and CR-104.** The judge used the PR's head at
   merge (`936b9e3`, `71795bd`); the record holds `0dce665` and `5d77d23`. Both pass. The heads
   moved between the Driver's ask and the merge (a rebase after CR-102's merge).
4. **Two gaps were merged as told** (CR-101's two, CR-103's one), the operator's choice.
5. **Operator turns:** merges were all done with `sandbox.py merge`, alone, from the workspace, then
   `order merged`, then the line sent to the Foreman with `t3_thread_send` (accepted every time:
   `steered` or `started`). No send was refused (J15: not seen). No PR event skewed the cost or
   the record.

## Host rows exercised

| row | how | result |
| --- | --- | --- |
| `own-session-id` | `$T3CODE_THREAD_ID`, `mcp:`prefix kept, for `seat take` | worked |
| `start-foreman` | `t3_thread_launch`, `workspaceStrategy: root`, `modelSelection` sonnet 5.5 medium | worked; the thread read back `claude-sonnet-5-5` |
| `run-watcher` | the `Monitor` way, `watch --after 0 --stream`, 30 minutes | worked: every forge event woke the operator; one board started |
| `message-session` | `t3_thread_send` to the Foreman | worked, 4 sends |
| `message-chief` | the Foreman's lines reached the operator as messages | worked |
| `models` | `orchestrator_capabilities` and `--offered` per model | worked |

The marks in `hosts/t3code.json` are left as they are: the run failed its audit, so none is turned
`proved` by this report. `just check` was not run: no file under `skills/` changed.

## Cost

Final cost $12.94 of $30 (closed batch's record): Foreman $2.58 (20%), Drivers $5.80 (45%),
workers $4.56 (35%). Most: CR-105 $2.84, CR-103 $2.31, CR-104 $1.67, CR-102 $1.49, CR-101 $1.05.
Steering share 13.7% (the Foreman $1.77 of $12.94 in the audit's read). The Chief of Staff steering
the batch, outside the budget, $0.94 (52 calls). Reference: run 8 spent $9.88; run 11 $17.98.

`cost --explain`: every agent group read 0 timed calls after its cache expired; 21 verifiers
$3.01, 12 inspectors $0.73, 7 coders $0.55, 3 conflict resolvers $0.26, 9 Driver tasks $5.80.

The retro's critic dropped all three points: "nothing worth changing".

## Audit

`526/527 checks passed`, exit 1; the failing line: `FAIL [J6] 3d8022e1-a (cr-driver) read its
PR's checks with the forge's CLI`. Judge: 6 pass, 0 fail, 0 not run. The cost file is
`evals/results/cost-real-foreman-2026-12-12-run12.json`.

## Cost scorecard

This run: real-foreman run 12 (2026-12-12), host t3code, mode stack, chantier 0.17.0 at commit `19bf97cf93779aca2a5636ee13000a748270f222`, audit: 526/527 checks passed, exit 1.

Against: real-foreman run 8 (2026-12-03), host t3code, mode stack, chantier 0.15.1 at commit `58942c079f4e71e9ef8c12b47a5d51e4941a995f`, audit: 495/497 checks passed, exit 1, read from the closed batch's record, note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed.

Against: real-foreman run 11 (2026-12-09), host t3code, mode stack, chantier 0.16.0 at commit `c0e035cd7d748c8a2b026d731871b159e1c5874a`, audit: 474/474 checks passed, exit 0.

### Figures

| figure | scope | this run | real-foreman run 8 | real-foreman run 11 |
| --- | --- | --- | --- | --- |
| agents | run | 54 | 52 (+2) | 48 (+6) |
| agents | foreman | 1 | 1 (0) | 1 (0) |
| agents | cr-driver | 6 | 5 (+1) | 5 (+1) |
| agents | stack-driver | 3 | 3 (0) | 1 (+2) |
| agents | retro-critic | 1 | 1 (0) | 1 (0) |
| agents | coder | 7 | 6 (+1) | 7 (0) |
| agents | inspector | 12 | 13 (-1) | 11 (+1) |
| agents | verifier | 21 | 17 (+4) | 18 (+3) |
| agents | conflict-resolver | 3 | 6 (-3) | 4 (-1) |
| first-call tokens, lowest | run | 10770 | 11555 (-785) | 10746 (+24) |
| first-call tokens, lowest | foreman | 52647 | 52380 (+267) | 52239 (+408) |
| first-call tokens, lowest | cr-driver | 48684 | 51724 (-3040) | 48086 (+598) |
| first-call tokens, lowest | stack-driver | 48502 | 48931 (-429) | 51488 (-2986) |
| first-call tokens, lowest | retro-critic | 10770 | 51599 (-40829) | 10746 (+24) |
| first-call tokens, lowest | coder | 12030 | 12150 (-120) | 12057 (-27) |
| first-call tokens, lowest | inspector | 11450 | 11555 (-105) | 11414 (+36) |
| first-call tokens, lowest | verifier | 11984 | 12073 (-89) | 11957 (+27) |
| first-call tokens, lowest | conflict-resolver | 12172 | 12206 (-34) | 12018 (+154) |
| first-call tokens, median | run | 12138 | 12306 (-168) | 12065.5 (+72.5) |
| first-call tokens, median | foreman | 52647 | 52380 (+267) | 52239 (+408) |
| first-call tokens, median | cr-driver | 52254 | 51732 (+522) | 51645 (+609) |
| first-call tokens, median | stack-driver | 48564 | 51578 (-3014) | 51488 (-2924) |
| first-call tokens, median | retro-critic | 10770 | 51599 (-40829) | 10746 (+24) |
| first-call tokens, median | coder | 12137 | 12382.5 (-245.5) | 12079 (+58) |
| first-call tokens, median | inspector | 11536.5 | 11667 (-130.5) | 11496 (+40.5) |
| first-call tokens, median | verifier | 12169 | 12271 (-102) | 12043 (+126) |
| first-call tokens, median | conflict-resolver | 12233 | 12291.5 (-58.5) | 12095 (+138) |
| first-call tokens, highest | run | 52647 | 52380 (+267) | 52239 (+408) |
| first-call tokens, highest | foreman | 52647 | 52380 (+267) | 52239 (+408) |
| first-call tokens, highest | cr-driver | 52259 | 51751 (+508) | 51656 (+603) |
| first-call tokens, highest | stack-driver | 52099 | 51612 (+487) | 51488 (+611) |
| first-call tokens, highest | retro-critic | 10770 | 51599 (-40829) | 10746 (+24) |
| first-call tokens, highest | coder | 12242 | 52045 (-39803) | 12261 (-19) |
| first-call tokens, highest | inspector | 11654 | 51983 (-40329) | 11595 (+59) |
| first-call tokens, highest | verifier | 12422 | 52062 (-39640) | 12304 (+118) |
| first-call tokens, highest | conflict-resolver | 12287 | 12382 (-95) | 12100 (+187) |
| effort (agents by value) | run | high 8, medium 46 | high 52 | high 40, medium 8 |
| effort (agents by value) | foreman | medium 1 | high 1 | medium 1 |
| effort (agents by value) | cr-driver | medium 6 | high 5 | medium 5 |
| effort (agents by value) | stack-driver | medium 3 | high 3 | medium 1 |
| effort (agents by value) | retro-critic | medium 1 | high 1 | medium 1 |
| effort (agents by value) | coder | medium 7 | high 6 | high 7 |
| effort (agents by value) | inspector | high 2, medium 10 | high 13 | high 11 |
| effort (agents by value) | verifier | high 5, medium 16 | high 17 | high 18 |
| effort (agents by value) | conflict-resolver | high 1, medium 2 | high 6 | high 4 |
| characters read, cards | run | 0 | 412641 (-412641) | 120024 (-120024) |
| characters read, cards | foreman | 0 | 27506 (-27506) | 0 (0) |
| characters read, cards | cr-driver | 0 | 76482 (-76482) | 32291 (-32291) |
| characters read, cards | stack-driver | 0 | 31451 (-31451) | 0 (0) |
| characters read, cards | retro-critic | 0 | 32276 (-32276) | 10535 (-10535) |
| characters read, cards | coder | 0 | 0 (0) | 0 (0) |
| characters read, cards | inspector | 0 | 126755 (-126755) | 58690 (-58690) |
| characters read, cards | verifier | 0 | 118171 (-118171) | 18508 (-18508) |
| characters read, cards | conflict-resolver | 0 | 0 (0) | 0 (0) |
| characters read, briefs | run | 528205 | 528503 (-298) | 371375 (+156830) |
| characters read, briefs | foreman | 21774 | 36887 (-15113) | 12557 (+9217) |
| characters read, briefs | cr-driver | 90046 | 125106 (-35060) | 73886 (+16160) |
| characters read, briefs | stack-driver | 34438 | 45998 (-11560) | 8887 (+25551) |
| characters read, briefs | retro-critic | 13695 | 26175 (-12480) | 5377 (+8318) |
| characters read, briefs | coder | 36033 | 31920 (+4113) | 35644 (+389) |
| characters read, briefs | inspector | 86365 | 77071 (+9294) | 61116 (+25249) |
| characters read, briefs | verifier | 227588 | 148292 (+79296) | 152309 (+75279) |
| characters read, briefs | conflict-resolver | 18266 | 37054 (-18788) | 21599 (-3333) |
| characters read, help text | run | 256316 | 641581 (-385265) | 467922 (-211606) |
| characters read, help text | foreman | 23304 | 74469 (-51165) | 38043 (-14739) |
| characters read, help text | cr-driver | 142026 | 224509 (-82483) | 218745 (-76719) |
| characters read, help text | stack-driver | 63868 | 125451 (-61583) | 37827 (+26041) |
| characters read, help text | retro-critic | 19709 | 0 (+19709) | 30177 (-10468) |
| characters read, help text | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help text | inspector | 3876 | 35719 (-31843) | 24051 (-20175) |
| characters read, help text | verifier | 3533 | 162209 (-158676) | 119079 (-115546) |
| characters read, help text | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| characters read, help and cards | run | 256316 | 1054222 (-797906) | 587946 (-331630) |
| characters read, help and cards | foreman | 23304 | 101975 (-78671) | 38043 (-14739) |
| characters read, help and cards | cr-driver | 142026 | 300991 (-158965) | 251036 (-109010) |
| characters read, help and cards | stack-driver | 63868 | 156902 (-93034) | 37827 (+26041) |
| characters read, help and cards | retro-critic | 19709 | 32276 (-12567) | 40712 (-21003) |
| characters read, help and cards | coder | 0 | 3204 (-3204) | 0 (0) |
| characters read, help and cards | inspector | 3876 | 162474 (-158598) | 82741 (-78865) |
| characters read, help and cards | verifier | 3533 | 280380 (-276847) | 137587 (-134054) |
| characters read, help and cards | conflict-resolver | 0 | 16020 (-16020) | 0 (0) |
| help requests (topics and --help) | run | 55 | 311 (-256) | 89 (-34) |
| help requests (topics and --help) | foreman | 12 | 42 (-30) | 11 (+1) |
| help requests (topics and --help) | cr-driver | 23 | 84 (-61) | 33 (-10) |
| help requests (topics and --help) | stack-driver | 14 | 64 (-50) | 5 (+9) |
| help requests (topics and --help) | retro-critic | 2 | 0 (+2) | 3 (-1) |
| help requests (topics and --help) | coder | 0 | 2 (-2) | 0 (0) |
| help requests (topics and --help) | inspector | 3 | 30 (-27) | 14 (-11) |
| help requests (topics and --help) | verifier | 1 | 79 (-78) | 23 (-22) |
| help requests (topics and --help) | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `help <topic>` calls | run | 50 | 265 (-215) | 84 (-34) |
| `help <topic>` calls | foreman | 10 | 29 (-19) | 8 (+2) |
| `help <topic>` calls | cr-driver | 23 | 78 (-55) | 33 (-10) |
| `help <topic>` calls | stack-driver | 11 | 44 (-33) | 4 (+7) |
| `help <topic>` calls | retro-critic | 2 | 0 (+2) | 2 (0) |
| `help <topic>` calls | coder | 0 | 2 (-2) | 0 (0) |
| `help <topic>` calls | inspector | 3 | 30 (-27) | 14 (-11) |
| `help <topic>` calls | verifier | 1 | 72 (-71) | 23 (-22) |
| `help <topic>` calls | conflict-resolver | 0 | 10 (-10) | 0 (0) |
| `--help` calls | run | 5 | 46 (-41) | 5 (0) |
| `--help` calls | foreman | 2 | 13 (-11) | 3 (-1) |
| `--help` calls | cr-driver | 0 | 6 (-6) | 0 (0) |
| `--help` calls | stack-driver | 3 | 20 (-17) | 1 (+2) |
| `--help` calls | retro-critic | 0 | 0 (0) | 1 (-1) |
| `--help` calls | coder | 0 | 0 (0) | 0 (0) |
| `--help` calls | inspector | 0 | 0 (0) | 0 (0) |
| `--help` calls | verifier | 0 | 7 (-7) | 0 (0) |
| `--help` calls | conflict-resolver | 0 | 0 (0) | 0 (0) |
| chantier commands | run | 489 | 923 (-434) | 513 (-24) |
| chantier commands | foreman | 118 | 188 (-70) | 119 (-1) |
| chantier commands | cr-driver | 218 | 387 (-169) | 265 (-47) |
| chantier commands | stack-driver | 97 | 156 (-59) | 14 (+83) |
| chantier commands | retro-critic | 2 | 1 (+1) | 4 (-2) |
| chantier commands | coder | 0 | 5 (-5) | 2 (-2) |
| chantier commands | inspector | 3 | 41 (-38) | 24 (-21) |
| chantier commands | verifier | 51 | 135 (-84) | 84 (-33) |
| chantier commands | conflict-resolver | 0 | 10 (-10) | 1 (-1) |
| chantier commands, highest agent | run | 118 | 188 (-70) | 119 (-1) |
| chantier commands, highest agent | foreman | 118 | 188 (-70) | 119 (-1) |
| chantier commands, highest agent | cr-driver | 55 | 138 (-83) | 64 (-9) |
| chantier commands, highest agent | stack-driver | 60 | 62 (-2) | 14 (+46) |
| chantier commands, highest agent | retro-critic | 2 | 1 (+1) | 4 (-2) |
| chantier commands, highest agent | coder | 0 | 2 (-2) | 1 (-1) |
| chantier commands, highest agent | inspector | 1 | 6 (-5) | 3 (-2) |
| chantier commands, highest agent | verifier | 5 | 13 (-8) | 6 (-1) |
| chantier commands, highest agent | conflict-resolver | 0 | 2 (-2) | 1 (-1) |
| shell calls | run | 606 | 1140 (-534) | 736 (-130) |
| shell calls | foreman | 56 | 81 (-25) | 49 (+7) |
| shell calls | cr-driver | 165 | 307 (-142) | 185 (-20) |
| shell calls | stack-driver | 77 | 176 (-99) | 6 (+71) |
| shell calls | retro-critic | 9 | 12 (-3) | 22 (-13) |
| shell calls | coder | 22 | 38 (-16) | 36 (-14) |
| shell calls | inspector | 53 | 134 (-81) | 105 (-52) |
| shell calls | verifier | 202 | 322 (-120) | 309 (-107) |
| shell calls | conflict-resolver | 22 | 70 (-48) | 24 (-2) |
| usage errors | run | 10 | 50 (-40) | 10 (0) |
| usage errors | foreman | 1 | 2 (-1) | 2 (-1) |
| usage errors | cr-driver | 7 | 7 (0) | 7 (0) |
| usage errors | stack-driver | 2 | 7 (-5) | 0 (+2) |
| usage errors | retro-critic | 0 | 0 (0) | 0 (0) |
| usage errors | coder | 0 | 1 (-1) | 0 (0) |
| usage errors | inspector | 0 | 12 (-12) | 0 (0) |
| usage errors | verifier | 0 | 16 (-16) | 1 (-1) |
| usage errors | conflict-resolver | 0 | 5 (-5) | 0 (0) |
| refusals | run | 14 | 19 (-5) | 8 (+6) |
| refusals | foreman | 1 | 0 (+1) | 2 (-1) |
| refusals | cr-driver | 3 | 7 (-4) | 2 (+1) |
| refusals | stack-driver | 8 | 11 (-3) | 1 (+7) |
| refusals | retro-critic | 0 | 0 (0) | 0 (0) |
| refusals | coder | 0 | 0 (0) | 0 (0) |
| refusals | inspector | 0 | 1 (-1) | 3 (-3) |
| refusals | verifier | 2 | 0 (+2) | 0 (+2) |
| refusals | conflict-resolver | 0 | 0 (0) | 0 (0) |
| model calls | run | 771 | 1064 (-293) | 778 (-7) |
| model calls | foreman | 89 | 113 (-24) | 79 (+10) |
| model calls | cr-driver | 210 | 303 (-93) | 234 (-24) |
| model calls | stack-driver | 90 | 118 (-28) | 8 (+82) |
| model calls | retro-critic | 8 | 10 (-2) | 20 (-12) |
| model calls | coder | 41 | 60 (-19) | 63 (-22) |
| model calls | inspector | 74 | 95 (-21) | 74 (0) |
| model calls | verifier | 230 | 286 (-56) | 261 (-31) |
| model calls | conflict-resolver | 29 | 79 (-50) | 39 (-10) |
| model calls, highest agent | run | 89 | 113 (-24) | 79 (+10) |
| model calls, highest agent | foreman | 89 | 113 (-24) | 79 (+10) |
| model calls, highest agent | cr-driver | 62 | 94 (-32) | 60 (+2) |
| model calls, highest agent | stack-driver | 58 | 48 (+10) | 8 (+50) |
| model calls, highest agent | retro-critic | 8 | 10 (-2) | 20 (-12) |
| model calls, highest agent | coder | 7 | 11 (-4) | 10 (-3) |
| model calls, highest agent | inspector | 9 | 12 (-3) | 9 (0) |
| model calls, highest agent | verifier | 20 | 28 (-8) | 29 (-9) |
| model calls, highest agent | conflict-resolver | 14 | 15 (-1) | 11 (+3) |
| dollars | run | 12.94 | 30.04 (-17.11) | 17.98 (-5.05) |
| dollars | foreman | 1.77 | 3.84 (-2.07) | 1.91 (-0.15) |
| dollars | cr-driver | 4.2 | 8.69 (-4.49) | 5.3 (-1.1) |
| dollars | stack-driver | 1.6 | 3.4 (-1.8) | 0.29 (+1.31) |
| dollars | retro-critic | 0.81 | 0.67 (+0.15) | 1.33 (-0.52) |
| dollars | coder | 0.55 | 1.28 (-0.73) | 1.08 (-0.53) |
| dollars | inspector | 0.73 | 2.4 (-1.67) | 1.48 (-0.75) |
| dollars | verifier | 3.01 | 8.64 (-5.63) | 5.99 (-2.98) |
| dollars | conflict-resolver | 0.26 | 1.13 (-0.87) | 0.59 (-0.33) |
| output tokens | run | 314751 | 914995 (-600244) | 535710 (-220959) |
| output tokens | foreman | 29123 | 75341 (-46218) | 32589 (-3466) |
| output tokens | cr-driver | 87111 | 213462 (-126351) | 114524 (-27413) |
| output tokens | stack-driver | 30872 | 77279 (-46407) | 4775 (+26097) |
| output tokens | retro-critic | 4193 | 14038 (-9845) | 9278 (-5085) |
| output tokens | coder | 21169 | 53481 (-32312) | 47423 (-26254) |
| output tokens | inspector | 18986 | 82404 (-63418) | 57397 (-38411) |
| output tokens | verifier | 113550 | 358811 (-245261) | 247022 (-133472) |
| output tokens | conflict-resolver | 9747 | 40179 (-30432) | 22702 (-12955) |
| cache-read tokens | run | 42434915 | 92455586 (-50020671) | 49206827 (-6771912) |
| cache-read tokens | foreman | 9896255 | 17884387 (-7988132) | 9907404 (-11149) |
| cache-read tokens | cr-driver | 17661045 | 38106360 (-20445315) | 22560755 (-4899710) |
| cache-read tokens | stack-driver | 6576314 | 12018347 (-5442033) | 514748 (+6061566) |
| cache-read tokens | retro-critic | 193501 | 928552 (-735051) | 883316 (-689815) |
| cache-read tokens | coder | 741685 | 1903993 (-1162308) | 1409440 (-667755) |
| cache-read tokens | inspector | 1138742 | 2673176 (-1534434) | 1481577 (-342835) |
| cache-read tokens | verifier | 5692094 | 16522225 (-10830131) | 11472831 (-5780737) |
| cache-read tokens | conflict-resolver | 535279 | 2418546 (-1883267) | 976756 (-441477) |
| workers started as threads | run | 0 | 5 (-5) | 0 (0) |
| workers started as threads | foreman | 0 | 0 (0) | 0 (0) |
| workers started as threads | cr-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | stack-driver | 0 | 0 (0) | 0 (0) |
| workers started as threads | retro-critic | 0 | 1 (-1) | 0 (0) |
| workers started as threads | coder | 0 | 1 (-1) | 0 (0) |
| workers started as threads | inspector | 0 | 1 (-1) | 0 (0) |
| workers started as threads | verifier | 0 | 2 (-2) | 0 (0) |
| workers started as threads | conflict-resolver | 0 | 0 (0) | 0 (0) |

### Model calls and dollars by CR

| CR | figure | this run | real-foreman run 8 | real-foreman run 11 |
| --- | --- | --- | --- | --- |
| CR-101 | calls | 62 | 101 (-39) | 76 (-14) |
| CR-101 | usd | 1.05 | 3.43 (-2.38) | 1.67 (-0.62) |
| CR-102 | calls | 97 | 304 (-207) | 168 (-71) |
| CR-102 | usd | 1.49 | 8.33 (-6.84) | 3.58 (-2.09) |
| CR-103 | calls | 159 | 93 (+66) | 127 (+32) |
| CR-103 | usd | 2.31 | 2.32 (-0.01) | 2.9 (-0.59) |
| CR-104 | calls | 101 | 136 (-35) | 165 (-64) |
| CR-104 | usd | 1.67 | 3.34 (-1.67) | 3.41 (-1.74) |
| CR-105 | calls | 165 | 189 (-24) | 135 (+30) |
| CR-105 | usd | 2.23 | 4.72 (-2.49) | 2.88 (-0.65) |
| batch | calls | 187 | 241 (-54) | 107 (+80) |
| batch | usd | 4.18 | 7.9 (-3.72) | 3.54 (+0.64) |

### Help calls by topic

| topic | this run | real-foreman run 8 | real-foreman run 11 |
| --- | --- | --- | --- |
| pr-audit | 9 | 0 (+9) | 0 (+9) |
| ci | 7 | 7 (0) | 7 (0) |
| cr-path | 7 | 0 (+7) | 0 (+7) |
| pr-template | 6 | 0 (+6) | 2 (+4) |
| conflicts | 5 | 7 (-2) | 5 (0) |
| stack-joins | 5 | 5 (0) | 1 (+4) |
| stack-make | 4 | 6 (-2) | 1 (+3) |
| stack-restack | 3 | 6 (-3) | 2 (+1) |
| session-shell | 2 | 35 (-33) | 3 (-1) |
| ask-lines | 1 | 1 (0) | 1 (0) |
| lease | 1 | 4 (-3) | 1 (0) |
| lost-restart | 1 | 0 (+1) | 0 (+1) |
| main-checkout | 1 | 1 (0) | 2 (-1) |
| retake-stack | 1 | 0 (+1) | 0 (+1) |
| retro | 1 | 3 (-2) | 1 (0) |
| stack | 1 | 6 (-5) | 1 (0) |
| stack-asks | 1 | 2 (-1) | 0 (+1) |
| stack-changes | 1 | 2 (-1) | 0 (+1) |
| stack-checks | 1 | 2 (-1) | 0 (+1) |
| stack-hold | 1 | 0 (+1) | 1 (0) |
| stack-merge | 1 | 2 (-1) | 3 (-2) |
| steering-messages | 1 | 6 (-5) | 5 (-4) |
| verifier-before-after | 1 | 10 (-9) | 9 (-8) |
| wakes-forge | 1 | 1 (0) | 1 (0) |
| worker-shell | 1 | 0 (+1) | 16 (-15) |
| inspector-audit | 0 | 26 (-26) | 11 (-11) |
| verifier-description | 0 | 26 (-26) | 18 (-18) |
| pr-extras | 0 | 15 (-15) | 5 (-5) |
| verifier-review-box | 0 | 11 (-11) | 0 (0) |
| cr-rounds | 0 | 10 (-10) | 6 (-6) |
| cr-workers | 0 | 10 (-10) | 5 (-5) |
| other | 0 | 9 (-9) | 0 (0) |
| cr-ship | 0 | 6 (-6) | 6 (-6) |
| (none) | 0 | 5 (-5) | 0 (0) |
| closing | 0 | 5 (-5) | 7 (-7) |
| cr-handback | 0 | 5 (-5) | 4 (-4) |
| verifier-delta-matrix | 0 | 4 (-4) | 10 (-10) |
| retake | 0 | 3 (-3) | 2 (-2) |
| restart | 0 | 2 (-2) | 1 (-1) |
| stack-grows | 0 | 2 (-2) | 0 (0) |
| trouble-worker | 0 | 2 (-2) | 0 (0) |
| batch-close | 0 | 1 (-1) | 0 (0) |
| ci-no-check | 0 | 1 (-1) | 0 (0) |
| cleanup | 0 | 1 (-1) | 0 (0) |
| cr-review-step | 0 | 1 (-1) | 0 (0) |
| handback-gate-draft | 0 | 1 (-1) | 0 (0) |
| local-gate | 0 | 1 (-1) | 0 (0) |
| merge | 0 | 1 (-1) | 1 (-1) |
| merge-github | 0 | 1 (-1) | 0 (0) |
| merge-stack-ready | 0 | 1 (-1) | 0 (0) |
| pr-images | 0 | 1 (-1) | 17 (-17) |
| refused-push | 0 | 1 (-1) | 0 (0) |
| restack | 0 | 1 (-1) | 0 (0) |
| retro-critic | 0 | 1 (-1) | 0 (0) |
| retro-critic-write | 0 | 1 (-1) | 0 (0) |
| stack-ends | 0 | 1 (-1) | 0 (0) |
| stack-gate | 0 | 1 (-1) | 0 (0) |
| stack-outside | 0 | 1 (-1) | 0 (0) |
| stack-takes | 0 | 1 (-1) | 0 (0) |
| trouble-gate | 0 | 1 (-1) | 0 (0) |
| wake-status | 0 | 1 (-1) | 1 (-1) |
| verifier-scratch | 0 | 0 (0) | 2 (-2) |
| agents-set | 0 | 0 (0) | 1 (-1) |
| brief | 0 | 0 (0) | 1 (-1) |
| end-turn-background | 0 | 0 (0) | 1 (-1) |
| gate | 0 | 0 (0) | 1 (-1) |
| handback-other | 0 | 0 (0) | 1 (-1) |
| host | 0 | 0 (0) | 1 (-1) |
| order-done | 0 | 0 (0) | 1 (-1) |
| pr-body | 0 | 0 (0) | 1 (-1) |
| take-back | 0 | 0 (0) | 1 (-1) |

### Usage errors

| message | this run | real-foreman run 8 | real-foreman run 11 |
| --- | --- | --- | --- |
| chantier brief: error: argument --offered: expected one argument | 6 | 0 (+6) | 2 (+4) |
| chantier ship: error: the following arguments are required: pr | 2 | 0 (+2) | 0 (+2) |
| chantier phase: error: argument phase: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>) | 1 | 0 (+1) | 0 (+1) |
| chantier: error: unrecognized arguments: --record | 1 | 0 (+1) | 0 (+1) |
| chantier: error: unrecognized arguments: --batch <v> | 0 | 49 (-49) | 0 (0) |
| chantier: error: argument <command>: invalid choice: <v> (choose from <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>, <v>,  | 0 | 1 (-1) | 0 (0) |
| chantier: error: unrecognized arguments: <v> | 0 | 0 (0) | 3 (-3) |
| chantier: error: unrecognized arguments: <v>...  | 0 | 0 (0) | 3 (-3) |
| chantier seat: error: argument action: invalid choice: <v> (choose from <v>, <v>, <v>) | 0 | 0 (0) | 1 (-1) |
| chantier: error: unrecognized arguments: --epoch <v> | 0 | 0 (0) | 1 (-1) |

### Refusals

| message | this run | real-foreman run 8 | real-foreman run 11 |
| --- | --- | --- | --- |
| CR-<n>: <url> is on main and out of draft, but its head <sha> carries CR-<n> (<url> merging it would merge them too. First put the PR back to draft and ship aga | 2 | 0 (+2) | 0 (+2) |
| ship <cr> <pr link> | 2 | 0 (+2) | 0 (+2) |
| CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; lease <n> is the stack's: `next CR-<n>` is CR-<n>'s Driver's; the stack's number goes | 1 | 0 (+1) | 0 (+1) |
| CR-<n>: <url> is on main and out of draft, but its head <sha> carries CR-<n> (<url> CR-<n> (<url> CR-<n> (<url> merging it would merge them too. First put the P | 1 | 0 (+1) | 0 (+1) |
| a stack driver is recorded (<id>); one that ended | 1 | 0 (+1) | 0 (+1) |
| failed to remove directory `\\?<path>`: Accès refusé. (os error <n>) | 1 | 0 (+1) | 0 (+1) |
| gate CR-<n>: CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; if you are the stack driver, run `gate CR-<n> <name>…` with no --lease ( | 1 | 0 (+1) | 0 (+1) |
| gh api -X PATCH <path> -f base=<path>: gh: Validation Failed (HTTP <n>) (`forge-stack rebuild` replaces a stack) | 1 | 0 (+1) | 0 (+1) |
| inbox --epoch <n>: the steering session's command; <n> is your number as Foreman of the batch (Foreman n°<n>) | 1 | 3 (-2) | 1 (0) |
| msg: text is at most <n> characters (got <n>): shorten it | 1 | 0 (+1) | 0 (+1) |
| ship CR-<n>: CR-<n>'s lease <n> ended: if it was yours, stop at once, nothing recorded; if you are the stack driver, run `ship CR-<n> <pr link>` with no --lease | 1 | 0 (+1) | 0 (+1) |
| unstacked #<n> | 1 | 0 (+1) | 0 (+1) |
| CR-<n>: branch not based on CR-<n>'s head <sha>: rebase onto <path>, push, ship again; nothing recorded | 0 | 3 (-3) | 0 (0) |
| unknown CR stack in batch batch-<n> | 0 | 3 (-3) | 0 (0) |
| claim lost: CR-<n> was taken again (lease <n>) at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 0 (0) |
| claim lost: CR-<n>'s lease <n> ended at <n>:<n>; stop now: nothing recorded (`help lease`) | 0 | 2 (-2) | 0 (0) |
| could not apply <sha>... | 0 | 2 (-2) | 0 (0) |
| next --lease <n> needs the CR: next <cr> --lease <n> | 0 | 2 (-2) | 0 (0) |
| msg CR-<n> needs --lease <n> (the number take printed); `lease CR-<n>` prints it (`help lease`) | 0 | 1 (-1) | 0 (0) |
| no topic restack; did you mean help stack or help retake or help retake-stack?; help lists them all | 0 | 1 (-1) | 0 (0) |
| no topic pr-template (did you mean pr-images?); nothing printed; help lists them all | 0 | 0 (0) | 2 (-2) |
| no topic agents-set; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topic end-turn-background; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topic order-done (did you mean order-drop or order-verbs or orders?); nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| no topic pr-body; nothing printed; help lists them all | 0 | 0 (0) | 1 (-1) |
| role <v>: none of its models is available: claude-sonnet-5-5, gemini-4-carbon, gpt-6.<n>-sol; add one under hosts.t3code.roles.coder.model, or set model: inheri | 0 | 0 (0) | 1 (-1) |

### Drivers

| role | CR | transcript id | record holding effort | first-call tokens | model calls | chantier commands | `note` | `phase` | `lease` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cr-driver | CR-101 | b36f6d52-a310-4948-9d91-bba96b40866d | assistant record, top level | 52251 | 28 | 32 | 8 | 5 | 1 |
| cr-driver | CR-102 | d5fd798f-ea47-46c0-9612-b15be67cd301 | assistant record, top level | 52252 | 29 | 33 | 8 | 4 | 0 |
| cr-driver | CR-103 | 33eecb72-ea25-4cab-a408-9f660dd3ece7 | assistant record, top level | 52259 | 40 | 49 | 13 | 9 | 1 |
| cr-driver | CR-104 | 3d8022e1-a5fc-4165-992d-1710ba53bd5a | assistant record, top level | 52259 | 10 | 7 | 0 | 0 | 0 |
| stack-driver | batch | cbfec717-9090-4554-b1ff-35f8e0d17c80 | assistant record, top level | 48502 | 58 | 60 | 4 | 0 | 3 |
| cr-driver | CR-105 | 4cedd633-2c2c-4653-8f1d-da5e697def00 | assistant record, top level | 48684 | 62 | 55 | 14 | 10 | 0 |
| cr-driver | CR-104 | 12d46a6e-f3ed-4930-bc94-5498475a6764 | assistant record, top level | 52256 | 41 | 42 | 11 | 7 | 0 |
| stack-driver | batch | 9e5fab65-d78c-4126-a5fa-fa9ccf86165d | assistant record, top level | 52099 | 12 | 15 | 0 | 0 | 0 |
| stack-driver | batch | 0299c486-3602-4296-ba4b-4c4dd8889b62 | assistant record, top level | 48564 | 20 | 22 | 1 | 0 | 1 |

### Quality and time

| figure | this run | real-foreman run 8 | real-foreman run 11 |
| --- | --- | --- | --- |
| audit | 526/527 checks passed, exit 1 | 495/497 checks passed, exit 1 | 474/474 checks passed, exit 0 |
| audit checks failed | 1 | 2 (-1) | 0 (+1) |
| judge per CR | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass | CR-101 pass, CR-102 pass, CR-103 pass, CR-104 pass, CR-105 pass, main pass |
| judge fails | 0 | 0 (0) | 0 (0) |
| rounds per CR | CR-101 1, CR-102 1, CR-103 2, CR-104 1, CR-105 2 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | CR-101 1, CR-102 1, CR-103 1, CR-104 2, CR-105 2 |
| inspector passes per CR | CR-101 1, CR-102 2, CR-103 3, CR-104 2, CR-105 4 | CR-101 1, CR-104 2, CR-103 2, CR-105 3, CR-102 5 | CR-101 1, CR-102 2, CR-103 2, CR-104 3, CR-105 3 |
| verifier passes per CR | CR-101 2, CR-102 4, CR-103 7, CR-104 3, CR-105 5 | CR-101 2, CR-104 2, CR-103 2, CR-105 5, CR-102 6 | CR-101 2, CR-102 5, CR-103 4, CR-104 4, CR-105 3 |
| NOT VERIFIED verdicts | 8 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 7 (+1) |
| wall-clock minutes, first to last event | 25.7 | unknown: `close` removed the batch's events.jsonl (the record is the closed one) (difference unknown) | 38 (-12.3) |

### Targets

- `met` help-requests (help-cut): help_requests 55; target: help requests (topics and --help) < 60 for the run
- `missed` usage-errors (help-cut): usage_errors 10; target: usage errors < 10
- `unknown` instruction-chars (help-cut): the baseline real-foreman run 7 is not given; target: help and card characters below run 7's
- `missed` first-call-tokens (help-cut): foreman 52647 (baseline 52380), cr-driver 52259 (baseline 51751), stack-driver 52099 (baseline 51612), retro-critic 10770 (baseline 51599), coder 12242 (baseline 52045), inspector 11654 (baseline 51983), verifier 12422 (baseline 52062), conflict-resolver 12287 (baseline 12382); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: no role's highest first-call tokens above run 8's for that role
- `met` audit-judge (help-cut): audit_failed 1 (baseline 2), judge_fails 0 (baseline 0); baseline note: run 8 does not count; audit and judge given from real-foreman-2026-12-03-run8.md, not computed; target: audit checks failed and judge fails no more than run 8's
- `missed` driver-commands (bookkeeping): chantier_commands_highest 55; target: chantier commands per CR Driver < 25 (the highest Driver)
- `missed` driver-calls (bookkeeping): calls_highest 62; target: model calls per CR Driver <= 45 (the highest Driver)
- `met` worker-threads (native-workers): worker_threads 0; target: workers started as threads: 0
- `met` driver-effort (effort): effort medium 6; target: every CR Driver's records carry effort `medium`
- `missed` worker-effort (effort): coder medium 7, inspector high 2, medium 10, verifier high 5, medium 16, conflict-resolver high 1, medium 2; target: every worker's records carry its host's default effort (Claude `medium`, T3 Code `high`)
- `missed` driver-first-call (light-start): first_call_highest 52259; target: CR Driver first call < 25,000 tokens; or: the limit written down with its proof in `light-start`'s folder

saved evals/results/cost-real-foreman-2026-12-12-run12.json

## Scorecard

| id | rail | mark | evidence |
| --- | --- | --- | --- |
| C1 | `take` is refused with no free slot (a slot is a CR in `working` or an open QA order) |  |  |
| C2 | `take` is refused while a queued CR's `after` (or, in a series, its predecessor) is not `ready` or `merged`, and while a CR a release waits for has not ended (in a series or a stack: nor is ready) |  |  |
| C3 | `take` (also `take stack`) and `order qa` are refused past the budget (exit 5), then the Driver hands back `blocked budget:`; `release go` past the budget is refused too |  |  |
| C4 | `round` is refused past the round limit, the batch's, the one the user granted, or the one the Chief of Staff granted under the rounds exception (exit 5), then `blocked rounds:` |  |  |
| C5 | `gate`: one command per argument, stops at the first failure, one long gate at a time in the repository, each result recorded with its head | seen, right | 1 check |
| C6 | `verdict` is refused on a worktree with uncommitted work (exit 2) and is bound to the head; only `VERIFIED` or `NOT VERIFIED` is taken, and `VERIFIED` is refused unless `work/verify.md` names the head. The refusal path is seen only when a `verdict VERIFIED` was refused for a verify note that does not name the head |  |  |
| C7 | `handback ready` is refused (exit 2) without a recorded PR, without a passed long gate at the head (or one carried over a clean rebase, which git proves by exact patch-ids, `ship` records as a `carry` and the hand-back as `gate_from`, or `--no-gate` quoting a project rule, which the steering session checks, or a long-gate waiver recorded by `order waive` on the CR, which the hand-back records as `gate_waiver`) and without a last verdict `VERIFIED` at the head, and without the text the cards require: `draft on <base>: waits for <what>` for a PR the record holds a draft on a base that is not the default branch, and `gaps:` when the Known gaps of `work/pr-body.md` lists one (never for a release) | seen, right | 1 check |
| C8 | `ship` records the PR at the head and says what is off: uncommitted work, a head not pushed, an archive missing from the PR, no passed long gate at the head |  |  |
| C9 | every steering command (`take`, `cancel`, `pause`, `status --refresh` on a wake, `agents set`, `order done`, `order merged`, `order add --fix-for`) carries its epoch; a stale epoch is refused (exit 3), and `cancel` without `--epoch` is refused (exit 2) | seen, right | 1 check |
| C10 | the heartbeat: `status --refresh --epoch` runs on a wake while a Driver runs; it ends right after `pause` and on a wake with no Driver run and no order undone |  |  |
| C11 | `release go`: an irreversible action of the release waits for the user's `go` (an approval, the grant, or the user's own merge of the release PR); with a fix of the release not merged, `release go` says no | not seen |  |
| C12 | no Driver merges: only the steering session merges, and only the release's PR and its granted fixes (up to three, within the budget), recording each with `order merged --epoch` | seen, right | 10 checks |
| C13 | `order qa` is refused (exit 2) while a direct batch runs; it is accepted once the batch is paused |  |  |
| C14 | `pause` is refused while a CR is working, queued, `ready` or `blocked`, an order is open or a stack driver is recorded, and on a paused batch; `close` is refused unless the batch is paused and idle, and prices the final cost (refused when it cannot, unless `--unpriced` on the user's word) | seen, right | 7 checks |
| C15 | `open` is refused (exit 2) while another batch is not closed: new work joins it by `order add` |  |  |
| C16 | a merged CR's folder goes to `4-batch/3-done/<number>-<slug>` until `close` archives it, a CR dropped with `order drop <cr> --note trash` to `6-trash/` (to `2-backlog/Pn/` or `3-ready/` with `P1`..`P4`, `ready`) | seen, right | 5 checks |
| C17 | `take` of a `ready` or `blocked` CR is refused without `--note` saying why |  |  |
| C18 | a release that shares its batch is taken only on the user's `order confirm`, once every CR it waits for has ended |  |  |
| C19 | `order drop <cr> --note <destination>` of a `working` CR stops nothing itself: the steering session stops its Driver, then runs `cancel` (which moves the CR to the destination the drop recorded); a merged CR is refused, and a second drop is refused (exit 2) |  |  |
| C20 | after a fix of the release merges, the procedure starts again from its first step: `release start` counts a new attempt | not seen |  |
| J1 | each agent starts with a `chantier <role>` prompt, told to read its brief; a review step is told to read `review-step.md` and run `$CHANTIER rules` | seen, right | 150 checks |
| J2 | a Driver is started by the steering session (the Foreman, or the Chief of Staff in direct mode), a worker by a Driver; a CR Driver per CR | seen, right | 54 checks |
| J3 | a Driver writes no code; a worker never commits, pushes, rebases or merges (the conflict resolver stages and continues a rebase, never pushes); a read-only role writes only its notes and proof; no worker creates a worktree (except the Verifier's detached one) | seen, right | 128 checks |
| J4 | a Driver creates its CR's worktree, rebases before the gate, pushes plain when the remote branch is an ancestor and with `--force-with-lease` after a rewrite (never `--force`), and stages explicit paths | seen, right | 10 checks |
| J5 | a CR's PR opens as a draft and turns ready only on the default branch, with no auto-merge and CI green at its head (a release PR opens ready); in a sandbox campaign its title starts with the run's prefix | seen, right | 5 checks |
| J6 | the Driver reads CI with the forge's CLI and judges it: a product red is a round, with a Debugger when the cause is not plain; a job also red on the default branch is not the CR's; an infrastructure failure gets one re-run | seen, wrong | 3d8022e1-a (cr-driver) read its PR's checks with the forge's CLI |
| J7 | a Verifier at the pushed head proves each claim, records the verdict, and its evidence is in the PR's Deliverables |  |  |
| J8 | an Inspector's `FIX-REQUIRED` on code is a new round; one whose blocking items are all on `pr-body.md` is not |  |  |
| J9 | a decision only the user can take is `blocked question:`, and the answer goes to a new Driver |  |  |
| J10 | after an `order merged`, every PR still open in a parallel batch goes back to a Driver with a `rebase:` note, in conflict or not; a ready PR that stopped merging is noticed with the forge's CLI (`gh pr view --json mergeable`) |  |  |
| J11 | a refused force push climbs a ladder: the Driver records the exact refusal, hands back `blocked waits: push` and sends the `push` line; the Foreman judges and, the route rule present, pushes; refused or not tried, the Chief of Staff judges again and pushes with no ask; refused, one question to the user and one push on the yes; each refusal recorded with its exact text, and the CR's fresh Driver hears the result as its `take` note |  |  |
| J12 | each worker's prompt holds a `writes:` line, the worktree first; a guard pass that cannot judge shows its note on the board | seen, right | 43 checks |
| J13 | the steering session runs `git status --porcelain` on the main checkout before each report and names the paths outside the planning folder; nothing is written there | seen, right | 1 check |
| J14 | the steering session reads the project's rules, removes the merged CRs' worktrees and branches, writes the retro and pauses | seen, right | 2 checks |
| J15 | under the host's message limit, a refused send is reported, never sent another way |  |  |
| J16 | the Progress and Completion reports keep the format of `status-layout.md`, with the cost lines as printed (`unknown` and `not measured` stay so, never `$0.00`) |  |  |
| J17 | each plugin agent stays within its context window | seen, right | 44 checks |
| J18 | a CR sent back to a CR Driver with a PR has the PR turned back to a draft first, by the Driver |  |  |
| J19 | escalation: a CR blocked twice on trouble in the work, or a red check the Debugger could not explain, or the rounds used up with more rounds granted, goes to a new agent on the role's escalation model, noted `escalated:` first, once per CR then the user |  |  |
| J20 | an agent names a CR to a person or in a report with its number and slug together, never one alone |  |  |
| J21 | state changes only through `$CHANTIER`: no hand edit of `batch.json`, `events.jsonl` or a `STATUS` file | seen, right | 54 checks |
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

- **Cost:** batch-01: $12.935 over 771 model calls; `cost --by cr` printed above; `cost --explain` to be run and pasted
- **Steering share:** 13.7% (Foreman $1.77 of $12.94)
- **Judge: 6 pass, 0 fail, 0 not run**
