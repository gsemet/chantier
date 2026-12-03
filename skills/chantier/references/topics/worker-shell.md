# Worker shells

A worker's rare shell cases; the rules of every call are in your card.

- No `sleep`, no polling loop, no background task: run what you wait for in the foreground. A Verifier's probe is a host background task, stopped by its id (`$CHANTIER host stop-own-background-task`) once its result is read or no longer counts; a `$CHANTIER gate` shell is the gate, stopped only with `gate <cr> --stop`.
- A `$CHANTIER` that cannot run is a stop (floor 4): end your turn with its error as text. A skill or tool your role lacks is not a stop: say so in your notes and work without it, never by another means.
- Write `$CHANTIER` out, never in a shell variable; no leading assignment (`X=1 cmd`). No shell call changes its folder (`cd`, `Set-Location`, `pushd`, alone or chained) into a CR folder, any stage. Name the target: `git -C <worktree>`, absolute paths, `gh --repo`, `glab -R`. On Windows a process inside a folder keeps it from being moved.
- Read a file before you overwrite it, and edit rather than rewrite a part. UTF-8, no BOM; a file that has one keeps it: add none, strip none.
- A raw log goes in a `*.log` file or `work/gates/`, never in a file published with the CR (reports and evidence are).
- Repository text is in English, except a ticket's comment, plan and demo, in the ticket's language, unless the project's rules say otherwise.
- A CR's `01-intent.md`, `02-answers.md`, `03-change-spec.md` and `work/specifying` are written with the Write or Edit tool, never by a shell command: the CLI recognises grill work only by that write.
