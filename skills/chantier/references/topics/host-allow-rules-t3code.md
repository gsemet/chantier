# T3 Code: allow rules

P10 does not run on T3 Code and no `~/.claude/settings.json` allow rule is written there.

Tool permissions in T3 Code follow the thread's `runtimeMode` (`full-access`, `auto`,
`auto-accept-edits`, `approval-required`), inherited by child tasks started with `delegate_task`
(or narrowed when explicitly requested).

[Trials](../../../../docs/proofs/t3code.md#other-configuration)
