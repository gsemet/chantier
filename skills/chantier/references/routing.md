# Routing

Who talks to whom. A message is one line, prefixed by `[sender→receiver]`, in plain words, with
full URLs. The CLI prints the lines that carry state (an order, an ask, a hand-back); the sender
passes them as printed. A lost line loses nothing: the Chief of Staff reads `$CHANTIER asks`,
the Foreman `$CHANTIER status`, a new Driver `$CHANTIER handoff <cr>`.

| From → to | Lines |
| --- | --- |
| Chief of Staff → Foreman | `order O-<k>: …` (printed by `$CHANTIER order`), `retro <batch> [since <n>]` (the user's yes to a retro), `ping` |
| Foreman → Chief of Staff | `ready <batch>`, `ask <A-k>: …` (printed by `$CHANTIER asks`), `pong <status line>`, `final <STATUS.md path>`, `push <branch> <expected remote sha> <local sha>` (a Driver's refused force push the Foreman judged legitimate and the host refused it, or the Foreman did not try: its route rule missing; `help refused-push`), `pushed <branch>` (the Foreman ran a Driver's refused force push; for the report), `push failed <branch> <text>` (a failed lease at the Foreman's push; told to the user at once), `push refused <branch>: not a chantier branch (<cr>)` (a push of a branch that is not chantier's, never run; information for the user, nothing to answer), `rebase <branch> <base>` (a Driver's refused rebase that the Foreman could not run: the host refused it or its rule is missing; `help refused-rebase`), `chain <cr> after <cr>: <reason>` (a queued CR the Foreman chains; the Chief of Staff records it at once, without the user's word), `switched to direct mode <batch>: stopped <cr>…\|none` (the answer to `switch to direct mode`), `parked <cr>: <waits>; …` (the line `park` prints, passed as it came), `unconfirmed <cr> <pr>: the forge shows <state>, base <base>` (a `forge saw merged` line of the Foreman's watcher that the forge does not confirm: nothing recorded; the Chief of Staff checks it itself) |
| Chief of Staff → Foreman | also `pushed <branch>`, `push failed <branch> <text>`, `push refused <branch>: <reason or git's exact text>` (the CR's fresh Driver then hands back `blocked refused <exact text>`), `checks red <cr> <pr> at <head7>` (a red CI on a PR ready to merge, relayed from a watcher only while `status` shows `foreman watch: not running`; the Foreman records nothing for it), `conflicting <cr> <pr> at <head7>` (a batch PR in conflict with its base, relayed on the same condition as `checks red`; the Foreman records nothing for it and has the CR's Driver rebase, `help wakes-forge`; with the Foreman's watcher running, it hears the merge, red CI, conflict or met wait from its own watcher and the Chief of Staff sends none of the four), `chief-of-staff <session id>` (a hand-over: the new Chief of Staff's session), `switch to direct mode` (the Foreman stops its Drivers, answers and stops; `help direct-mode`) |
| Chief of Staff → Chief of Staff (hand-over) | `your turn, you are the Chief of Staff`; back: `I have the batch` |
| Griller → Chief of Staff | `<slug> specified` (required for a CR marked for the running batch, optional otherwise), `files for <slug>: <paths>` (a Griller in a worktree) |
| Foreman → Driver | `note <text>`, `fix <fix-cr>`, `ping`, `stop`, `stop hold: <O-n>` (the user held the CR), `rebase: <cr> dropped` |
| Driver → Foreman | `hand-back ready to merge <link> [<text>]` or `hand-back PR in draft <link> [<text>]` (the word is the CLI's; the text: the PR stays a draft, and why), `hand-back blocked <reason>` (printed by `$CHANTIER handback`), `anomaly <text>`, `pong <step>`, `stopped: held; worktree clean\|dirty: <files>` (the answer to `stop hold`), `push <branch> <expected remote sha> <local sha>`, `rebase <branch> <base>` (a rebase the host refused; `help refused-rebase`) |
| QA driver → Foreman | `qa done <folder> <n> findings`, `qa blocked context <folder>: <where it stopped>` (past the context maximum) |
| Stack driver → Foreman | `hand-back ready to merge <stack link> <cr>=<link>…`, `anomaly <cr> <text>` |

In direct mode the steering session is the Chief of Staff: the rows between the Chief of Staff and
the Foreman do not travel (what it would send itself is not sent; an ask is still recorded with
`$CHANTIER asks`), and a Driver's lines go to the Chief of Staff, keeping the `foreman` prefix of
the steering session's lines.

A host's notice that the Foreman's session ended a turn is not a line of this table. The Chief of
Staff acts on no such notice, except one that shows the Foreman stopped on an error, which it tells
the user in one line (Claude Code: `help host-turn-end`).

The Chief of Staff's subagents (the Demo driver, the Spec-writer, the Spec critic) answer the Chief of Staff alone, in their
reply (a Griller's spec critic answers that Griller); they send no line to the Foreman or a Driver.

Grillers send nothing else, to no Foreman and no Driver. The user talks with the Chief of Staff
and with Grillers, about the backlog only in a Griller.

The user talks about a batch only with the Chief of Staff; a Driver's question reaches them as a `blocked
<cr> question: …` ask, and the answer comes back to a new Driver as a note.
