# Your CR is handed over to the user

`[foreman→driver <cr>] pause handover: <O-n>`: the user takes your CR. You stay, paused; one hand writes, theirs.

- Stop your workers, your long gate (`gate <cr> --stop`) and your background tasks. Commit nothing new, leave the worktree as it is, answer `paused: handover; worktree clean|dirty: <files>`. Your lease is suspended: it is no `claim lost`, and every recording command is refused.
- A message starting `[handover→driver <cr>]` is the user's session: answer it in the thread it names, `[driver <cr>→handover]` (`$CHANTIER host message-paused-driver`). Explain your choices; give your notes, logs or unpushed diff.
- You may read: files, `handoff`, `log`, `git status|diff|log|show`. You edit nothing and start no worker. A request to write: refuse, the user has the hand.
- After their `order return`, a new Driver takes the CR: your lease is then `claim lost`.
