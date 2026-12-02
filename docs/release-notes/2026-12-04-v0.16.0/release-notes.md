<h1 align="center">chantier 0.16.0</h1>

<p align="center"><b>A breaking release: new cards and help, leaner agents, T3 Code, a resizable live view</b></p>

<p align="center"><sub>157 changes since 0.15.1 · Claude Code, GitHub Copilot and T3 Code · MIT</sub></p>

<p align="center">
<a href="https://github.com/gsemet/chantier#install">Install</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.16.0/docs/tutorial-claude-code.md">Tutorial</a> ·
<a href="https://github.com/gsemet/chantier/blob/v0.16.0/docs/use-cases.md">Use cases</a> ·
<a href="https://github.com/gsemet/chantier/compare/v0.15.1...v0.16.0">Full changes</a>
</p>

---

This release is made on the maintainer's word without a counting eval run. Three runs on T3 Code, in stack mode, were made and each failed its audit; the last one merged its five changes and its judge passed all of them, and its audit passed 396 of 398 checks.

## 🧹 New role cards and `chantier help`

Each role starts from one short card that `chantier brief` writes with the role's facts. A rare case prints with `chantier help <topic>`, and `chantier --help` groups the commands.

<img src="help-groups.png" alt="chantier --help: the commands of the session group, each with its summary, and the start of the backlog group">

## 🪶 Less for each agent to read and to do

An agent now gets its brief unchanged from whoever starts it. Help topics are shorter and several print in one call, `gate`, `push` and `ship` record their own phase, each role has its own effort setting (Drivers start at medium), and on T3 Code workers start as native subagents.

## 🧰 chantier runs on T3 Code

T3 Code is a third host, with its own rows to start Drivers, to wait inside a turn and to keep the watcher running. `chantier cost` prices a batch from its T3 Code threads.

## 🖥 Resize `chantier live` with the mouse

Drag a border between the three columns and the widths are kept. The tables are wider, times are local, and new Agents and Ready boxes list the sessions and the pull requests to merge.

<img src="live-columns.png" alt="chantier live: the Flow, Ready and Tasks boxes in wider columns">

It reads the surface server and writes only the column widths.

<img src="surface-server.png" alt="The surface server: the board, chantier live and the API clients on its left, the watchers and the forge on its right, the planning folder below">

Known issue: the Foreman may skip reading the project's rules (`chantier rules`); one of the three eval runs saw it.
Known issue: batches steered directly, without a Foreman, are not proved on T3 Code, and the paths `chantier host` marks untested were never tried for real.
Removed: the previous role cards, the startup core and the startup manifest; the new cards replace them.
Removed: the web board's Kanban page; its Inbox view is now Notifications.
Changed: on macOS the configuration folder moves to `~/Library/Application Support/chantier` unless `XDG_CONFIG_HOME` is set, so run `chantier login` again.
Changed: with the mouse on, a plain drag in `chantier live` no longer selects text.
Changed: `order grant budget=` sets that release's own amount, and a release that already acted can no longer be dropped to the trash.
Changed: twelve commands have a grouped spelling (`board live`, `triage --abandon`, `order park`, `msg --read`); every old name still runs.
Changed: Drivers are compacted by the host at `context.autocompact` (300,000) and hand back only past `context.maximum` (400,000); both are settings.
Changed: loading the chantier skill no longer opens the CR board pane; open it with `/chantier-board`.
Changed: `ship` refuses a branch whose own commits hold a merge commit.
Changed: `handback ready` refuses a hand-back that lacks the draft or the known gaps its pull request calls for.
Changed: `close` refuses a batch whose final cost it cannot price; `close --unpriced` closes it on your word.
Changed: `pause`, and clearing the stack's agent once every request has ended, now remove the merged requests' worktrees and branches.
Changed: on T3 Code the steering session wakes every 30 minutes, not every 15.
Changed: an agent's script written in the session's scratchpad is refused; it belongs in the change's folder.

## 🚪 Take any change out of a batch

On your word a change request, a release or a fix leaves a batch for ready, the backlog or the trash. A batch holds several releases, one at a time. The requests above a dropped one read "do not merge" until their head is clean.

## 🛠 Smaller changes

- **One command pushes a change's branch.** `chantier push` publishes a request's own branch with its lease held, and agents rebase and never merge.
- **Refusals name the next command.** Near-miss spellings of `--lease`, `--epoch`, `phase` and paths are accepted.
- **The steering session has more tools.** `next`, `judge`, `conflicts`, `msg` and `inbox`, `retro draft`, `status --since` and `host`.
- **One launcher runs the CLI.** It picks the plugin or the development mode itself.
- **The batch graph is one column.** It sits in three state bands, and the board scrolls and fits a phone.
- **The pane and `status` show the batch.** Figures, merged requests, services, and the project and plan paths.
- **The Configuration page edits fallback models.** `/chantier:configure` does it in a chat, and a limit switches a role to the next model.
- **One board per surface.** It takes the next free port from 8765, and `serve --restart` replaces it on this build.
- **The Foreman has its own watcher.** `watch --stream` keeps running, and the hub wakes the session when a pull request turns conflicting.
- **A stack keeps itself up to date.** It names the restack it owes, is rebuilt as requests turn ready, and the watcher says when it is overdue.
- **The Dashboard covers All projects,** and the All-projects home lists open pull requests and recent activity.
- **A Griller's brief states its session title** and its start steps.
- **The local long gate follows the batch's shape.** Each covered pull request of a parallel or series batch passes it; only a stack's top does.
- **The record shows more.** `status` prints each handed-back request, the batch state, a missing verdict and how far the main checkout lags, and the writer journals each request a pull brings in.
- **A release's waits can be edited** with `order after` until the release has acted.

