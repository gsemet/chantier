# Claims of v0.19.0

Since v0.18.0, at 2df1391 (origin/main). Runs: real-foreman-2026-12-17-run13.md.

One eval run: real-foreman, run 13, 2026-12-17, T3 Code, in stack mode, on `main` at 72eccda. It passed its audit (436/436, exit 0) and its judge (6 of 6), so it counts toward the release. The table was written after the run, from the `feat:` and `fix:` commits since v0.18.0. A claim is `exercised` only when the run marked its Rail `seen, right` or `seen, wrong` and the claim's own situation came up. A claim that a changed check of `just test` or `just scenario` proves is `scenario only`; its evidence names the test or scenario files the commit changed that are still in the tree (not each case, and not run by the eval's operator). Every other claim is `not exercised`.

0 claims `exercised`, 28 `scenario only`, 5 `not exercised`. The run's stack of five sandbox changes brought none of these claims to the test: no board page, Demo driver, surface slot cap or idle-slot alarm came up.

| Claim | Commit | Rail | Can come up in | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| keep the DAG card's number and badge on one row | e5d193e6 | none: no row for the board, its hub, the pane or the live view | no campaign | not exercised |  |
| a DAG tab for a batch, layered top to bottom with small cards | f712c366 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_dag_web.py, test_board_design.py, test_board_graph_arrows.py, test_board_pan_web.py, test_board_timeline_web.py |
| spread the Gantt's arrow-origin pills that would meet | 72eccda5 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_zoom_address.py |
| full page and the zoom in the address for the Batch views, arrow origins on the Gantt | b07a57f5 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_zoom_address.py |
| give the quiz boots of a role with brief options their facts | aef65aeb | none: no row for this change | no campaign | not exercised |  |
| a Demo driver prepares the owner's visit of a stack or a batch | dc989c45 | none: no row for this change | no campaign | scenario only | test_brief.py, test_brief_bytes.py, test_card_homes.py, test_demo_driver.py, test_help_topics.py and 4 more |
| fit the three worker cards to their byte figures, and Copilot's bare context line in the run test | 291c590f | none: no row for this change | no campaign | scenario only | test_cli_runs.py |
| status for one CR, and a bare 'context: not measured' on T3 Code and Copilot | ba873424 | none: no row for this change | no campaign | scenario only | test_context_line.py, test_cr_path.py, test_status_cr.py, test_verdict_note.py |
| let Ctrl or Cmd+Enter on a Timeline block add its run to the selection | 70479da6 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_timeline_render.py |
| keep the Timeline's hours and lead line on top and let a click keep runs lit | 38bd62c2 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_pan_drag.py, test_web_timeline_render.py |
| show mocks in the current look, recap each round, end clearly | 0075102e | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_grill_visuals.py, test_help_topics.py, test_host_rows.py |
| draw the dashed met arrows and keep narrow cards whole | 08a6d249 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_design.py, test_board_graph_arrows.py, test_board_web_menu.py |
| one Batch Graph view for one or many projects, in aligned bands | 4fa5afc2 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_graph_arrows.py, test_board_pan_web.py, test_board_web_menu.py |
| scope the sidebar fold button's size to the sidebar head | 229812e2 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_sidebar_fold.py |
| collapse the sidebar to a strip of icons and move the menu to the bottom at 1000px | 1da79632 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_layout_steps.py, test_board_pan_web.py, test_board_sidebar_fold.py |
| keep a never-taken CR's closed Time card as live and tidy the closed Gantt's labels | 77d36faa | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_batch_times.py, test_web_batch_draw.py |
| draw a closed batch's Timeline, Gantt and Time cards from its record, its archived steps or its dates | 245fefb6 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_links.py, test_board_timeline_web.py, test_web_batch_draw.py |
| a closed batch's record keeps its CRs' times and batch.times serves them | 24d108f6 | none: no row for this change | no campaign | scenario only | test_batch_times.py, test_board_read_key.py, test_board_times.py, test_newer_data.py, test_server_api_calls.py |
| the Foreman fills free slots at once and an idle slot raises an alarm | 8d7eb971 | none: no row for this change | no campaign | scenario only | run_scenario.py, test_brief_bytes.py, test_cli_units.py, test_help_topics.py, test_idle_slots.py and 10 more |
| a soft shadow where a Batch Kanban column can still scroll | 8af66198 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_web_shade.py |
| carry a verdict over a clean move, brief repeat passes with their delta, note a drifted description | e90b2226 | none: no row for this change | no campaign | scenario only | test_brief_bytes.py, test_brief_once.py, test_carry_moves.py, test_carry_ready.py, test_carry_verdict.py |
| keep the slot box's text in view and its width equal to its stretch | b2f68779 | none: no row for the board, its hub, the pane or the live view | no campaign | not exercised |  |
| show the project's slots over time on the batch Timeline | 4ce384d7 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_timeline_slots_web.py, test_board_timeline_web.py |
| cap the Drivers running across a planning surface | c45fac9d | none: no row for this change | no campaign | scenario only | test_board_config.py, test_board_config_surface.py, test_board_slot_series.py, test_board_times.py, test_event_types.py and 6 more |
| .gitattributes and tool comments name forge/schemas.json | edefa47d | none: no row for this change | no campaign | not exercised |  |
| the forge reader's cycle uses ForgeReader, the class's new name | 4f8c6b22 | none: no row for this change | no campaign | scenario only | run_scenario.py |
| Batches page under All projects, one graph column per running batch | a6a026cf | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_dashboard_client.py, test_board_graph_arrows.py, test_board_pan_web.py, test_board_web_menu.py |
| PRs block as one capped item, kanban zoom and very small cards | f05e0eb1 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_pan_web.py, test_board_prs_block_web.py |
| mark a CR at any grill stage, show the grill as a dot and the paused batch as a banner | 5985d349 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | run_scenario.py, test_board_running_lane.py, test_running_batch.py, test_web_triage.py |
| green READY TO CLOSE stamp on the Costs receipt of a paused batch whose CRs have all ended | 4b4ddd2d | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_cost_shares_web.py |
| links take the theme colour and CR or PR numbers stay on one line | 0ae8c438 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_links.py |
| keep CR ids and figures whole in narrow lists | d0fb8230 | none: no row for the board, its hub, the pane or the live view | no campaign | not exercised |  |
| lay out every board page by the width it really has | 7b38d3f8 | none: no row for the board, its hub, the pane or the live view | no campaign | scenario only | test_board_graph_arrows.py, test_board_layout_steps.py, test_board_phone.py |
