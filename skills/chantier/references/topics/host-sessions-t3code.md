# T3 Code: sessions

- The Chief of Staff starts a Foreman thread with `t3_thread_launch` (using `workspaceStrategy:
  {"type": "root"}` on the project or planning surface checkout, never a worktree) and sends orders
  with `t3_thread_send`.
- Drivers and workers run as child agents started with `delegate_task` (`mode: "async"` for
  Drivers, `mode: "wait"` or `"async"` for workers), stopped with `task_cancel` (never
  `t3_thread_interrupt` on a child thread).
- `t3_thread_list` and `t3_thread_read` inspect active threads and their `status` (`running`,
  `idle`, `completed`, ...), so a new session can tell whether the seat's thread is still live.
- `t3_thread_update` (`action: "rename"`) renames the current thread.

[Trials](../../../../docs/proofs/t3code.md#list-sessions)
