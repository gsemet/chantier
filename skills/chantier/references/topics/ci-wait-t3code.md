# CI

While CI runs, do everything that needs no result first: `pr-body.md` and the description as far as they go, the archive's `delivery.md` when `take` printed an archive path, your notes. Then wait inside your turn, a bounded poll at a time: a thread that completed is not woken by a command's end (`$CHANTIER host end-turn-background`).
- The poll: one command that waits for the checks and returns, in the foreground, with the shell tool's longest timeout where the tool takes one: the forge's watch (`gh pr checks <pr> --watch`, `glab ci status --live`). It runs the same in PowerShell 5.1 and in Git Bash. No background shell, no loop of your own around it (`help session-shell`).
- Before the first poll, and again after a return with a check still running, `lease <unit> hold --lease <n>` when the wait is over 3 minutes (`help lease`).
- A return by the tool's timeout is no result, and the command it cut keeps running in the background: stop it by its id (`$CHANTIER host stop-own-background-task`) before the next poll. Then read the list of checks at the pushed head (the only source, below) and, while a check still runs, run the next poll. A return with a result is judged as below.
