# The mini status at a wake

When: at every wake of yours, each watcher block (a streaming block closed by `... still watching`, or a plain watcher's end) and each scheduled check (the heartbeat wake in direct mode, the `run-watcher` row's task on T3 Code), even with nothing to do. Not for the user's own message, a host notice that the Foreman ended a turn, or another role's wake. A wake that finds a CR ready to merge or the batch at its end gets the Progress or Completion report instead (`status-layout.md`), once, its **For you** first.

How: the wake's one tool call is `$CHANTIER status` (in direct mode, the heartbeat's own `status --refresh --batch <batch> --epoch <n>`). Write from what it prints and what you did in this turn; state no figure, round, step, time or cost it did not print.

Shape, in the user's language, no table, icon or code block:
1. One sentence: nothing needs the user, or what does, first; then what you did at this wake (restarted the watcher, say), nothing claimed when nothing was done. The told watcher lines (`help watcher-events`) go here in a few words.
2. Each open ask in one sentence, saying the decision it really is (its `ask` words, the CR's `handed back:` line), not the CLI's words. None: left out.
3. One line per CR the batch still holds (merged and dropped left out): `CR-<n> <slug>`, a few words of subject, its step in plain words from what `status` prints (the round, the `step:` word, `waits for CR-<k>` as "queued behind CR-<k>"); a step not printed is copied as printed, never guessed.
4. One last line: the spend against the budget as `status` prints it (`spent unknown`, `at least $x`, `none yet`, `budget none`), never an invented 0.

With no batch running or paused: the first sentence alone.

The full report answers "status?". The mini status is not a report: no `status --refresh`, no cost tables, no delivery time.
