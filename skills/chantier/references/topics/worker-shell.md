# Worker shells

A worker's rare shell cases; the rules of every call are in your card.

- No `sleep`, no polling loop, no background task: run what you wait for in the foreground (one exception: below). A Verifier's probe is a host background task, stopped by its id (`$CHANTIER host stop-own-background-task`) once its result is read or no longer counts; a `$CHANTIER gate` shell is the gate, stopped only with `gate <cr> --stop`.
- A `$CHANTIER` that cannot run: end your turn with its error as text. A skill or tool your role lacks is not a stop: say so in your notes and work without it, never by another means.
- `Set-Location` and `pushd` count as `cd`, alone or chained, at any stage. Name a forge's target: `gh --repo`, `glab -R`. On Windows a process inside a folder keeps it from being moved.
- Read a file before you overwrite it, and edit rather than rewrite a part. UTF-8, no BOM; a file that has one keeps it: add none, strip none.
- A raw log goes in a `*.log` file or `work/gates/`, never in a file published with the CR (reports and evidence are).
- Repository text is in English, except a ticket's comment, plan and demo, in the ticket's language, unless the project's rules say otherwise.

## The exception: a command over 4 minutes

- For the Coder, Verifier, Inspector, Debugger and Conflict resolver, on a command that may last more than 4 minutes (tests, a long check, a forge watch: `gh pr checks --watch`, `gh run watch`): a wait in slices keeps the prompt cache warm.
- Not for the other roles that read this page (Demo driver, Investigator, specification writer, critics, reviewers), nor a project's added review step. Never `$CHANTIER gate`: run and wait for it as before, however long.
- On Claude Code and T3 Code. On Copilot, where this was never tried, there is no exception.

1. Start it once, in a host background shell, with that shell's time limit above what the command may take, 2 hours at most.
2. Its output goes to a file of its own, new for each run (no earlier run's name), in your CR folder's `work/gates/`. Name it `.txt`, never `.log`: a `.log` there is read as a gate's log.
3. The same shell then writes the command's exit code as the last line, `wait-end exit=<code>`. `<command>` is one command, with no pipe, `&&` or `;`, so the code is its own.
4. Wait in foreground calls of 4 minutes at most each, one wait call per response, never two (they run back to back, and the cache expires), the call's time limit set above the wait. A call returns once the end line is there: no shorter waits. The total wait has no limit.
5. No end line: still running. Wait again; never start it again. A foreground command that the host moved to the background at its time limit is still running too: no second copy.
6. A command that hangs: wait until the background shell's time limit. A shell that has ended, or passed its limit, with no end line gives no result: say so, never a pass.
7. Never end your turn while it runs, whatever `$CHANTIER host end-turn-background` says: in a trial on Claude Code, the subagent's final reply killed the task and no notice followed.

`<file>` is the output file's full path. Start and wait in the same shell (`powershell.exe -NoProfile` writes UTF-16LE, which `grep` does not read). The start (background), then the wait (foreground), in Git Bash:

```sh
L="<file>"; mkdir -p "${L%/*}"; <command> > "$L" 2>&1; printf '\nwait-end exit=%s\n' "$?" >> "$L"
```

```sh
L="<file>"; end=$((SECONDS+210)); until grep -q '^wait-end exit=' "$L" 2>/dev/null || [ $SECONDS -ge $end ]; do sleep 10; done; tail -n 20 "$L"
```

The same two in Windows PowerShell 5.1:

```powershell
$L = "<file>"; New-Item -ItemType Directory -Force (Split-Path $L) | Out-Null; <command> *> $L; "`nwait-end exit=$LASTEXITCODE" >> $L
```

```powershell
$L = "<file>"; $end = (Get-Date).AddSeconds(210); while (-not (Select-String -Quiet -ErrorAction SilentlyContinue '^wait-end exit=' $L) -and (Get-Date) -lt $end) { Start-Sleep 10 }; Get-Content $L -Tail 20
```

Only the end line tells the result, not the host's notice on the shell. The card's `Gate:` line then holds the command itself, not the shell around it: `pass` on exit code 0 only (an empty code, PowerShell's for no program run, is no pass), else `fail:` and the first failing line, read from the file.
