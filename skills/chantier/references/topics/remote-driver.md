# A CR Driver on another machine

Its session, worktree, workers, tests, gate and push are on that machine; the Board and the planning surface stay on the main machine. Only a CR Driver goes elsewhere, for a `change` or a `fix`.

**The machine, once**
- A clone of the project's code repository, `uv` able to install packages, the forge's CLI logged in, the host with its models reachable, the plugin at the Board's version, the project's build tools, the project known to the host there.
- Then, in that clone: `chantier login <private link> --environment <name> --project <id>`.
- The network is plain HTTP: the private key and the CR's files travel in clear. A trusted network only, else a VPN or a tunnel the user sets up.

**The Foreman and the Chief of Staff**
- A Driver goes elsewhere on the user's word only, until environments are described: `take <cr> --environment <name> --epoch <n>`, then `$CHANTIER host start-driver-elsewhere`, its prompt unchanged.
- A stack batch: only when the main machine can build and test the project, since the stack is put together and tested there; work it cannot build runs in a parallel or series batch. Say so at the batch's start.

**The CR Driver there**
- Run the command your prompt starts with, then read the file it names, whole. Start each worker the same way (`brief <role> <cr>`); `rules` reads your clone.
- The CR's files are in `<worktrees folder>/<batch>-<CR>-files/`: `brief`, `round` and `handback` refresh the Board's; `work/` is yours.
- A CR moved to you: create the worktree from the pushed branch; an older worktree there is brought to that branch only if it is clean and all pushed.
- Commands run as typed. One long gate at a time on your machine; `gate <cr> --stop` is refused.
- At each stop and at the hand-back, also message the Foreman's session (`$CHANTIER host message-session`): its completion notice may not arrive.
