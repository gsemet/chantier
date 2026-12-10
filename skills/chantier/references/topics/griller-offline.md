# An isolated Griller

No writer runs (`$CHANTIER seat` shows `writer: not running` or `stopped`). The seat is this machine's and never published: a Chief of Staff on another machine never shows in it.
- Isolated: the seat is free, or its session is not alive (`$CHANTIER host list-sessions`, `help seat`). A seat you cannot tell alive: ask the user once, "is the Chief of Staff at <link> still running on this machine?", and follow the answer (yes: live; no: isolated). Ask again only when the seat names another session.
- A live Chief of Staff with no writer (the user declined its watcher): record nothing, say so in one line and wait for it to start the server.
- Isolated: file, triage and grill; write `01-intent.md` and `02-answers.md` as usual. Pass `--unpublished` to `file`, `triage <item> --inbox` or `--priority P<n>` and `summary set`. It writes the inbox and the backlog only: every other write stays refused.
- Say once per episode, in one line in the user's language: the writes are kept on this machine, not published; a surface server started later publishes them.
- The specification waits for a Chief of Staff: no spec-writer, no spec-critic, no `triage --ready`, no `specified` line.
- Run no `$CHANTIER sync now` and start no server. A server started later, by any session, publishes the files at its writer's first cycle; conflicts by `help writer`.
