# Claims of v0.18.0

Since v0.17.0, at 19bf97c (origin/main). Runs: real-foreman-2026-12-12-run12.md.

One eval run: real-foreman, run 12, 2026-12-12, T3 Code, in stack mode, on `main` at 19bf97c. **Run 12 failed its audit (526/527, exit 1; J6 on one Driver), so it does not count toward the release**, like v0.16.0's runs; the owner accepts it and asks for the release. The table was written after the run, from the `feat:` and `fix:` commits since v0.17.0. A claim is `exercised` only when the run marked its Rail `seen, right` or `seen, wrong` and the claim's own situation came up. A claim that a changed check of `just test` or `just scenario` proves is `scenario only`; its evidence names the test or scenario files the commit changed that are still in the tree (not each case, and not run by the eval's operator). Every other claim is `not exercised`.

0 claims `exercised`, 29 `scenario only`, 1 `not exercised`. The run's stack of five sandbox changes brought none of these claims to the test: no study, pruning, issue, release or board feature came up.

| Claim | Commit | Rail | Can come up in | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| need no release go to push the release branch, open its PR and attach its images | 9f5143a2 | none: no row for a release's approvals | no campaign | scenario only | test_release_grant.py, test_release_template_card.py |
| end a long gate cleanly when the CR folder moves under its log | 5701d120 | none: no row for the gate's log | no campaign | scenario only | test_gate_refusals.py |
| accept --epoch on note, log, handoff and asks | bd9f403a | none: no row for the epoch flag | no campaign | scenario only | test_help_topics.py, test_near_misses.py, test_steering_epoch.py |
| listen to the owner's /chantier comments on labelled GitHub issues | 232d91e5 | none: no row for GitHub issues | no campaign | scenario only | test_issue_comments.py, test_issues_command.py, test_watch_board.py, test_cli_runs.py, test_help_topics.py and 3 more |
| refuse a stack lease number with what to run, and take over a stale stack lease | 2833005e | none: no row for a stack's lease | no campaign | scenario only | test_lease_commands.py, test_push.py, test_refusal_gate.py, test_help_topics.py |
| show a long gate as owed until it has really run | 079d1a3c | none: no row for how the gate is shown | no campaign | scenario only | run_scenario.py, test_gate_view.py, test_ready_line.py, test_next_advice.py, test_judge.py and 5 more |
| let an isolated Griller file and grill with no writer, unpublished | c91d1995 | none: no row for the Griller | no campaign | scenario only | run_scenario.py, test_access.py, test_writer_commands.py, test_writer_cycle.py, test_writer_lines.py and 2 more |
| add a factory alias to the Chief of Staff | 17ba38f3 | none: no row for the skill's names | no campaign | scenario only | test_plugin_files.py, test_brief_bytes.py, test_help_topics.py |
| add a study Driver and a study reviewer | a4ab85be | none: no row for a study | no campaign | scenario only | test_study.py, test_roles_data.py, test_brief.py, test_driver_prompt.py, test_plugin_files.py and 10 more |
| record no verdict at all for a study | 11bd9c92 | none: no row for a study | no campaign | scenario only | test_study.py |
| give each listened issue its own Griller, budget, P label and state comment | fb7148d0 | none: no row for GitHub issues | no campaign | scenario only | test_issues_griller.py, test_issues_budget.py, test_issues_state.py, test_issues_command.py, test_watch_board.py and 7 more |
| keep the other issue reminders when one entry fails | d746fd6d | none: no row for GitHub issues | no campaign | scenario only | test_issues_griller.py, test_issues_state.py, test_help_topics.py |
| let an isolated Griller start the surface server with its own watcher | 2b2a9bc7 | none: no row for the Griller | no campaign | scenario only | run_scenario.py, test_watch_seatless.py, test_writer_commands.py, test_brief_bytes.py, test_help_topics.py |
| open a PR in one click and reorder both Home pages | 8d4cf1e9 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_home_layout.py |
| show a live Recent activity card on the board's Notifications page | cc93c3f9 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_activity_client.py |
| fill the window with the batch views and pan and zoom them | 1dd50ef7 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_pan_web.py |
| keep the filled views reachable on short windows | 7fd0c725 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_pan_web.py |
| let a study end with a pull request | d7c924c7 | none: no row for a study | no campaign | scenario only | test_study.py, test_study_stack.py, test_board_timeline_web.py, test_board_times.py, test_driver_prompt.py and 4 more |
| denser Gantt rows, bars in the agent's colour and a tooltip | 4607aef3 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_gantt_web.py, test_board_pan_web.py, test_board_design.py |
| colour the Gantt row's PR link with the link token | 3c5da90e | none: no row for the board, its hub, the pane or the live view | no campaign | not exercised |  |
| never cut the identifier in a narrow Gantt row | 6a0e1218 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_gantt_web.py |
| end the board's process within a bounded time after server.stop | 6f6ad961 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_server_stop.py, test_server_api_ws.py |
| warn on data from a newer chantier and make the board read-only | 3c727355 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_newer_data.py, test_help_topics.py |
| a button collapses the CR column of the Timeline and the Gantt | b99508ea | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_pan_web.py |
| batch views take the whole screen on a phone or touch tablet | a6e66a71 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_phone.py, test_board_pan_web.py |
| word the batch navigator's pill as a "Go to latest" action | 789e4a55 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_batch_nav_client.py |
| show orchestration and Chief of Staff shares with their trend | cfeece83 | none: no row for the cost shares | no campaign | scenario only | run_scenario.py, test_cost_shares.py, test_cost_trend.py, test_cost_shares_web.py, test_cost_reading.py and 3 more |
| a language button in the phone's top bar | 61c21dbc | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_phone.py |
| add the Pruning Driver and the pruning change kind | d5da937f | none: no row for pruning | no campaign | scenario only | test_pruning.py, test_roles_data.py, test_brief.py, test_driver_prompt.py, test_plugin_files.py and 6 more |
