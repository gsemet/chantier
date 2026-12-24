# Views

Three views of the same work: Chantier Pane, a read-only pane in Claude Code over the planning folder (Claude Code only, for now); Chantier Web ([its own page](chantier-web.md)), a web page; and Chantier Live, a terminal client. The last two are served by the Chantier Board, started by `chantier board`, on this machine, or to any device on the local network when you open it.

## Chantier Pane (Claude Code only, for now)

### What it is

A Claude Code mod (early access): a read-only pane over the planning folder's `STATUS.json` (in a surface,
the projects whose seat or current batch, as its Foreman or Chief of Staff, names this session, else
every project under a line saying no seat names it). It shows the live batches, the backlog (and `3-ready`), and the
merged and trashed CRs. Nothing of it on Copilot, and the pane is not shown in a Remote Control view
([anthropics/claude-code#99217](https://github.com/anthropics/claude-code/issues/99217)). It writes
nothing and runs no process but `git rev-parse` (to find the main checkout from a worktree) and `git remote get-url origin`
(to match a surface). With a `planning:` pointer in the project's `AGENTS.md`, the pane reads the project's folder in the
surface found above or beside the project's checkout, whose `origin` is the pointer's url. Besides the index, the project's
`AGENTS.md` and the seat and batch records, it reads one
file, the git folder's `chantier/board.json`, for Chantier Web's key (the links of the Services section).

### How to open it

`/chantier-pane` shows or hides it. Loading a skill opens nothing; the first-turn welcome names
the command.

### How to read it

At the top, a header line: `5 live · 0 waiting for you · checked 3s ago, every 15 s`: when the pane last checked, and its period. Under it, each batch has a
line (its id, its cost against its budget, `spent unknown` until it is measured and `at least $x` while calls are not priced, a gauge, and how old that cost is: `12 min old`; a paused batch, folded, adds its counters: `15 merged of 18`), its unread asks, its slots and its shape (`Slots 3/3, 0
free · parallel`). Then "Waiting for you" and the batch's CRs by state, each group open: Pending (`queued`), Working, Ready to merge and Merged (all the batch's merged CRs, newest first, so a batch whose CRs have all merged is not empty), with a figures line (CRs per state out of the batch's total, the time since the batch started, the spend, the spend per merged CR: `18 CRs: 15 merged, 1 ready, 2 working; started 3 h 20 min ago; spent $12.40; $0.80 per merged CR`). `chantier status` prints the same figures in the same words (its `figures:` line, read from the same fields), the batch's merged CRs (`merged in this batch (15 of 18):`, one line each with its PR, cost and merge time), and a `board:` and a `watcher:` line taken when it runs: the Board's PID, version and build, and Chantier Web's read-only link only, never the private link or key, since its output goes into transcripts. An index written by an older CLI shows "In progress" instead. The tables have the columns CR, Subject, State, Step, PR and Cost. The Step is what a working CR's Driver is doing (`coder r2`, `gate scenario`, `CI`), or "waits for the user" on a blocked one; Chantier Web also marks the next CR to start.
The state says the state, the step and the round: `working Round 1/3`, `working CI 2/3`,
`🟢 ready to merge Notify 1/3`, `🟤 PR in draft, <what it waits for, or why it is held>`, `🟣 ready locally Notify 1/3`, `🔵 findings ready` (a CR that opens no PR, in its own group: it waits for your `order accept`), `🟡 handover` (you have it: `order handover`; with the time and the order, `requested` until its Driver has paused; once given back it reads `🟠 blocked Returned` and is not in "Waiting for you"), `queued`. Then, folded by default: Backlog (`Backlog (54, 2 ready)`: how many are in `3-ready`), Merged (n of m, all batches), Trashed (n of m) and Services. Services says, as of the CLI's last write of the index (`as of 12 min ago`: the pane cannot tell a live process itself), whether the Chantier Board, the forge reader, the planning sync and this session's watcher run (PID, version, build); its fold label carries the Board's and the watcher's one word, `Services (board running, watcher off)`. When a Board runs, it holds the links of Chantier Web, the private one (reads and acts) and the read-only one, each with its key read from the git folder's `chantier/board.json` (no key readable: the links carry none, and a line says so; no read-only key: no read-only link). The index holds no key. Press a CR for its
sheet and its documents. The pane checks every 15 seconds while open and reads a file again only when it changed. A **Refresh** button at the top of the pane (in every view) checks at once: it reads the files again, even unchanged ones, and looks for the planning folders again (a project added to a surface, a `.agents/changes/` created after opening), and for the projects that name this session again (a seat taken after opening; the 15 s check looks too), keeping the page shown and the folds. It does not refresh the batch's cost or record: that moves when the steering session refreshes the status.

### A batch in pictures

A batch just opened: three CRs working in round 1/3, two queued, no PR yet, no cost.

![Chantier Pane, a batch just opened](board-mod-batch.png)

Three CRs in CI, with PRs #1 to #3 and their costs: $0.57 of $20.

![Chantier Pane, three CRs in CI with their PRs](board-mod-batch-prs-light.png)

"3 waiting for you": two CRs ready to merge, and one unread ask.

![Chantier Pane, three things waiting for you](board-mod-waiting-light.png)

"Merged (2 of 2)" open.

![Chantier Pane, the merged CRs](board-mod-merged-light.png)

The batch done: 0 live, $9.22 of $20, and "Merged (5 of 5)" with each CR's PR and cost.

![Chantier Pane, the batch done](board-mod-batch-done.png)

### Two facts the pictures raise

They are not bugs.

- The header's "waiting for you" counts the unread asks as well as the table's rows: in the
  merged picture, "1 waiting for you" sits beside "Nothing waits for you".
- The batch's cost is priced when the steering session refreshes the status, not live: $0.57 over
  three pictures while the CRs moved on, then $9.22 once the batch was done.

### The guard of a worker's and a CR Driver's writes

The same mod starts an agent whose prompt holds a `writes:` line in its first folder (a worker's:
its worktree; a CR Driver's: its worktree, or the project's root before the worktree exists) and refuses its Write, Edit or NotebookEdit outside the
folders named. It judges the agent's Bash or PowerShell writes the same way when it can see them (a
redirection, `Set-Content`, `sed -i`, `rm`...); what it cannot see, such as an interpreter's inline
code, is covered by the cards, and the steering session reports what changed in the main checkout.

## Chantier Web

Chantier Web is the web page of the Chantier Board, for any device; the Board is started by `chantier board`, and `chantier web` prints the page's link. Every view, how to start the Board, keep it on the machine and stop it are in [Chantier Web](chantier-web.md); the Board's API, which the page and any other client use, is in [the Board's API](server-api.md).

## Chantier Live

`chantier live` is Chantier Live: it watches one to four running Chantier Boards in the terminal, read-only toward them: the
second client of [the Board's API](server-api.md), beside Chantier Web. It never starts a board,
writes nothing but its column widths and messages no agent. Its keys only change what its own
screen shows; the mouse does the same, and a drag of a column's border also saves that width
([below](#the-mouse-and-the-column-widths)).

What it shows, redrawn once a second:

- the header: the folder served, the board's version, the transport (`ws` or `http`), the link's
  state (`live`, or `reconnecting since HH:MM:SS`), the Board's date and time in your local zone
  with its UTC offset (`2026-11-23 12:26:25 UTC+01:00`), and four counts in the board's colours:
  working, ready (to review), held (blocked), done (merged). Every time on the screen is in the
  local zone;
- on the left, two rounded boxes. The column is 42 columns wide by default (a drag changes it); on
  a narrower terminal it shrinks to 28, then the Flow's `Who` and `Project` close up from their
  defaults to 10, so that `Event` keeps 20 columns, and the left column is drawn only where that
  fits. Projects: each
  project watched with its batch and its backlog. Agents: the project's sessions, in this order:
  `Chief of Staff (seat) <title>` (who holds the seat; it says nothing of whether that session
  runs), `Foreman` with its heartbeat (`beat <n> min ago`, followed by `late` in red when it is
  more than 5 minutes past the steering wake, or `heartbeat stopped`) while the batch runs under a
  Foreman, one `Driver <cr> <phase>` per working CR (the phase names the worker the Driver runs),
  and `Stack driver`. A paused batch lists no Foreman and no Driver. QA drivers are not shown; the
  Board's `project` topic does not carry them;
- in the centre, the flow, a table (`Time`, `Project` when several projects are watched, `Who`,
  `Event`): the record's events and the journal's lines of every project watched, newest first (the
  live end is the top); it keeps the last 2000 lines of each board, merged by time. Each line's
  time reads `MM-DD HH:MM:SS` in the local zone (the year is in the header); the key `t` switches
  the column to `Ago`, the time since the event, rounded down: `46 s`, `2 min`, `1 h`, `1 day`,
  `3 days`. The `Ago` column is as wide as the widest time drawn (3 to 8 columns) and
  right-aligned, and the columns it frees go to `Event`. It starts on the date and time at every
  start. `Who` is 15 columns wide and `Project` 20 (22 with several boards, for the board's label),
  and `Event` takes the rest. Where `Event` would get under 20 columns, a right column dragged
  wider than 44 narrows first, down to 44, then the left column shrinks, then `Who` down to 10,
  then `Project` down to 10 (12 with several boards); without the left column, `Project` then
  `Who` take back as much as leaves `Event` its 20, then the right column takes back up to its
  kept width. In the maximized Flow, `Project` then `Who` take back the same way. These widths are
  always counted with the date and time column, so `t` never shows or hides the left column;
- on the right, Ready above Tasks, 44 columns wide by default (a drag changes it);
  - Ready is a table (`PR`, `CR`, `State`, `Age`, `Title`) of the CRs the record says are to
    review or to merge, in the batch's merge order, in a running or a paused batch. The PR is `#<n>`
    (`!<n>` for a GitLab MR); where the terminal knows OSC 8 links, the number opens the PR on a
    click (with mouse tracking on, a Ctrl-click in Windows Terminal; other terminals have their own
    modifier), for an `http(s)` address only. `Age` is the time since the hand-back. The `State` word
    comes from the Board's `prs` topic, with the board's colours: `ready to merge` (green),
    `checks running` (amber), `to review` (grey), `draft` (brown), `conflicting`, `checks
    failing` and `closed` (red), `merged, not recorded` (green), and `not read` (grey) when the
    forge has no row for that PR yet. The words are this screen's own, not the web PRs page's tags.
    The box reads `no batch`, `no PR ready`, or `no PR matches <text>` when it is empty; a forge
    error shows in its title (`Ready  forge: <error>`);
  - Tasks is a table (`State`, `Task`): the working CRs with their round and their lease's time
    left (from the Board's clock, so a machine with a wrong clock shows the right time), then the
    blocked ones with their reason and the handed-over ones. The CRs to review are in Ready.

`live` calls neither `gh` nor `glab`: Ready comes from the Board's `prs` topic, which the Board
reads on the forge (with its user's own `gh` or `glab`) at most once every 10 s per project and
batch while `live` watches, for a project that has a batch in `4-batch/` only. That same Board
read may append one "merged, not recorded" line (`merged@1`) to the project's
`forge-journal.jsonl` when it finds a merge the record does not hold: it is the Board's write,
the one it makes for the web PRs page, never `live`'s.

With several boards the boards are labelled `a` to `d`, in the order of their `--url`: the header
has one line per board (`<label>  <address>  <folder>  v<version>  <transport> <link state>`), the
counts are summed, a project is named `<label>/<project>` and a task's CR reads `<label> <CR>`.

How to start it:

- `chantier live`: the board recorded as running for this surface or project, on the loopback
  address. With none: `live: no board runs for this surface: start one with chantier board, or
  pass --url <link>` (exit 4).
- `chantier live --url <link>`: a board on another machine, from the link it printed (with its
  `?k=` key); the environment's proxies apply. `--url` is repeatable: one to four boards, one key
  and one connection each. A fifth, or the same board twice, is refused at start (two spellings of
  one host, `localhost` and `127.0.0.1`, are not detected). The recorded board joins others only
  by its own link.
- `--only <project>` (repeatable) watches those projects only; without it, every project, the
  first 15 of each board. `--transport auto|ws|http`: the WebSocket first, else the HTTP
  long-poll, or one only. Both apply to every board. A lost link is tried again every 5 s while
  the other boards go on; a refused key on any board exits 4 with the Board's sentence and that
  board's address (never its key).
- `--once` prints the screen once as plain text (no colour, no link, no control code) and exits,
  once every board has answered: for a script, a test or a bug report. It reads no key and
  always prints the clock form of the Flow's time. It reads no `live.json`, writes nothing and
  draws the default widths. When the forge has not answered the `prs`
  subscription within 10 s, it prints anyway and the Ready rows read `not read`; any other
  missing first answer exits 4. Without it, a stdout that is not a terminal is
  refused. `q` or Ctrl-C leaves the screen.

One panel is active: Projects, Agents, Flow, Ready or Tasks. Its title starts with `▸` (readable
without colour, also in `--once`). The Flow is active at the start.

Keys:

| Key | Effect |
|---|---|
| Tab / Shift-Tab | the next / previous panel drawn, wrapping (without the left column: Flow, Ready, Tasks) |
| Up / Down | the active panel one line up / down (the Flow: one line newer / older) |
| PgUp / PgDn | the active panel one page up / down (its own page) |
| Home | the first line of the active panel (the Flow: the newest, follows live again) |
| End | the last line of the active panel (the Flow: the oldest kept line of the merged Flow) |
| `m` | maximize the active panel over the whole body (the header and the footer stay); `m` again restores the layout |
| `t` | the Flow's time: date and time / time since the event |
| `/` | type a filter: characters add, Backspace removes, Enter applies (empty clears), Esc cancels |
| `?` | show the keys over the screen; any key closes them |
| Esc | clear the filter; leave the help |
| `q`, Ctrl-C | quit, exit 0 |
| Drag a border | with mouse tracking on: resize the left or the right column (kept for the next start) |
| Wheel | with mouse tracking on: the active panel one line up / down |
| Shift-drag | with mouse tracking on: select text (Ctrl-click opens a PR link in Ready) |

- The scroll keys move the active panel only; each panel keeps its own place when another one
  becomes active. Projects, Agents, Ready and Tasks scroll by line, from their first line to their
  last full page, and a box whose content fits does not move. The Flow scrolled away from its
  top does not move when lines arrive and its title reads `Flow  paused, <n> new`, until Home, or
  Up or PgUp reaching the newest line, follows live again. A new filter takes every box back to
  its start.
- Tab does nothing while a filter is typed. When a resize hides the active panel, the Flow is
  active. While a panel is maximized, Tab shows the next panel maximized; `?` opens the help over
  it and any key returns to it; Esc does not restore the layout. `--once` prints the normal
  layout.
- The filter is one text, matched without case against a Flow line's board label, project, CR,
  who and text, a task's board label, project, CR, title and phase, and a Ready row's board
  label, project, CR, title and PR number. It narrows the Flow, Ready and the Tasks, not the left
  column nor the counts, and the footer says `filter: <text>`. It is
  local: nothing more is asked of the Board (`--only` watches fewer projects).
- With no keyboard (the input is not a terminal), there are no keys and the footer reads
  `Ctrl-C to quit`; the screen runs as before.
- The terminal is given back, mouse tracking off, on every way out (`q`, Ctrl-C, a refused key,
  an error, SIGTERM on POSIX) but a killed process (SIGKILL, a closed terminal window), which
  cannot.

One `--once` capture, on a running batch of a scratch project with a working CR, two CRs to
review (one ready to merge, one with its checks running) and a held one (140 columns, the zone
Europe/Paris):

```text
chantier live  /work/demo  v0.15.1  ws  live  2026-11-23 12:26:25 UTC+01:00
working 1  ready 2  held 1  done 0
╭─ Projects ────────────────────────────╮╭─ ▸ Flow ────────────────────────────────────────────╮╭─ Ready ──────────────────────────────────╮
│ demo  batch-01 running batch          ││ Time           Who             Event                ││ PR  CR     State          Age Title      │
│   inbox 0 backlog 2                   ││ 11-23 12:14:00 foreman         handback CR-102      ││ #13 CR-103 ready to merge 35m Add the a… │
╰───────────────────────────────────────╯│ 11-23 11:51:00 foreman         handback CR-103      ││ #12 CR-102 checks running 12m Fix the l… │
╭─ Agents ──────────────────────────────╮│ 11-23 10:02:31 foreman         take CR-101          │╰──────────────────────────────────────────╯
│ Chief of Staff (seat)  Demo, the Chi… ││ 11-22 18:40:12 chief-of-staff  open                 │╭─ Tasks ──────────────────────────────────╮
│ Foreman  beat 3 min ago               ││                                                     ││ State   Task                             │
│ Driver CR-101 coder r1                ││                                                     ││ working CR-101  Export the report as CSV │
│                                       ││                                                     ││         lease 08:55  round 1/3  coder r1 │
│                                       ││                                                     ││ blocked CR-104  Rename the config key    │
╰───────────────────────────────────────╯╰─────────────────────────────────────────────────────╯╰──────────────────────────────────────────╯
Ctrl-C to quit
```

### The mouse and the column widths

- `live` turns mouse tracking on just after the first screen is drawn, when the terminal handles
  it; the keys typed meanwhile are kept. On POSIX the terminal is asked, each question waiting at
  most 1 second, and one that does not answer in time gets no mouse; on Windows, where the terminal
  does not answer, the console's own mouse input is used. Apple Terminal gets no mouse.
- Two borders drag, on any row of the body: the one between the left column and the Flow sizes the
  left column (at least 20 columns), the one between the Flow and Ready and Tasks sizes the right
  column (at least 30). Either of the two panel borders drawn there takes the drag. A drag also
  stops where the Flow would get under its narrowest (`Who` and `Project` at 10, `Event` at 20);
  on a terminal already narrower than that, a drag can only narrow its column. No drag starts
  while the help is open or a panel is maximized. Any key pressed during a drag drops it, nothing
  saved: a terminal that never delivers the release does not leave the widths frozen.
- The wheel scrolls the active panel one line up or down; it does nothing while the help is open or
  a filter is typed.
- While tracking is on, the footer ends with `drag a border: resize  Shift-drag: select
  Ctrl-click: open a PR` (these words are cut first on a narrow footer) and `?` lists the same.
  The terminal's own selection then needs Shift, and in Windows Terminal a link opens on a
  Ctrl-click.
- The two widths are kept in `live.json`, as `{"left": 42, "right": 44}`, in chantier's user
  configuration folder: `$CHANTIER_CONFIG_HOME`, else `%APPDATA%\chantier` on Windows,
  `~/Library/Application Support/chantier` on macOS (unless an absolute `XDG_CONFIG_HOME` is set),
  else `$XDG_CONFIG_HOME/chantier` or `~/.config/chantier`. It is written only on a drag's
  release, when the dragged column's width changed: the dragged column's width as drawn, and the
  other one's kept width. Delete it to get the defaults back.
- `live` reads it at start, before it connects. A file that cannot be read, is not a JSON object,
  or holds an unknown key, a value that is not an integer, a `left` under 20 or a `right` under 30,
  refuses the start (exit 2): `live: <path>: <fault>: fix or delete it`. A write that fails ends
  `live` with one line naming the file and the error (exit 2).
- A terminal too narrow for the kept widths draws them narrower, without changing the file; it
  never narrows a left column kept at 28 or less, nor a right column kept at 44 or less.
- On a terminal without mouse reporting there are no drags, no wheel keys and no mouse words;
  the kept widths still apply.
