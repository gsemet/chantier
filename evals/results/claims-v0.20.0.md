# Claims of v0.20.0

Since v0.19.0, at 07fcf6e (origin/main). Runs: real-foreman-2026-12-27-run14.md.

One eval run: real-foreman, run 14, 2026-12-27, T3 Code, in stack mode, at commit 2bcd9780. It **does not count toward a release**: its audit exited 1 (494 of 495 checks; its report reads the failed check, J14, as an audit error), while its judge passed all 6 heads. No claim is therefore marked `exercised`. The table was written after the run, from the `feat:` and `fix:` commits since v0.19.0. A claim that a changed check of `just test` or `just scenario` proves is `scenario only`; its evidence names the test or scenario files the commit changed that are still in the tree (not each case). Every other claim is `not exercised`.

0 claims `exercised`, 46 `scenario only`, 5 `not exercised`.

| Claim | Commit | Rail | Can come up in | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| keep the batch view buttons in sight and zoom the narrow Batches page | 07fcf6ef | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_phone.py, test_board_web_menu.py |
| copy the cost receipt as a short or a long image | 2bcd9780 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_cost_shares_web.py |
| name every bar to leaving draft after stack --draft | aa0946a6 | none: no row for this change | no campaign | scenario only | test_chain_lines.py, test_cli_shape.py, test_stack_hold.py, test_usage_forms.py |
| print the next step past the context maximum and after stack and release | 737accfb | none: no row for this change | no campaign | scenario only | run_scenario.py, test_cli_shape.py, test_context_line.py, test_next_advice.py, test_release_grant.py and 1 more |
| create the repository and move a plan to a surface | a7b5f424 | none: no row for this change | no campaign | scenario only | test_help_topics.py, test_migrate.py, test_migrate_safety.py, test_store_reads.py |
| start the spec-writer and critics as native subagents | a9dc7fe6 | none: no row for this change | no campaign | scenario only | test_help_topics.py, test_host_rows.py |
| show a Driver only the CI and PR template text that applies | 894cc142 | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_handback_text.py, test_help_topics.py, test_playbook_config.py, test_template_line.py |
| aim the cost scorecard at model calls and text read | 7d468c3c | none: no row for this change | no campaign | not exercised |  |
| keep the environment edits made while a save is in flight | 8f382c16 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_config.py |
| describe the environments on the Configuration page | 5f5bf3de | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_config_surface.py, test_web_config.py |
| count the cost of a Driver that runs on another machine | bd4674c6 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_driver_elsewhere_cost.py, test_store_reads.py |
| print the Foreman's whole start prompt | 72474399 | J1 | real-foreman | scenario only | test_brief.py, test_brief_foreman.py, test_open_empty_batch.py, test_session_titles.py |
| take --print and --sync before or after the root options | 037a66fa | none: no row for this change | no campaign | scenario only | test_launcher.py |
| pass --project to the launcher only in a planning surface | 8b938d39 | none: no row for this change | no campaign | scenario only | test_launch_modes.py, test_plugin_files.py |
| say who syncs and show the launcher's argument order | 26415feb | none: no row for this change | no campaign | scenario only | test_launch_modes.py, test_plugin_files.py |
| run the CLI through the launcher | e72204ab | none: no row for this change | no campaign | scenario only | run_scenario.py, test_allow_rules.py, test_cli_stop.py, test_command_names.py, test_help_topics.py and 2 more |
| keep the configuration readable with environments described | d28e2bcf | none: no row for this change | no campaign | scenario only | test_board_config_surface.py |
| describe the machines that run Drivers and limit their slots | 20672c81 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_brief_bytes.py, test_environments.py, test_help_topics.py, test_watch_idle.py |
| give each gate run on another machine its own id | a975b2ba | none: no row for this change | no campaign | scenario only | test_remote_steps.py |
| hold a Driver on another machine when something goes wrong | 8e42278a | none: no row for this change | no campaign | scenario only | run_scenario.py, test_help_topics.py, test_remote_driver.py, test_remote_seen.py, test_remote_steps.py |
| name only the steps a Driver records by phase | 84712a5b | none: no row for this change | no campaign | not exercised |  |
| start a worker in one command and record its step | 6911c7a0 | J1 | real-foreman | scenario only | test_brief.py, test_brief_step.py, test_carry_moves.py, test_cli_runs.py, test_context_limits.py and 4 more |
| document and prove a Driver on another machine | fa398812 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_help_topics.py, test_host_rows.py, test_remote_brief.py, test_remote_delivery.py and 1 more |
| serve a CR whose Driver works on another machine | 4632a4f6 | none: no row for this change | no campaign | scenario only | test_gate_waiver_handback.py, test_handback_text.py, test_next_advice.py, test_push.py, test_remote_brief.py and 4 more |
| keep the near match of a looser name | 8e5efb24 | none: no row for this change | no campaign | scenario only | test_help_names.py |
| answer a command name and keep the known names of a call | 9dfd7a6a | none: no row for this change | no campaign | scenario only | test_help_names.py, test_help_topics.py |
| refuse a remote whose password holds a raw URL delimiter | fefff609 | none: no row for this change | no campaign | scenario only | test_surface_init.py, test_surface_remote.py |
| initialise a new project on a planning surface | 2733d076 | none: no row for this change | no campaign | scenario only | test_board_writes.py, test_help_topics.py, test_surface_init.py, test_surface_remote.py |
| keep the restacked handover code within the lint and test limits | d3c6b7f2 | none: no row for this change | no campaign | scenario only | test_host_rows.py |
| ask the user nothing for a handed-over CR's waits | d7fcae15 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_triage.py |
| hand a Driver's work over to the user and take it back | 81317766 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | run_scenario.py, test_brief_bytes.py, test_help_topics.py, test_order_handover.py |
| tell no first newest-model record and report both stale configuration files | 64cbd917 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_model_lists.py, test_web_config.py, test_web_zoom_address.py |
| keep the address fragment and a pending surface change on the configuration page | 494e268a | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_model_lists.py, test_watch_events.py, test_web_config.py, test_web_zoom_address.py |
| put the configuration on one page and add newest-<family> models | 912aaa62 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_config.py, test_model_lists.py, test_models_command.py, test_watch_events.py, test_web_config.py |
| run a study in a Researcher session, not as a CR of a batch | 35cb2da4 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_brief.py, test_brief_bytes.py, test_context_limits.py, test_demo_driver.py and 13 more |
| set a role's models at the planning surface's root with --surface | 29be79f0 | none: no row for this change | no campaign | scenario only | test_help_topics.py, test_models_command.py |
| print the checkout sync instructions in dev mode only | 98be76df | none: no row for this change | no campaign | scenario only | test_help_pages.py, test_help_topics.py |
| keep a placed study in the stack and stop the repeated overdue reminder | 8959d37b | none: no row for this change | no campaign | scenario only | fake_gh.py, run_scenario.py, test_brief_bytes.py, test_help_topics.py, test_next_stack_upkeep.py and 3 more |
| name the stack's delivery in the batch chip | 64087745 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_batch_chip.py |
| record the T3 Code thread id, say UTC on lease times, state where the write guard runs | 234d53d0 | none: no row for this change | no campaign | scenario only | test_access.py, test_help_topics.py, test_host_rows.py, test_lease_commands.py, test_leases.py and 1 more |
| write release notes for readers who do not know the feature | 014228be | none: no row for this change | no campaign | scenario only | test_help_topics.py, test_release_template_card.py |
| refuse VERIFIED while a numbered point has no line | 917a91ce | C6 | real-foreman | scenario only | run_scenario.py, test_brief_bytes.py, test_help_topics.py, test_verdict_note.py |
| have the Inspector try to refute the change | 609be2ba | none: no row for this change | no campaign | not exercised |  |
| keep the Claude Code start-foreman row within the line limit | f6fc1e07 | none: no row for this change | no campaign | not exercised |  |
| print the exact session title at the start of a CoS or a Foreman | ca0b20e4 | none: no row for this change | no campaign | scenario only | test_brief.py, test_brief_bytes.py, test_help_topics.py, test_session_titles.py |
| offer the retro at the pause and file only the picked points | 76cc32c4 | J14 | real-foreman | scenario only | run_scenario.py, test_batch_end.py, test_brief_bytes.py, test_help_topics.py, test_retro_draft.py |
| list the file command among the Chief of Staff's commands | d107302e | none: no row for this change | no campaign | not exercised |  |
| offer to keep a user's correction as a project rule | 955616b6 | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_cards_correction_rule.py, test_help_topics.py |
| check before the bump, and never bump twice | 14dbf24e | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_release_tag.py |
| ship Opus 5.6 and Sonnet 5.6 as the default Claude models | c2a49f30 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_board_griller.py, test_costs.py, test_demo_driver.py, test_model_lists.py and 8 more |
| detect a declared planning surface when --project is missing | 54b1be59 | none: no row for this change | no campaign | scenario only | test_declared_surface.py |
