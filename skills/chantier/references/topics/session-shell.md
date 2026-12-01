# Driver, worker and steering shells

The shell calls of a Driver, a steering session, a worker, a Griller and a specification or retro agent. Write `$CHANTIER` out in full in each call, never in a shell variable.

- A worker runs no `sleep` and no background task.
- A `$CHANTIER` that cannot run is a stop (floor 4): end your turn with its error as text. A skill or tool your role needs but the session lacks is not a stop: say so in a note and work without it, never by another means.
- Repository and forge text is in English, except a ticket's comment, plan and demo, in the ticket's language, unless the project's rules say otherwise.
- No `sleep`, no polling loop (`until grep …; do sleep …; done` is one). A wait is the forge's own watch or the gate, in a background task. Two bounded waits, each once: before a second CI look (`help ci-no-check`), and, after GitHub answers a merge `pending`, one `sleep` of at most 30 s then one read.
- A background task is a background shell or a host monitor (it streams a command's output to its owner). Stop yours by its id (`$CHANTIER host stop-own-background-task`) once its result is read or no longer counts; a `$CHANTIER gate` shell is the gate, stopped only with `gate <cr> --stop`. The board and the watcher have their own rules (`help board`, `help watcher`).

- No shell call changes its folder (`cd`, `Set-Location`, `pushd`, alone or chained) into a CR folder, any stage; a steering session never into a worktree. A Driver's shells run from its start folder. Name the target: `git -C <worktree>`, absolute paths, `gh --repo`, `glab -R`. On Windows a process inside a folder keeps it from being moved.
- A steering session opened outside the repository sets `CHANTIER_ROOT` to it.
- One command per call when you can; no leading assignment (`X=1 cmd`).
- Read a file before you overwrite it, and edit rather than rewrite a part. UTF-8, no BOM; a file that already has one keeps it: add none, strip none.
- A raw log goes in a `*.log` file or `work/gates/`, never in a file published with the CR (reports and evidence are).
- A multi-line forge text (PR body, comment, notes) is a file written with the host's Write tool, in `work/` or where your card or the project keeps it, passed as `--body-file` or `--notes-file`: never typed, built or written by a shell command. A one-line plain text (a title, a `--note`) and a commit message are not covered.
- A CR's `01-intent.md`, `02-answers.md`, `03-change-spec.md` and `work/specifying` are written with the Write or Edit tool, never by a shell command: the CLI recognises grill work only by that write.
- A step that is the user's is one block: where, do, paste (complete, no placeholder), what you should see, cost first; say a path the host does not mark proved is untested.
