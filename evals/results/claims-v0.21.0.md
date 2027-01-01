# Claims of v0.21.0

Since v0.20.0, at 341c035 (origin/main). Runs: real-foreman-2027-01-01-run15.md.

One eval run: real-foreman, run 15, 2027-01-01, T3 Code, in stack mode, at commit 341c0353. It **does not count toward a release**: its audit exited 1 (404 of 406 checks: one CR Driver never read its PR's checks, and one audit error), while its judge passed all 6 heads. No claim is therefore marked `exercised`. The table was written after the run, from the `feat:` and `fix:` commits since v0.20.0. A claim that a changed check of `just test` or `just scenario` proves is `scenario only`; its evidence names the test or scenario files the commit changed that are still in the tree (not each case). Every other claim is `not exercised`.

0 claims `exercised`, 18 `scenario only`, 1 `not exercised`.

| Claim | Commit | Rail | Can come up in | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| link an item with an issue and no pull request to its issue | 341c0353 | none: no row for this change | no campaign | scenario only | test_surface_marks.py |
| keep the surface watch and its reads to what still needs the user | a0e6d422 | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_help_topics.py, test_surface_marks.py, test_watch_surface.py |
| add the multi-project Chief of Staff and its surface watch | 7280f874 | none: no row for this change | no campaign | scenario only | test_brief.py, test_brief_bytes.py, test_brief_surface.py, test_cli_shape.py, test_help_topics.py and 6 more |
| keep the narrow Batch view's top block in sight | 479e5264 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_phone.py, test_board_web_menu.py |
| list board among the Site Manager's commands and shorten the Driver path | f4767f41 | none: no row for this change | no campaign | not exercised |  |
| keep the batch moving while a question waits | dccf89f5 | C4 | full, claude-planted | scenario only | run_scenario.py, test_brief_bytes.py, test_carry_restack.py, test_carry_verdict.py, test_cli_runs.py and 14 more |
| rename the per-project Chief of Staff to Site Manager | 4b79d1d5 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_batch_end_routes.py, test_board_activity_client.py, test_board_batches.py, test_board_config.py and 68 more |
| keep the launch command whole for a logged-in machine | dfb40f9f | none: no row for this change | no campaign | scenario only | test_remote_brief.py |
| tell a logged-in machine no folder of the Board's machine | 50bb007b | none: no row for this change | no campaign | scenario only | test_remote_brief.py |
| give the guide's login fallback its skill folder | 200126ec | none: no row for this change | no campaign | scenario only | test_help_topics.py |
| refuse a revoked key written within one clock tick | 7e2c19c9 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_read_key.py, test_plansync_failing.py, test_release_tag.py, test_surface_init.py |
| show a card's machine and guide adding one on T3 Code | 7157f7cd | none: no row for this change | no campaign | scenario only | test_environment_shown.py, test_help_topics.py, test_remote_brief.py |
| open the narrow Batches page at the least zoom, with whole readable columns | 78bc0764 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_graph_arrows.py, test_board_web_menu.py |
| move a batch to the host of its Foreman claim | b7408a85 | none: no row for this change | no campaign | scenario only | test_close_stopped_unreadable.py, test_cost_copilot.py, test_driver_elsewhere_cost.py, test_host_move.py, test_watcher_line_seat.py |
| print the progress link a T3 Code session declares | 27bee4cc | none: no row for this change | no campaign | scenario only | test_board_read_key.py, test_board_restart.py, test_board_running.py, test_board_web_commands.py, test_watch_board.py and 1 more |
| chart the orchestration share of the spend on the Dashboard | bfa48911 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_dashboard.py, test_board_dashboard_all.py, test_dashboard_share_web.py |
| keep the sliced wait under 4 minutes, one call per response | e7160890 | none: no row for this change | no campaign | scenario only | test_help_topics.py, test_worker_slices.py |
| workers wait for a long command in slices, keeping their cache warm | 75776913 | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_help_topics.py, test_worker_slices.py |
| bring an idle Board near zero CPU and keep it listening | 32b957e0 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_quiet.py, test_board_relisten.py, test_file_watch.py, test_links.py |
