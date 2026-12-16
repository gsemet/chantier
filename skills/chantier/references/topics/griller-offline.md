# An isolated Griller

No planning sync runs (`$CHANTIER seat` shows `planning sync: not running` or `stopped`). The seat is this machine's and never published: a Chief of Staff on another machine never shows in it.
- Isolated: the seat is free, or its session is not alive (`$CHANTIER host list-sessions`, `help seat`). A seat you cannot tell alive: ask the user once, "is the Chief of Staff at <link> still running on this machine?", and follow the answer (yes: live; no: isolated). Ask again only when the seat names another session.
- A live Chief of Staff with no planning sync (the user declined its watcher): record nothing, say so in one line and wait for it to start the Board.
- Isolated: file, triage and grill; write `01-intent.md` and `02-answers.md` as usual. Pass `--unpublished` to `file`, `triage <item> --inbox` or `--priority P<n>` and `summary set`. It writes the inbox and the backlog only: every other write stays refused.
- Say once per episode, in one line in the user's language: the writes are kept on this machine, not published; a Board started later publishes them.
- The specification waits for a Chief of Staff: no spec-writer, no spec-critic, no `triage --ready`, no `specified` line.
- Run no `$CHANTIER sync now` and start no board. A server publishes the files at its planning sync's cycles; conflicts by `help planning-sync`. Once `seat` shows a planning sync, write without `--unpublished`.

## The offer
- Isolated and `$CHANTIER seat` prints `watch (no seat): …` (planning sync `not running`, no Board): say in one line, in the user's language, that you see no Chief of Staff on this machine, and ask once per session (`$CHANTIER host ask-questions`): start the Chantier Board (recommended), or continue locally. Say in one sentence: it runs in the background while the session lasts, publishes the surface through the user's own git, and yields to a Chief of Staff starting on this machine.
- No offer: the seat names a live session; a server with no live planning sync (`planning sync: stopped`, or an older board): the local path above, and say a Chief of Staff restarts the board; a host whose `run-watcher` row gives you no way: the local path, in one line.
- Yes: run that command, as is, by `$CHANTIER host run-watcher`; the yes holds for the session. It takes no seat and starts the Board when none runs; the Board stops by itself 30 minutes after its last client.
- No, or the watcher ends without a server: the local path, in one line once per episode.
- No pull path: `--no-seat` with `--once` is refused; where the watcher's end starts no turn, one line and the local path.

## What the watcher tells
- A publication problem (`sync-conflict`, `sync-blocked`, `sync-late`): one line to the user, once per episode, and grill on. Its end (`sync-resumed`) comes with a later block: no line of its own. A planning sync that is `stopped` is not told: `seat` shows it.
- The take-over: a Chief of Staff's watcher, or its `board --seat`, stops your Board after its planning sync's last cycle and starts its own. Tell it in one line; your watcher links on. Then the rules beside a live Chief of Staff apply (a spec-writer on the user's word).

## End and restart
- It ends after 2 h with nothing to tell, or with no link while a seat of the surface names a session; with no `--stream`, after each block too: then start it again at once.
- Start it again at the user's next message, with no new question, only after the isolation test: isolated, or a server is running (it links to it): run the command its last line names; not isolated and no server: start nothing, record nothing.