<details><summary><b>🐞 All fixes</b></summary>

- **Hub and board.** Fixed: a merge no longer goes missing between the forge and the steering session, a failure is named in the hub's state, and on Windows the board outlives its watcher's expiry.
- **Writer.** Fixed: a failing surface writer is reported as blocked, with since when and the last error, instead of "synced", and an unmerged file is never committed.
- **Planning folder.** Fixed: a link out of a request's folder no longer stops `chantier serve`, and done requests lose their links.
- **Web board.** Fixed: it keeps its scroll position and fits a phone's height.
- **Stacks and orders.** Fixed: `take stack` is said each time a stack is due, also after a partial merge; a repeated `order merged` records nothing; and a release that does not wait for a held request says so, with the command that fixes it.
- **Foreman and watcher.** Fixed: a batch steered directly no longer runs a Foreman's watcher, the seat's told mark is taken outside the lifecycle lock, and the watcher's line fits its session and names the seat first.
- **Cost and close.** Fixed: one transcript is priced once, a T3 Code batch is priced, and `close` can pass a transcript that cannot be read, on your word.
- **Agents and briefs.** Fixed: `help` needs no detectable host, worker agents accept the brief's Read line, the retro critic gets the retro's points, each worker's effort is printed for its Driver, and a ready hand-back missing its text is refused at the first try.
- **Builds.** Fixed: a plugin build of a checkout runs the code the checkout holds.
- **Cards, evals and tests.** Fixed: stale pointers and byte figures in the cards, the cards' first readings, one rule for scripts in the scratchpad, the eval harnesses' reading of wrapped commands and of the CLI's own cleanup, and scenario checks of the live view, the cards and the direct and T3 Code units.

</details>

<details><summary><b>🛠 For contributors</b></summary>

- **Not exercised by an eval.** Three runs were made and none counts toward a release. Each change below is one that no run brought to the test:
  - roles, effort and help: record the phase, hold the lease and carry a note in commands a Driver already runs; print each worker's effort for its Driver and check it in the cost scorecard; keep the effort wording within the byte figures; set each role's effort in the configuration; cut what agents read in help text and round trips; print a help topic whole and name it in refusals; help needs no detectable host; group `chantier --help` and list each role's commands; name the host rows in briefs instead of printing them; role data in `roles.yaml` with its check; accept near-miss argument forms; a Griller's brief states its title and start steps (proved by the scripted scenario);
  - steering: give the retro critic numbered points; `retro draft`; `conflicts`; `judge`; `msg` and `inbox`; `next` and its lines; `status --since` and the watcher's state line; checks tolerate the watcher's state line and `order done`'s next line; print the ready line and the batch state; order after add and remove, with refs by slug or path; `host` and host capabilities as data (proved by the scripted scenario);
  - stacks, orders and leaving a batch: keep a stack up to date as requests turn ready; say `take stack` each time it is due; name a missing verdict at a ready head and cut once per head after a conflict; say that a running release does not wait for a held request; edit what a release waits for; a repeated `order merged` records nothing; let any request leave a batch and hold several releases; mark the requests above one that leaves; refuse a ready hand-back without its draft or gaps text; state how far the main checkout lags (proved by the scripted scenario);
  - watcher, hub, writer and server: tell a stack left overdue; wake the steering session on a conflicting pull request; print a watcher line that fits its session; stream several events from one watcher; give the Foreman its own watcher, and none to a batch steered directly; take the told mark outside the lifecycle lock; name a missed merge; one server per surface; start on the next free port; restart the board on this build; start the board with no live parent on Windows; never commit an unmerged file; report a blocked writer; journal what a pull brings in; skip links out of the planning folder (proved by the scripted scenario);
  - board, pane and live view: make the web board usable on a phone; draw the batch graph as one column; the Dashboard on All projects; drop Kanban, History and the old home; show and edit fallback models; set models and fallbacks in a chat; switch to the user's fallback list on a limit; open the pane on `/chantier-board` only; show the batch's figures, requests, links, services and paths; live's tables, panels, mouse resizing, kept widths and default columns (proved by the scripted scenario);
  - T3 Code and cost: wait inside the turn; stream the watcher through Monitor; resolve the Driver's row; keep the session out of the scenario's world; keep the Claude Code watcher wording; price one transcript once; close a batch with unmeasured cost; let a yes close past an unreadable transcript (proved by the scripted scenario);
  - launcher, builds and release: one launcher; a checkout build runs the checkout's code; the claims table staged with the notes; release notes kind first (proved by the scripted scenario);
  - eval kit and tests: read a command run through a shell function; read a T3 Code run, a stack merge and the cleanup in the audit; accept the CLI's own cleanup; the direct unit holds its Driver's agent; read a card with its pieces; read the live view's State column first (proved by the scripted scenario);
  - with no check of their own: the cost scorecard of a run; audit and price a T3 Code run with no rebuild; eval campaigns from T3 Code; the situation quiz; the transcript measure; the write guard's pass of the scratchpad; the surface found from the planning pointer; three stale pointers; the first readings of the cards; the Chief of Staff, Foreman and Driver cards cut by moment; the local long gate by batch shape.
- The release's claims file is `evals/results/claims-v0.16.0.md`: one row per change, its rail and its result.
- `just release` stages the claims table with the release notes and refuses a release without it.
- Roles are data in `skills/chantier/roles.yaml`, and `just roles` checks the hand-written agent files against it.
- `just behaviour` measures what roles read and do from your local transcripts, `just quiz` runs a situation quiz of a role's boot, and `just cost-scorecard` prices a run.

</details>
