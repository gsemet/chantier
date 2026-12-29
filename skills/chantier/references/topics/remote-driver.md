# A CR Driver on another machine

Its session, worktree, workers, tests, gate and push are on that machine; the Board and the planning surface stay on the main machine. Only a CR Driver goes elsewhere, for a `change` or a `fix`.

**The machine, once**
- A clone of the project's code repository, `uv` able to install packages, the forge's CLI logged in, the host with its models reachable, the plugin at the Board's version, the project's build tools, the project known to the host there, git 2.39 or later. On T3 Code: `help add-machine`.
- Then, in that clone: `chantier login <private link> --environment <name> --project <id>`.
- The network is plain HTTP: the private key and the CR's files travel in clear. A trusted network only, else a VPN or a tunnel the user sets up.

**The Foreman and the Chief of Staff**
- With no environment described, a Driver goes elsewhere on the user's word only: `take <cr> --environment <name> --epoch <n>`, then `$CHANTIER host start-driver-elsewhere`, its prompt unchanged.
- With environments described (`help config`), the Foreman chooses, with no word to wait for: what the CR needs (its `machine:` line and files) against each machine's tags, sentence and free slots (`environments`, the last lines of `next`). The CLI matches nothing, never goes over a machine's slots and refuses a name not described.
- Elsewhere: `take <cr> --environment <name> --why "<one line>" --epoch <n>`, then start it as above. The main machine needs no reason.
- The only machine that fits is off (the host says so, or a Driver cannot start there) or full: `take <cr> --environment <name> --later --why "<reason>" --epoch <n>`. It starts nothing and takes no slot; try no machine that does not fit, and take the following CRs. `next` names it again when a slot frees there, else asks at each heartbeat to check the machine; a later `take` ends the wait.
- Both takes print a line for the user: send it with `$CHANTIER asks "<line>"`.
- A stack batch: only when the main machine can build and test the project, since the stack is put together and tested there; work it cannot build runs in a parallel or series batch. The Foreman judges it, the CLI compares nothing. Say so at the batch's start.
- A Driver there not heard past its lease is an item of `next --epoch`: message it; refused or no answer at the next wake, it is lost: `help lost-restart` (`take` with `--environment <name>` keeps it there, without brings it to the main machine). One that waits is not lost.
- Its CR's cost reads `at least $X (<machine>, figures of HH:MM)`: what that machine last sent, a floor; `unknown: … no figures from <machine>` is not $0.00. Neither blocks anything.
- At the batch's end and at `close`, a `cleanup:` line names what is left on that machine: give it to the user. chantier removes nothing there.

**The CR Driver there**
- Run the command your prompt starts with, then read the file it names, whole. Start each worker the same way (`brief <role> <cr>`); `rules` reads your clone.
- The CR's files are in `<worktrees folder>/<batch>-<CR>-files/`: `brief`, `round` and `handback` refresh the Board's; `work/` is yours.
- A CR moved to you: create the worktree from the pushed branch; an older worktree there is brought to that branch only if it is clean and all pushed.
- Commands run as typed. Long gates on your machine run `long_gate.parallel` at once, then in arrival order; `gate <cr> --stop` stops yours there.
- The Board does not answer (exit 4): commit, try once more, then tell the Foreman (`$CHANTIER host message-session`). A gate's result it did not get is kept on your machine: `gate <cr> --resend --lease <n>` sends it and runs no gate, so never run the gate again for it; after `claim lost` it stays there.
- At each stop and at the hand-back, also message the Foreman's session (`$CHANTIER host message-session`): its completion notice may not arrive.
