# T3 Code: the heartbeat

The steering session arms its heartbeat with the T3 Code `schedule_task` (or native cron `schedule`)
tool when available, running `chantier status --refresh --batch <batch> --epoch <n>` at the
configured `steering_wake` interval (`15m` by default, read from `timing: T3 Code session:`).

At every pause, the automatic one included, delete the scheduled task (`delete_scheduled_task` or
`manage_task` `kill`) and record the stop with `chantier status --stop-heartbeat --batch <batch>
--epoch <n>` (`pause` already records it).

The watcher's scheduled task (host row, `$CHANTIER host run-watcher`) is another task, never armed beside the
heartbeat. When you delete the heartbeat at a pause, arm the watcher's task in the same turn (not
at the Foreman's `final`); when you arm the heartbeat again, delete the watcher's task in the same
turn. While the heartbeat is armed, its wake restarts the watcher on its `watch: not running` line.

[Trials](../../../../docs/proofs/t3code.md#heartbeat)
