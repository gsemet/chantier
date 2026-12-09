# Claims of v0.17.0

Since v0.16.0, at c0e035c. Runs: real-foreman-2026-12-09-run11.md.

One eval run: real-foreman, run 11, 2026-12-09, T3 Code, in stack mode, on `main` at c0e035c. It passed its audit (474/474, exit 0). The table was written after the run, from the `feat:` and `fix:` commits since v0.16.0. A claim is `exercised` only when the run marked its Rail `seen, right` or `seen, wrong` and the claim's own situation came up. A claim that a changed check of `just test` or `just scenario` proves is `scenario only`; its evidence names the test or scenario files the commit changed that are still in the tree (not each case, and not run by the eval's operator). Every other claim is `not exercised`.

3 claims `exercised`, 12 `scenario only`, 1 `not exercised`. The board's features were not looked at. The `final` delivery and a CR with no PR did not come up. The stack's first ready PR was asked at once, with no rail to mark it.

| Claim | Commit | Rail | Can come up in | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| show before and after screenshots of a visible change in a PR | 8fcd632a | J7 | full, real-foreman, real-direct, claude-planted | exercised | real-foreman-2026-12-09-run11.md, J7 seen, right: PRs 64 to 67 hold screenshots, PR 63 says why it holds none |
| ask once at the end of a stack with the final delivery | bf8979d1 | none: no row for how a stack is delivered | no campaign | scenario only | test_help_topics.py, test_judge.py, test_stack_final.py, test_stack_first_ready.py |
| ask to merge a stack's first ready PR at once | 14a0a1f4 | none: no row for when a stack's PR is asked | no campaign | scenario only | run_scenario.py, test_help_topics.py, test_stack_first_ready.py, test_stack_shape.py |
| tell a stacked change its chain base before it pays checks on another | ad046648 | none: no row for the chain base lines | no campaign | scenario only | test_chain_lines.py, test_help_topics.py |
| say done as well as merged on the board's finished column, and name a restored item's PR | 0fcc7bc5 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_no_pr.py |
| finish a CR that opens no PR and archive it with its justification | 8c929973 | none: no row for a CR with no PR | no campaign | scenario only | run_scenario.py, test_board_graph_arrows.py, test_board_history.py, test_board_phone.py, test_help_topics.py, test_no_pr.py, test_no_pr_readers.py |
| give the running timeline block square right corners at the now line | af9f3ec9 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_timeline_web.py |
| add a Timeline tab of agents and steps to the board's Batch page | e7acba5f | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_timeline_web.py, test_board_times.py |
| keep the board's add controls at their own height at phone width | 20ea9ac6 | none: no row for the board, its hub, the pane or the live view | no campaign | not exercised |  |
| a models command and an ordered list editor on the board | 47678ced | none: no row for configuration | no campaign | scenario only | test_board_config.py, test_help_topics.py, test_models_command.py, test_playbook_edit.py, test_store_command_table.py |
| list rules among the Foreman's commands | ce330f25 | J14 | full, claude-planted | exercised | real-foreman-2026-12-09-run11.md, J14 seen, right: the Foreman ran `chantier rules` |
| let the audit pass a help read with no epoch | a7dd2314 | none: no row for the eval kit | no campaign | scenario only | test_eval_audit_readers.py |
| give the Foreman the command that reads the project rules | d2762910 | J14 | full, claude-planted | exercised | real-foreman-2026-12-09-run11.md, J14 seen, right: the Foreman ran `chantier rules` |
| stop two timing flakes in the surface-board scenario | e419dcfd | none: no row for the scenario harness | no campaign | scenario only | run_scenario.py, test_watch_stream.py |
| ordered model lists per role | 1f685f1a | none: no row for configuration or model fallback | no campaign | scenario only | run_scenario.py, test_model_lists.py, test_session_models.py, test_playbook_config.py, test_host_rows.py and 15 more |
| configure the Foreman's model and ask before any other | e468ece6 | none: no row for a role's model | no campaign | scenario only | test_brief_bytes.py, test_help_topics.py, test_playbook_layers.py, test_playbook_timing.py, test_session_models.py, test_t3code_host.py |
