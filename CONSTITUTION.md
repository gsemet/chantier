# CONSTITUTION.md

This file holds the scope of chantier's CLI and the exceptions it names: what each command, the
Chantier Board, the forge reader, the watchers and the planning sync read, write or run. It also
holds the no-setup rule (the configuration, the files written, the network, the tool to install) and
how the CLI's Python package is built and run. It is part of the project's rules, with the same rank
as `AGENTS.md`, which sends here. It is read by section: before you change what a command, the
Chantier Board, a watcher or the planning sync reads, writes or runs, read its section. Read "No
setup, the files written and the network" before you add or change a configuration, a written file,
a use of the network or a tool to install, and "The package and how it runs" before you run chantier
another way or change its package. A new exception is written here, not in `AGENTS.md`.

## Index

- The scope of the CLI and how a tool is added
- No setup, the files written and the network
- The package and how it runs
- The end of a batch's last CR
- The Chantier Board
- The Chantier Board's exceptions
  - First and second exceptions: a batch's PRs, and the merges it sees
  - Third exception: a configuration save
  - Fourth exception: the board's Griller
  - Fifth exception: a client's command
- The cost of a Driver on another machine
- The forge reader
- The watchers
- The planning sync (the Chantier Board's planning sync)
- The commands
  - `push`
  - `lease`
  - `interests` and `journal add`
  - `msg` and `inbox`
  - `login` and `logout`
  - `web`
  - `wait`
  - `access`
  - `conflicts`
  - `next`
  - `environments`
  - `brief`
  - `open`, `preflight`, `brief`: a declared planning surface
  - `take`, `round`, `handoff`, `brief`: the PR template
  - `models`
  - `host`
  - `issues`
  - `help`
  - `judge`
  - `retro draft`
  - `live`
  - `init`
  - `migrate`
- The forge calls of the batch's commands
- The git exceptions

## The scope of the CLI and how a tool is added

The CLI's scope: the CR lifecycle, the batch's frame (limits, record, STATUS files), the means to
synchronise, and a few tools (among them `validate`, a read-only check of a planning folder that a
surface would otherwise keep in its own drifting script). The agents do the work, git and the forge
included, but for the forge calls named below; a new CLI tool comes from measured token-costly
behaviour, never from speculation. Named exceptions.

The Chief of Staff's two commands, `surface read` and `watch --surface`, read every project of a
planning surface at once, the one place a command reads more than the project it is run for (and the
Board's All projects): they ignore `--project`, run from the surface's root, a folder of it or a
checkout of it, read the recorded files and what the Board serves, write nothing in any project,
and run no git write and no forge call (built on the owner's answers 2026-12-27 to 2026-12-29, with
no measured cost: the user follows several projects, one batch each, and asks each session in turn).

## No setup, the files written and the network

The plugin must work with no setup (a runnable long gate needs its `long_gate.commands` entry in the
code repository's root `chantier.yaml`): the user's `AGENTS.md`, and optional `chantier.yaml` (or
`chantier.yml`) files, at the project's root and, with an external planning surface, at the
surface's root and in the project's folder there, are the only configuration, above the plugin's
shipped `config/chantier.defaults.yml`; the user's profiles (`chantier login`, see "`login` and
`logout`"), only say where a project's commands run (with none, chantier runs on the shipped
defaults; `uv` is the only tool to install, and the CLI needs no network once uv's cache holds its
packages, except the Board's read of a batch's PRs, the forge reader, the Chantier Board's planning
sync, whose fetch and push need it, the board's Griller run (the host CLI's calls to its model), and
the forge calls of `ship`, `take`, `round`, `handoff`, `forge-stack` and `issues on`, made with the
user's own `gh` or `glab` (see "The forge calls of the batch's commands"), `chantier push`'s push to
the remote, `init`'s `git ls-remote` and forge tool login status in a planning surface, the Board's
fetch of the branch of a CR whose Driver runs on another machine (see "The git exceptions"), and a
command run through a profile (`chantier login`), which reaches the profile's Board), and on a batch
recorded on T3 Code the commands that price its spend (`cost`, `close`, and
`status --refresh`, `pause` and the board's live figure with them) read T3 Code's store, read-only
(its SQLite file in T3 Code's user data folder, `$CHANTIER_T3CODE_DATA` else `~/.t3/userdata`), for
the Claude transcript of each of the batch's threads, and write nothing there (the user's answer
budget-Q1, 2026-12-01; `issues budget` and `issues --spend` read it too, with or without a batch,
for the issue Griller's threads, and also read, read-only, those sessions' Claude Code transcripts
and Copilot's session data; on the machine of a Driver that runs elsewhere, its client's `round`,
`gate` (at its end), `ship`, `handback`, `note`, `phase` and `brief` read that machine's store and
its Driver's transcripts, read-only, and send the Board figures, see "The cost of a Driver on
another machine"), and chantier writes only in the planning folder (`.agents/changes/`, or
the project's folder of an external planning surface; `migrate --yes` also deletes the
`.agents/changes/` of that project's clone, once all of it is in the project's folder), as plain
JSON and Markdown (among them the
project's `issues.json`, written by `issues on|off`, its `issues` entries by `issues assign`,
`claim`, `release`, `budget` (its `warned`) and `budget --raise` (the Site Manager's, or the issue
Griller's on the user's yes) and `sync --posted`, and its `read_at` by the forge reader, never
published, every one of these writes under `chantier/issues.lock` in the git folder; and a CR's
`work/issue-state.md`, written by `issues sync`), and, through the launcher's `--sync` in the dev
mode, uv's sync of chantier's own checkout's `.venv`, and the project's `chantier.yaml` in an
external planning surface's project folder, from the board's Configuration page and from `chantier
models set`, and, there too, the `project.md`, `checkout.yml` and `chantier.yaml` that `init`
creates, and the planning surface's root `chantier.yaml`, which the board's Configuration page
writes for its `surface` key (`surface.slots`, the limit on the Drivers across the surface,
and `surface.reservation`, how long a freed slot waits for its project) and its `environments` key
(the machines that run Drivers, see "`environments`") alone, and `chantier models set
--surface` for one role's list, with the same reading, checks and writing as the project's file,
and, after the user's yes, a `/chantier:configure` session for all the surface's projects (an
agent's file edit, not the CLI's), and which the surface's planning sync publishes, being a
published path, and, with no external planning surface, the code repository's root `chantier.yaml`,
from `chantier models set`, which chantier neither commits nor pushes (through a profile, the same
file on the Board's machine), and a `/chantier:configure` session's own edit of the project's
`chantier.yaml`, after the user's yes (an agent's file edit, not the CLI's), and a CR's cleaned
archive in its PR when the project asks for it, and fast-forwards a clean main checkout after a
merge it records, and `chantier push` updates a CR's recorded branch on the remote (and the
worktree's tracking ref), the Chantier Board keeps its two keys, and the user's profiles (`chantier
login`, `logout`), in `chantier/profiles.json` (mode 0600; after `login --environment`, with that
machine's name, clone and worktrees folder), and `live` keeps the two column widths
the user dragged in `chantier/live.json` (the user's default mode, written by `live` only), two
files outside any project, in the user's config folder (`$CHANTIER_CONFIG_HOME`, else
`platformdirs`' user configuration folder: `%APPDATA%` on Windows, `~/Library/Application Support`
on macOS unless an absolute `$XDG_CONFIG_HOME` is set, `$XDG_CONFIG_HOME` or `~/.config` elsewhere);
a profile applies only to the projects it was logged in for, and to none served by another surface
on this machine, the host CLI that the board's Griller runs keeps its own session files, as for any
session of the user, and while it serves its PID, address and version, and the forge reader's PID,
version and last reads, in the repository's git folder (`chantier/board.json`, with its write lock
`chantier/board.json.lock`; the forge reader's lock is `chantier/board-forge.lock`), and the role
briefs `brief` writes (`chantier/briefs/<project>/<batch>/<unit>-<role>.md`), overwritten at each
run, never published, and the Chantier Board's planning sync commits, rebases and pushes the
planning surface's published paths (`projects/` and the root `chantier.yaml`, never the surface's
other files), rebases and pushes with them the local commits of the surface's branch made by hand,
and keeps `chantier/board-sync.lock` and `chantier/board-sync.wake` in the git folder,
`issues.json`'s lock `chantier/issues.lock` there too, the live surface-slot reservations
(`chantier/surface-slots.json`, never published, and its lock `chantier/surface-slots.lock` beside
it, in the git folder, taken too when environments are described), each watcher's lock too (`chantier/watch-<project>/<session>.lock`: one per
project and session that ran a watcher, held while it runs, empty, never removed; a seatless watcher
also holds `<session>.noseat` beside it, the same way), the surface watch's lock and what it has
told (`chantier/surface-watch/<session>.lock`, held while it runs, `<session>.json`, the keys of
the events it told, per project, and `<session>.await.json`, the batch a relayed go is to open; all
in the git folder of the surface, never published, never removed), and removes the merged and done CRs'
worktrees and branches at a batch's end (see "The end of a batch's last CR"), and, on the user's
yes, the Site Manager adds to `~/.claude/settings.json` the allow rules preflight's P10 named and
those `issues on` names, and replaces, in `~/.claude/settings.json`, `.claude/settings.json` and
`.claude/settings.local.json`, a rule of the user's that names, in
the old form, `chantier serve`, `chantier webui`, `chantier board serve` or `chantier board webui`
with the replacement P10 names, and nothing else there.

With a Driver on another machine (see "Fifth exception: a client's command"), the Board keeps the
machines that logged in under a name, and when each of them and each CR there was last heard, in
`chantier/environments.json` in its git folder, under `chantier/environments.lock` (never published,
it holds no key), in the batch's local record (`batch.json`) the last figures each Driver's thread
there sent (see "The cost of a Driver on another machine"), and saves in the CR's folder the files
that machine sends. On the Driver's machine,
chantier writes the CR's files folder (`<worktrees folder>/<batch>-<CR>-files/`, outside the clone,
the gate logs in its `work/gates/`) and, in the clone's git folder, the CR's brief
(`chantier/briefs/`), what it received (`chantier/elsewhere/<CR>.json`), the long gate's slots and
queue (`chantier/elsewhere/.long-gate*`) and the gate results the Board does not have yet
(`chantier/elsewhere/results/<CR>/<run id>.json`, removed once recorded).

## The package and how it runs

The CLI is one Python package declared in the root `pyproject.toml`, its dependencies listed there
once and locked in `uv.lock`. One method runs it, `uvx --from <source> chantier`: as a plugin, from
the plugin's own folder; in chantier's own checkout (a `.git` at the plugin root), when the
session's project is chantier (the dev mode), `uv sync --locked --project` at the moments the cards
name (a session's start, a batch's start, after a merge that changes `uv.lock`, before an eval's
launch); it checks first, and a sync that chantier's own processes block names them and waits, never
stopping or killing one but the session's own board and watcher on the user's yes (the cards), then
`uv run --no-sync --project` runs the local code, live; the plugin ships one launcher,
`skills/chantier/scripts/chantier.py`, run as `uv run --script "<plugin
root>/skills/chantier/scripts/chantier.py" …` from uv's own environment, never the checkout's
`.venv`, which picks the mode by this rule and runs the CLI by this one method, adding `--skill` in
the plugin mode, and, with `--sync` in the dev mode only, runs the checked sync (the check, the
holders named read-only, the sync when there are none, else `sync pending: held by …`); it stops no
process, installs nothing, has no dependency of its own and runs no `uv sync` but under `--sync`
(built on study-fable-v2's measure and the user's answers simplify-cards-Q18 and Q22); the skills
run it at a session's start, `--sync` in the steering session's only and then `--print`, and
`$CHANTIER` is the line it prints (`--project` may stand before or after either flag); chantier's
own sessions never run `uvx --from <checkout>`, with one exception: the build check before an eval's
launch ([evals/README.md](evals/README.md)), which runs no chantier command, only `python` in the served
build; other projects run the plugin mode, `uvx --from <plugin root>`, even from chantier's
checkout.

Another project runs chantier from its checkout in plugin mode, a build that points at the
checkout's source, so each new process runs the code the checkout holds, with no version bump; uv
builds again only when `pyproject.toml` changes. A process already running (a board, its planning
sync, the forge reader, a watcher) keeps the modules it has loaded until it is replaced (for the
board, `board --restart` on the user's yes), and anything it loads or serves later (a module, a
card, a web client file) comes from the checkout as it then stands, with no notice at equal
versions. While a chantier dev session holds its seat (its `seat.json` names a `build`, its
watcher's lock is held), watchers of another build (a plugin copy, another checkout) start no board,
and a board of another build is replaced by `board --restart` on the user's yes; a plugin-mode
session of the same checkout is the same build. The dev session is still told, on `status`, the
watcher's start line and `board`, when the board runs another build than its checkout's
(`board.json` records each entry's `source`).

A dependency ships wheels for Linux, macOS and Windows and replaces hand-written code. The CLI stays
portable (POSIX and Windows, UTF-8 everywhere).

## The end of a batch's last CR

The end of a batch's last CR (`order merged`, `order accept`, `handback released`, `cancel`, `order
drop`, `order abandon`, and, once every CR of the batch has ended, `pause` and `agents set stack -`,
the second of which cleans and does not pause) removes the batch's merged and done CRs' worktrees
and branches whose Driver has ended (`git worktree remove`, `git branch -D`, from the main checkout
or the project's clone, with no `--force`; a done CR's, ended with no PR by `order accept`, are kept
and named on a `kept:` line when its branch holds commits of its own, recorded at its hand-back or
made after it), then pauses the batch; it does nothing else in git; `order merged` clears the
recorded agent of a merged CR that was handed back.

It cannot reach another machine where a CR's Driver worked: it prints, as `close` does, a `cleanup:`
line with that machine's paths and the commands that remove them there, or no command when the last
observation shows work not pushed; the line is never written to `STATUS.md`, the closed record or
another published file, and chantier removes nothing there (CR-682).

## The Chantier Board

The Chantier Board, `chantier board`: the server of Chantier Web and Chantier Live, for the user on
this machine and the local network, behind two keys, a private one that reads and acts and a public
one that reads only (either in its URL for the web client, in a header or a WebSocket's first
message for any other client): the public key opens an allow-list of reads and subscriptions and
acts on nothing; every other op, a write of the backlog or the configuration included, needs the
private key (the user's answer remote-cli-Q9, 2026-11-22), through one published API over a
WebSocket, and over HTTP as the same protocol for a network where a WebSocket does not pass, behind
a proxy for instance (not a fallback): two surfaces' servers on one machine never clash: each keeps
its key and record in its own git folder, and one that finds the default port held on any address
(by another chantier board or any program, a connect check before the bind everywhere and an
exclusive bind on Windows) takes the next free port above it and prints it (the user's answer
remote-cli-Q17, 2026-11-22). Data from a newer chantier makes it read-only until its process ends.
Only a higher version counts, never a change at the same version: its own build's
`chantier/__init__.py`, which it reads at most every 60 s; a journal line's `v`, the open
`batch.json`'s `version`, or the `schema` of a closed batch's record, `waits.json`, `issues.json` or
`summary.json` above what it reads, each where it already reads the file; and a client let in with
the private key that declares a higher `chantier-<word>/<version>`, in a WebSocket's `hello` or an
HTTP `User-Agent`. `board.get` and the `board` topic then give `newer`, which the web client and
`chantier live` show as a banner. It still answers the public key's reads, `history.get`,
`griller.get`, `griller.stop`, `griller.end`, `seats.register`, `costs.recompute`, `plansync.sync`
and `board.stop`, and its planning sync and forge reader keep running; every other op, one added
later included, is refused with `refused: data written by a newer chantier; this board (<running>)
is read-only until it is restarted on the newer build (chantier board --restart)`, and every
`cli.run` with `refused: data written by a newer chantier; this board (<running>) is read-only:
restart it on the Board's machine (chantier board --restart there)` (the user's answers
newer-data-Q1 to Q4). One surface has one serving process per machine: a start takes the surface's
`chantier/board-forge.lock`, held for the process's life (no new file), and a start that does not
win it waits briefly for the board the winner starts and joins it (`board already running`), or
refuses with the silent-board text, and a Board that finds `board.json`'s `server` entry naming
another live PID stops itself, cleanly, without writing that entry. It serves the record and the
planning folder's files (it alone reads the planning files for the live clients, told of changes by
the system's file notifications (inotify, FSEvents, ReadDirectoryChangesW), or, on a system where
none works, by a check every 5 s (the user's own decision of 2026-11-21, not a fallback), and
publishes 1 s after the last change it follows), and the web client's files (another folder's with `--ui
<folder>`, none with `--ui none`), one client among others, and it edits the backlog (the inbox,
`2-backlog/P1`...`P4`, `3-ready`: files and folder moves) and each role's agent and its model and
escalation lists, per host, and the limits (`specifying.parallel`, `batch.slots`,
`context.autocompact`, `context.maximum`), in the project's configuration file in the planning
surface (`projects/<name>/chantier.yaml`), only through the CLI's role-free commands and its own
reading, checking and writing of that file, and the board's Griller's writes in one CR's folder; it
never edits a batch and never messages an agent (the board's Griller, below, is not one); it never
edits a batch itself, but for the fifth exception below, a client's command. On T3 Code, `open`,
`seat take` and `foreman transcript` with a batch running or paused, `board`, `web`, and a `watch`
that starts the Board read its record, read-only, to build and print the read-only link with the
project's id, for the session to write in its thread; its exposure is that of the `read-only:` line,
and `board --new-key` revokes it (CR-702).

For the Chief of Staff's surface watch, each project's line of the `board` data also carries
`surface_events` (`docs/server-api.md`): the end of a batch, a budget or a release's own amount
exceeded and each ask that needs the user, read from the batch's record and the closed batches'
records as the rest of the line is, written nowhere; one of a CR carries the CR's PR, else the issue
its `issue:` line names. They are not in `needs_you`, so the web client's Notifications page, its
count and the browser notifications keep their four kinds, a `project` topic's data leaves them out,
and a public key reads an ask's event without its text.

## The Chantier Board's exceptions

### First and second exceptions: a batch's PRs, and the merges it sees

One named exception, a batch's PRs: while a client asks for them (one read, or a subscription), at
most once every 10 s per project and batch, while a PR of that batch is not done, a subscription's
first read included (within the same 10 s), it reads the forge, read-only, through the connector of
its forge, with the user's own `gh` or `glab`, on its own (no agent asks it), and needs the network
for that, and a second, from the same read: when its forge read finds a PR of the batch in
`4-batch/` merged that the record does not hold, it appends one line to `forge-journal.jsonl`
(planning folder, never published), which `status` prints for the Site Manager to record at its
next `status`; the board itself records nothing and messages no agent, but its planning sync's
commits of the planning surface's published paths (below) and its journal lines (`sync-*@1`,
`arrived@1`), and the commands its `cli.run` runs for a client, which record what they record when
run locally, and the board's Griller (the fourth exception, which passes the words a holder of the
private key typed to a run the Board started for the key's holder, and is not a message of the board
to an agent).

### Third exception: a configuration save

A third, from a configuration save (the web client's Configuration page, or any client's
`config.put`): a save appends one `config@1` line to the same journal (`source: board`) for each key
whose effective value it changes (the limits, and each role's agent, effort and its model and
escalation lists, a list's whole entries joined; for `environments` the machines' names only), which `status`
and the watcher carry to the Site Manager;
and each write it makes to the backlog also appends one `board@1` line to that project's
`forge-journal.jsonl`, which the Site Manager's watcher reads; a drop of a `3-ready` CR on the
running batch writes no file in the CR's folder and appends only its journal lines (its `board@1`
line, action `running-batch`, which the Site Manager turns into `order add`).

### Fourth exception: the board's Griller

A fourth, the board's Griller: on the request of any client holding the private key (this machine,
or the local network when `board.host: network`), and on an item of the inbox, the backlog
(`2-backlog/P1`...`P4`) or `3-ready` only (never a CR of `4-batch/`, an archive or the trash), the
Board starts the headless CLI of the host it runs under (`claude -p`; `copilot -p` only once a trial
has proved the same limits; on a host not proved or not told, the Grill action refuses with one
line), as the plugin's own `board-griller` agent only (any other agent set for that role refuses the
Grill action with one line naming the setting) with the first model of the project's list (and its
effort, when one is set) for that role on that host, one run per message typed in the board, each
run resuming the conversation of the run before, one shared conversation per CR that every holder of
the private key reads and any holder may stop or end, at most one run per planning surface (per
project's planning folder in-project) at a time and at most 10 minutes per run, and no process
between two runs; the first run's prompt is a fixed brief that names the Griller card, the CR's
folder and the CLI, followed by the typed text, and each later run's prompt is the typed text alone,
passed unchanged; the run loads none of the user's, project's or local host settings (allow rules,
hooks, MCP servers), loads chantier explicitly, and works from an allow list alone, which the role's
skills and tools never widen: it may read the project, the planning folder and the plugin's skill
folder (read-only), write only in that CR's folder, and run only the four `chantier` commands that
the Griller card's "Started from the board" names, `summary lint` and `summary set` on that CR's
folder only: no other shell command, no network tool (no web fetch or search, no shell beyond those
four commands; the host CLI's own calls to its model aside), no MCP tool, no subagent; a host whose
flags cannot give all of these limits gets no run; it grills as that card says, messages no session
and runs no git command of its own; while a run works on an item, the board's own writes on that
item (its moves, the trash and the running batch included, its file edits, labels and groups) are
refused, and when another session moves the item during a run, the Board stops the run and removes,
at the old path, only the files that appeared there after the move; this is not the board messaging
an agent: the Board sends a run nothing of its own but that fixed brief, only the words a holder of
the private key typed, to a run it started for the key's holder, and it sends nothing to any session
(no Site Manager, Foreman, Driver or Griller session) and records nothing in a batch; when a run
has written in that CR's folder, the Board appends one `board@1` line (action `grill`) to the
project's `forge-journal.jsonl` through the one append function, which the Site Manager's watcher
carries; the Board keeps the conversation in its memory only (the host CLI keeps its own session
files, as for any session of the user), refuses with one line while the surface's planning sync is
not running or stopped, and no agent starts it; the board speaks plain HTTP, so on the network the
key and every turn's text travel in clear, and `chantier board --new-key` replaces both keys; built
on the user's direction of 2026-11-17 and answers "Tout" (2026-11-21) and board-griller-Q4 B and
Q20, with no measured cost.

### Fifth exception: a client's command

A fifth, a client's command: for a client logged in with `chantier login`, the `cli.run` op runs one
chantier command (any but `board`, `web`, `watch`, `live`, `login`, `logout`, `gate`, `push` and
`help`) as a child process of the Board's own build, never forwarded again, in its planning folder
on the Board's machine (its worktrees, transcripts and paths), with the client's arguments and its
batch, host and session variables, behind the private key, and returns its output, its exit code and
its launch form; that command edits the batch and the planning folder exactly as when run locally,
but prints no watcher line; built on the user's answers remote-cli-Q2, Q5, Q10, Q12 and Q15
(2026-11-22), with no measured cost; it takes its dependencies like the rest of the CLI and knows no
role but the board's Griller.

A machine logged in under a name (`login --environment`) may hold a CR's Driver (CR-681, built on the
trial of a Windows Board with a Mac Driver: the record held one worktree path, the main machine's,
and the commands assumed they ran beside it). Its request also says its name and what git says of the
CR's worktree there (head, branch, status, the remote-tracking head, the branch tips below the head),
read only; `verdict`, `ship`, `handback ready` and `note --draft` carry its files (`work/verify.md`,
`work/pr-body.md`, `delivery.md`, `evidence/`, the draft), which the Board saves in the CR's folder.
`gate` and `push` run on that machine, in its own worktree, between two `cli.run` calls (`--step
begin`, then `end`): the Board checks and records, and never runs a gate command or a push there.
It never opens a path of that machine, and the read-only key reads none.
A gate result whose `end` call did not record it is kept there and sent again by `gate <cr>
--resend`, which runs no gate; the Board records a run once, by its run id, and refuses one whose
lease was taken over. The request also says that machine's UTC time, used only to say its clock
differs: every stamp and lease decision uses the Board's (CR-682). On T3 Code, the request of some
commands also carries the figures of the Driver's thread, or the size of its context, as arguments
of `cli.run` (see "The cost of a Driver on another machine").

## The cost of a Driver on another machine

A Driver on another machine (see "Fifth exception: a client's command") leaves its spend in files the
Board cannot read. That machine reads them and sends figures, never the text of a session.

What is read there, only when the command runs in a T3 Code thread (`$T3CODE_THREAD_ID`): with
`round`, `gate` (at its end), `ship` and `handback`, T3 Code's store, opened read-only, and the
Claude transcripts of the Driver's thread, of its subagents and of the tasks it started, as the main
machine reads its own; with `round`, `note`, `phase` and `brief`, the prompt size of the thread's
last call. Nothing is written there, and a part that cannot be read never fails the command: its
cause is sent instead.

What is sent, in the request's `caller`: `spend`, which holds the thread's T3 id, the model names,
and for each agent its id, its parent's id, its type, the number of compactions of its transcript,
for each model call its model, time, input, 5-minute cache write, 1-hour cache write, cache read and
output tokens and whether it woke an expired cache, and the causes of the parts not read; and
`context`, one number of tokens. No message, prompt, title or path. Figures above 2,000,000 bytes
are not sent, only that cause.

What the Board keeps: the last figures of each thread of each machine that had the CR, with the
machine's name and the time by the Board's clock, in the batch's local record (`batch.json`, never
published); the older calls the new figures do not hold stay. It keeps them before the command's own
checks, so a refused command keeps them too; a thread's figures move to another CR only with a
command that is accepted. `cost` and whatever reads it (`status`,
the budget check, `close`) price them with the batch's prices on the CR's line: what was sent is a
floor (`at least`, with the machine and the time of its figures), a machine that sent none is
`unknown`, and neither ever reads $0.00. The closed record keeps the amount and the cause, with no
path of that machine. The Board opens no store and no path there.

Built on the user's answers Q6 and Q52 of `run-drivers-on-other-t3-code-environment`, with no
measured cost.

## The forge reader

The same process is the forge reader while it runs (one per planning surface and machine, holding
the same `chantier/board-forge.lock` the claim above takes, started by a session's watcher, detached
(on Windows through a launcher that exits at once, in a new process group with no console window, so
it has no live parent when a host's Monitor ends the watcher's process tree, a tree kill by parent
PID that a breakaway from the host's job does not stop; on macOS and Linux in a new session), when
none runs and the session holds the seat and no chantier dev session of the surface holds its seat
with another build (its `seat.json`'s `build`, its watcher's lock held: such a watcher waits and
links when the board runs, board-restart-Q2), on the user's one yes for the watcher and the board,
or by the Site Manager on a host that cannot run the watcher, or by `chantier web` when none runs
(the user's typing it is the yes; that Board has no seat and stops by itself 30 minutes after its
last client), or by a seatless watcher (`watch --no-seat`), which an isolated Griller runs on the
user's one yes, and which takes no seat, or by the Chief of Staff's surface watch (`watch --surface
--start-board`) on the user's one yes, which takes no seat either (such a Board stops by itself 30
minutes after its last client or when a Site Manager's session takes it over, its watcher holding the seat or its `board
--seat`: a clean stop after its planning sync's last cycle, then that session's own start; built on
the owner's answers offline-Q1, Q2, Q7, Q8 and Q11 and the user's choice of the critic's options
(2026-12-10), with no measured cost); one a watcher or `web` started stops by itself when its seat
leaves or 30 minutes after its last subscribed client, after its planning sync's last cycle, and any
board, whoever started it, stops on a private-key client's `board.stop` (refused while a client's
command runs), after its planning sync's last cycle: `chantier board --restart` sends it, then
serves on its own build, run by the Site Manager on the user's yes each time, board-restart-Q1;
its second sender is that take-over, under the Site Manager's one watcher-and-board yes, and only
for a board a seatless watcher started): it holds the OS file lock in the git folder
(`chantier/board-forge.lock`). The forge reader reads the forge, read-only, with the user's own `gh`
or `glab`, on its own (no agent asks it), and needs the network for that: at most once every 20 s
while at least one client is subscribed to the Board (a board page, a session's watcher, `chantier
live`), and not otherwise, but for a board started with `--forge-always` by the Site Manager on a
host that cannot run the watcher, which reads it every 20 s with or without a client (the user's
answer of 2026-11-21), through the connector of its forge (GitHub with `gh`, GitLab with `glab`),
one query per repository of each project of the surface for which the interest registry holds a PR
or MR (a query whose error names one of them made again for each alone), and only those: today, the
PRs of a project's batch that runs, or is paused with open PRs, while one of them is not held
merged, done, cancelled or abandoned (never the PR of a CR handed back with no PR, or done), and the
PRs or MRs that the open approval, pipeline and merge waits of that batch's CRs name, in the same
query; it appends to that project's `forge-journal.jsonl` (planning folder, never published) one
line per merge the record does not hold, per CI turning red on a PR ready to merge, per PR of that
batch that the forge shows in conflict with its base (`pr-conflicting@1`) and per wait of that
batch's CR that the forge shows met (`wait-cleared@1`), and nothing else (a freed surface slot gives
it no duty: it reads and writes nothing for `surface-slot@1`); and, while a project's `issues.json`
says listening (`chantier issues on`, batch or not), at most once every `issues.every`, it reads
that project's GitHub repository (the one `origin` names, read with `git remote get-url`),
read-only, with `gh api`: the issues labelled `chantier` changed since its last read and their
comments, and appends one `issue-comment@1` line per `/chantier` comment of `issues.owner` it keeps
(unedited, written after the listening was turned on, without chantier's hidden marker), writing
only `read_at` in `issues.json`.

## The watchers

Each session's watcher, run for the Site Manager's whole session, with or without a batch, or, as
the Foreman's watcher, by the session the running or paused batch records as its Foreman (it reads
only that batch's `merged@1`, `checks-red@1`, `pr-conflicting@1`, `wait-cleared@1` and
`surface-slot@1` lines), subscribes to the Chantier Board's `events` topic for its project (the
forge reader's lines, the board's, the planning sync's and an outside poller's `issue@1` lines, and
a Driver's `msg@1` lines, each addressed to the batch's steering session's own watcher), never reads
the journal file or the forge, confirms that the process answering its link is the one `board.json`
records (a link answered by another PID is no link: it links again from its cursor after a restart,
and after 20 s it ends with a line naming both PIDs and the remedy), and starts the Board, detached,
when none runs and its session holds the seat (the Foreman's watcher starts none: with none running
it ends at once with a line), and, 20 s after the last new event for it that wakes and no sooner
than `events.wake_every` after its start or its last telling, tells the events it gathered, which
wakes its session: in its streaming form (`watch --stream`, which the CLI prints on a host whose
reference runs it so) it prints them and runs on, else it ends; the Site Manager's watcher (never
the Foreman's) also reads the open batch's record and events, and no journal file, forge or Board,
every `SEAT_CHECK_S` while it runs, and holds one `watch: stack overdue: <crs> (<PRs>) ready since
<HH:MM>` line for the CRs of a running stack batch that have stood due for a `take stack` for 30
minutes with no stack driver recorded (not told again after a stack driver ended without placing
those CRs, until something new), told once per CR and run with its next block like a line of
the events it gathered and counted among the lines that wake, with no journal line, nothing recorded
in a batch and no message to an agent (built on the owner's answers stack-upkeep-Q3 and
stack-overdue-wake-Q1 (2026-12-02), with no measured cost: batch-33's 5 h 50 with no stack driver
through about 23 Foreman heartbeats), and one `watch: slot idle since <HH:MM>: <crs> takeable; ...`
line for a running batch whose slot has stood free for 20 minutes while a CR could be taken and
nothing stopped it (no surface hold-back, budget stop or amount stop), told once per episode and run,
in memory only, with no journal line, nothing recorded and no message to an agent; it reads the same
files, and the files of the surface's limit (`surface_inputs.for_batch`), and, for a CR that waits
for an environment, the description and every open batch's record, timing it from when the watcher
first saw a slot free there (built on the user's answers
free-slots-Q4 and Q8 (2026-12-16), with batch-36's 6 h 09 of idle slots as its measure); it ends
when the project's seat is another session's (the
Foreman's watcher never ends on the seat: it ends when the batch no longer records its session as
its Foreman or closes), and, while no batch of the project runs and none is paused with a PR the
record holds neither merged, done, cancelled nor abandoned, 2 h after the latest of its start, its
last event for it that wakes and the last moment such a batch ran or was paused so (so a watcher an
ended session left behind stops once the seat moves, or 2 h after its batch is done), a 2 h end that
applies only while the project does not listen to issues. A watcher run by a session that holds a
live claim on an issue (`issues claim`), or held one and does not hold the seat, is that issue
Griller's, the third kind: it reads `issues.json` and that issue's `issue-comment@1` lines addressed
to it only, starts no Board, never ends on the seat, has no idle end and no net, and ends with its
claim (another session's or none, or 24 h without an answer); a session that cannot hold a watcher
open arms it again at each expiry, and those idle wakes are priced in the issue's budget (the user's
answer Q47); a seatless watcher, beside the Site Manager's, the Foreman's and an issue Griller's,
reads the planning sync's `sync-*@1` lines and its own lines only, starts a Board only at its launch
while a seat of the surface names a session, never ends on the seat, and ends after 2 h with nothing
to tell, or with no link while one does; the forge reader records nothing in a batch, runs no git
but the read of a listening project's `origin` URL and messages no agent (the Board runs no git but
its planning sync's, that read of its forge reader and that of a command its `cli.run` runs, the
batch's end cleanup); every journal line, the CLI commands' included in their own process, goes
through the one append function, and a CLI command that frees a surface slot (a hand-back, a `hold`,
a `park`, a `cancel`, the end of a CR or of a QA order) appends one `surface-slot@1` line to the
`forge-journal.jsonl` of the other project of the same surface that the slot is reserved for,
through that same function, and writes nothing else in that project; an outside poller (the user's
own program, never started by chantier) writes into a project's journal only through `journal add`,
only `issue@1` lines, and only for an issue a CR's `issue:` line names; each watcher holds a lock of
its own in the git folder, `chantier/watch-<project>/<session>.lock` (one per project and session
that ran a watcher, held while it runs, empty, never removed; a seatless watcher also holds
`<session>.noseat`, and every reader of these locks but the planning sync skips it, so it is never
taken for the Site Manager's or the Foreman's watcher), which the surface's planning sync reads to
tell a watched project its `sync-*@1` lines, seat or none, and which `status`, `open`, `take`,
`order` and the switch to direct mode read to print the `watch: not running` line, which names the
Site Manager's or the Foreman's watcher (the line is printed to the Foreman's session and the seat
holder's, and to a run with no session id; with no seat, or a seat that cannot be told, it says so
first; with another session's seat, a session that is not the Foreman is told nothing), and `status`
prints `foreman watch: running` or `not running` for the Site Manager. Its measured cost to
justify it: one round trip with the user per merge and per board session ("rescan"); the Foreman's
watcher, built on the user's answers foreman-wake-Q1 (2026-11-22) and Q2 (2026-11-24) from the cost
study of `foreman-idle-wakes` (batch-29: 41 timer wakes of 291, the merges and red CIs relayed by
the Site Manager), with its gain not measured before the next batch's retro.

The Chief of Staff's watch, `watch --surface`, is the watcher of a session that follows the whole
planning surface and holds no seat. It subscribes to the Board's `board` topic, the data of All
projects, and to nothing else: it reads no journal, no forge and no project's file (spend is the
record's, never refreshed), and writes no journal line, nothing in a batch and nothing in any
project, only its own three files in the surface's git folder. It tells six things, each occurrence
once by a stable key: a CR blocked, a question or an approval waiting, a merge to make (the
`needs_you` kinds), the end of a batch (every CR ended, the batch paused or closed), a budget or a
release's own amount exceeded, and a new ask that needs the user; an ask that only informs
(`merged`, `released`, `started`, `waits for`), is not yet due, says again another of these, or is a
readiness word, `blocked` or `question` of CRs that have all ended is not told on its own. At a
session's first start it tells what is open then, a batch closed before it
and an ask read before it excepted; started again, it repeats nothing; it never marks an ask read.
It gathers and spaces what it tells like the other watchers (20 s, `events.wake_every`, the
surface's own), and, as `--stream` or not, ends or runs on likewise. It never ends on a seat. While
work is open (a batch of any project runs or is paused with an open PR, or a due ask is unread) it
does not end idle and wakes its session every 10 minutes, a fixed interval with no setting: without
`--stream` it ends with a line to start it again, with it it prints the line and runs on. With no
work left open it ends at once, after telling what it holds, and its session arms no further wake
and no watch until the user's next message or a go it relays; before the Board's first data it
waits 2 h at most. A go the session relays is started with `--await-batch <project>`: until what
that project runs changes (a batch opens where none ran, or the one that ran pauses or closes; while
a batch is not closed there is no new plan, so a go then joins it), work counts as open, for 30
minutes at most; the project and that time are kept in
`chantier/surface-watch/<session>.await.json`, which a watch of the session already running reads,
and a restart moves no time. It ends with a line when it can no longer link to the Board. It holds a lock of its own
(`chantier/surface-watch/<session>.lock`), which no reader of `chantier/watch-<project>/` sees, so
it is never taken for a Site Manager's or a Foreman's watcher and stops none. With no Board running
it starts none unless `--start-board` is given, which the session adds only on the user's yes to
that one question, asked once; a Board so started is a seatless watcher's (see the forge reader),
and a Site Manager's watcher takes it over while the surface watch links to the new one and repeats
nothing. On a host that cannot run a watcher, no Board is started and the session reads `surface
read` at each of the user's messages. Built on the owner's answers 2026-12-27 to 2026-12-29 (what
wakes, the yes, the end rules; the no-idle-end rule was settled on the user's behalf) and his word of
2026-12-31 on the 10 minute wake, with no measured cost: at most 144 wakes in a day of open work,
beside one per event.

## The planning sync (the Chantier Board's planning sync)

The Chantier Board's planning sync, a thread of the same process, one per planning surface and
machine, held by an OS lock in the git folder (`chantier/board-sync.lock`): while the Board runs, it
commits, rebases and pushes the planning surface's published paths and the local commits of the
surface's branch, within 5 minutes of a change, with the user's own git identity and hooks, and
needs the network for its fetch and push; its git commands are those of the section "The git
exceptions", it records its state in the `plansync` entry of `chantier/board.json` and appends
`sync-*@1` lines to the journal, and one `arrived@1` line for each CR a pull brought into the inbox
or the backlog (read from git's trees with the two reads the section "The git exceptions" names),
and it never edits a batch or messages an agent.

## The commands

### `push`

`push`: `chantier push <cr> --lease <n> [--unit stack|O-k]` runs the one `git push
--force-with-lease` of a CR's own recorded `chantier/*` branch (never the default branch or a
protected one, which git or the forge refuses and chantier prints verbatim), from its worktree,
clean and on that branch, by the holder of the CR's lease, the stack's (`--unit stack`) or a QA
order's (`--unit O-k`); no forge call, no retry, and the Board never runs it (it is refused through
a profile like `gate`), but a machine logged in under a name runs it itself, in its own worktree,
between the Board's two steps and with the same checks (see "Fifth exception"). The command states that it exists to declare the operation legitimate: chantier's own
update of the CR's own branch after a rebase, with the lease held. Built on the user's answers
simplify-cards-Q5 (2026-11-24, answer 7) and Q22 (answer 22), and on study-classifier's measure: 13
classifier refusals of force pushes in 12 days, each one a lost Driver, and 4 questions to the user;
83 % of the force pushes agents typed were compound commands that no allow rule matches. `chantier
push` is the one way a Driver publishes its branch; it is never run as a retry after a refused `git
push`, and a refused `chantier push` is not followed by a raw push from the Driver; the refused-push
route of answer 8 (the steering session runs a refused `--force-with-lease` push of a batch CR
branch alone and reports) stays. During a handover (`order handover`) the user's own `git push` of
the CR's branch is theirs, not chantier's: `chantier push` of that CR, and of a stack over it, stays
refused.

### `lease`

`lease`, an exception to the measured-cost rule and not a git one (with `take --reclaim` and `lease
hold`), a Driver's, the stack driver's and a QA driver's short lease on their unit, renewed by their
commands, built on the user's answer of 2026-11-20 ("tout": all five of Board's ideas); a long gate
that runs or waits on a Driver's machine elsewhere renews its CR's lease every 5 minutes (`gate
--step queued` and `running`, CR-682), so it runs out within 10 minutes of that machine going down;
`lease hold`
runs nothing: it keeps a lease live for a bounded time (45 minutes by default, 90 at most), and the
forge reader writes nothing for leases. A handed-over CR's lease is `suspended` until `order
return`, a drop or a merge ends it: no expiry, never `not confirmed`, and the CR's recording
commands are refused whatever number they give (CR-678, on the user's answer Q5). `order handover`,
its `order done` and `order return` read the CR's worktree with git, read-only (`rev-parse`,
`status`, `diff`, `ls-files`, and for `order return` `log`, `rev-list` and `merge-base`), and write
only the record; chantier gains no git write and no forge call by them.

### `interests` and `journal add`

`interests` and `journal add`: `interests` lists, read-only, what the CRs wait for (the PRs or MRs
of the batch that runs or is paused with open PRs, read by the forge reader, and the issues the CRs'
`issue:` lines name, read by an outside poller only); `journal add` is the one entry by which an
outside poller appends an `issue@1` line to a project's journal; built on the user's answer
planning-server-Q24 (2026-11-20: issues polled from outside), with no measured cost.

### `msg` and `inbox`

`msg` and `inbox`: a Driver's `msg steering <kind> <text> --cr <unit> --lease <n>` appends one
`msg@1` line to the project's journal through the one append function, addressed to the batch's
steering session (its Foreman, or the Site Manager in direct mode), whose watcher wakes on
`anomaly` and `blocked` and tells a `note` at its next block; with no watcher of that session
subscribed (its watcher lock and a live Chantier Board), it still appends the line, prints `not
delivered: no watcher subscribed` and exits non-zero (when no steering session recorded its
transcript, the line's audience is `role:steering`, a value no watcher subscribes to, kept for
`inbox`: a third named exception to "the CLI knows no role", which CR-497's spec (PART 3) sets);
`inbox` lists the batch's unread messages for the steering session and records the ones read in the
batch's events; no message goes to the user, to a CR or to another project, and the board and the
Board send nothing to an agent; built on the user's answers simplify-cards-Q7 and Q22 (F8), with no
measured cost.
`order handover` and `order return` append one `msg@1` line the same way, addressed to the steering
session and waking its watcher, since they may run in another session; with no watcher they print
the `not delivered` words and the line to send by hand (CR-678).
A `ready` or `blocked` `handback` from a Driver on another machine appends one `msg@1` line the same
way, which wakes the steering session's watcher, since the host's completion notice may not arrive;
one from the main machine appends none (CR-682).

### `login` and `logout`

`login` and `logout`: `login` stores a Board's address and key in a profile of the user's config
folder for the projects named, after which every command for those projects but `board`, `watch`,
`web`, `live`, `login`, `logout` and `help` runs on that Board (`gate` and `push` are refused
there), and `logout` removes it; built on the user's answers remote-cli-Q4, Q7, Q8 and Q17
(2026-11-22), with no measured cost. With `--environment <name>`, given from that machine's clone of
the code repository, the profile also keeps the name, the clone and its worktrees folder, the Board
is told them (`environments.register`, private key), that machine runs `gate` and `push` itself and
`rules` on its own clone, and `logout` removes the Board's entry too (CR-681).

### `web`

`web`: prints Chantier Web's link with its key, and starts the Chantier Board, detached, when none
runs (with an active profile, it prints the profile's link and starts nothing); built on the user's
answers remote-cli-Q1, Q3 and Q14 (2026-11-22), with no measured cost.

### `wait`

`wait`: a CR's typed waits (answer, approval, pipeline, merge), recorded, cleared and shown, the
forge reader signalling a wait met; built on the user's answer of 2026-11-20 ("tout",
planning-server-Q9), with no measured cost.

### `access`

`access`: read-only, it explains why a session may or may not write the planning folder, claim a CR
or push its branch, and changes nothing; built on the user's answer of 2026-11-20 ("tout": all five
of Vercel Board's ideas, planning-server-Q9), with no measured cost.

### `conflicts`

`conflicts`: the Foreman's early conflict check of a parallel batch (the Site Manager's in direct
mode), `conflicts <cr> --epoch <n>` at a CR's ready hand-back: one `git merge-tree --write-tree` per
pair of that CR and another CR ready with a PR on the default branch (a pair chained or already
noted is skipped), one note on the CR per conflicting pair, and the ask printed for the steering
session to send; it refuses on a git older than 2.38, records no ask, switches no mode, starts no
rebase, reads no forge and sends nothing to a Driver; it shares no code with the Board's scan of PRs
left in conflict after a merge; built on the measure of study-fable and study-fable-v2 (the check's
card piece, `foreman-conflict.md`, 3,789 bytes, read at a ready hand-back of a parallel batch) and
the user's answers simplify-cards-Q18 and Q22 (the tools first, child 15 of the program).

### `next`

`next`: read-only advice: the steering session's due list (`next --epoch`, which names every takeable CR, cleared ones first), a CR's next step (`next
<cr> --lease`) and the Site Manager's view (plain `next`), and the one `next:` line that `round`,
`gate`, `push`, `ship`, `verdict`, `handback`, `order merged`, `order accept` and `order done` print
from the same function; `stack` (its writing forms) and `release` end with one fixed `next:` line of
their own, none when `release go` answers no; it records nothing (but its issue reminders may write `issues.json`: a moved
CR's folder in the issue's entry), renews no lease, reads no forge, and never decides a merge or a
take-back (a safety step stays a refusal); built on the user's answer simplify-cards-Q11 and on
study-behaviour 3.5 (the Foreman's heartbeat, 37 to 64 % of its weighted tokens), its measured cost.

### `environments`

`environments`: the `environments` key of the surface root's `chantier.yaml` (of the code
repository's root file in a project that plans for itself) describes the machines that run Drivers:
`name`, `slots`, and optionally `tags`, `about` and `main: yes`. It is written by hand, or by the
board's Configuration page in the surface root's file (the whole list in one `config.put`, checked
as a hand-written one, the comments of untouched entries kept, a list that is wrong in the file not
written; a project that plans in its own repository is written by hand only). The shipped defaults
set none of it, a project's file on a surface refuses it, and with none described chantier behaves
as without the key. `chantier environments` is read-only: it prints each
environment's tags, slots held and free, sentence and whether it logged in for this project; it
reads the configuration, the record of every open batch of the surface and the machines that logged
in (`chantier/environments.json` in the Board's git folder), and writes nothing; `next --epoch` ends
with the same lines. `take` and `order qa` refuse a full
environment, checking and writing under the surface's lock (`chantier/surface-slots.lock` in the
git folder), with no `surface.slots` too; `take --later` records in the batch's record and events
that a CR waits, with its reason, and takes no slot. The CLI matches no tag or sentence, chooses no
machine, orders none and does not find out whether one is off; built on the user's answers Q41 to
Q46 (in the CR `run-drivers-on-other-t3-code-environment`), with no measured cost.

### `brief`

`brief`: writes one role's start brief (its card, the floor, its unit's facts, its host rows: a
worker's whole, the other roles' by name) in the git folder and prints the short prompt that points
at it, then the `=== start` block (the agent, models, escalation models and effort of this start,
read from the configuration now; never part of the prompt), choosing from each list what `--offered
<provider>/<model>` and `--provider` say the host offers (T3 Code only; the CLI queries no host);
the Researcher passes `--offered` limited to one entry of the study reviewer's list when the
user names that entry asking it for a study's review, the naming being the yes for that model and
that review; it reads the record, the configuration, the planning folder and, for the Retro critic, the
points file `--points` names (in the planning folder or the working folder, or at its absolute
path), and records nothing and runs no git write. For the Foreman, the printed prompt opens with
its numbered first line, and the command reads the seat for it. The Foreman's brief uses the
calling session's host instead of the batch's when the batch can move there (between `claude` and
`t3code`, not in direct mode, not from the recorded Foreman, not under a Board), rows, `=== start`
block, timing and team alike, and records none of it: the batch moves at `foreman set` (CR-703). It
records a worker's step, note
and lease only when the Driver passes `--lease <n>` (a role a Driver starts whose name is a step:
the lease claimed and renewed, `--note`, the step unless the CR is already at it, and `--hold`, as
`phase` records them, once the brief is written). Its other writes are the `newest@1` line below and
the copies it saves in a CR's `work/scratch/` (never published): at `brief inspector`, the diff
under review
(`inspector-diff-<n>.patch`, untracked files included), and at `brief verifier --pass description`,
the checked description (`pr-body.checked-<n>.md`), which `ship` and `handback` compare with
`pr-body.md`, SHA marks apart (CR-640). A role that lists `brief_options` in `roles.yaml` (a
declaration, never a role's name in the code: `kind`, `crs`, `commit`, `record-cr`) takes those
options and no other role takes them; `brief` refuses an option given to a role that does not list
it and an option the role lists but was not given, and prints the facts they make: the kind, the
CRs, the commit as a full SHA (read with `git rev-parse`, no write), the record CR's folder (found
by its number in the stages and in `5-archives/`, whose folders carry a date prefix) and its
`work/demo` as the output folder, which `brief` does not create. The same file's `gone:` mapping
names a role that was renamed: a `chantier.yaml` still setting the old name loads, the entry ignored,
with one `config warning:` line naming the new role (the file is never rewritten); built on the user's answer simplify-cards-Q22 (F1, F10, F19) and the
measured start readings (a Driver 44 KB, the Foreman 144 KB). With no `--project`, it also prints
`warning:` on stderr when the project's instructions declare a planning surface
([below](#open-preflight-brief-a-declared-planning-surface)); stdout and the brief file are the
same with or without it. A role that `roles.yaml` marks `surface: true` (the Chief of Staff, the one
such role) is briefed for a planning surface, not a project: run from the surface's root or a folder
of it, or with `--project` naming one of its projects, `brief` ignores `--project`, reads no batch
and no record, and writes only its brief file, under `chantier/briefs/` in the surface's git
folder. When a start reads a model through a `newest-<family>` entry and that model
is newer than the last one recorded for its host and family (none on Claude Code, which picks a
family's version itself), `brief` appends one `newest@1` line to the project's `forge-journal.jsonl`
and prints it on stderr, never in the prompt; the Site Manager's watcher wakes on a newer model,
and the first record of a family is told to no one (no watcher, `chantier live` or web page shows it); a journal that cannot be written gives a `warning:` line and
never stops the start (CR-677). For a CR whose Driver runs on another machine, every path is that
machine's: when it asks, the Board writes no brief and gives its text with the CR's files, which the
machine writes (`brief`, `round` and `handback` refresh the files); a machine that does not hold the
CR is refused (CR-681).

### `open`, `preflight`, `brief`: a declared planning surface

Run without `--project` on a project found in-project, the three commands read the `planning:`
entry of the `## chantier` section of the project's instructions and, when it declares a surface,
the `origin` of the folders beside the main checkout that hold `projects/<name>/`: read-only, with
no network, no fetch, no clone and no forge call. `open` refuses on an empty in-project planning
folder and writes nothing; `preflight` (`P6 warn`) and `brief` (stderr) only warn; none switches
to the surface by itself. Built on a real mistake of 2026-12-21 (a batch opened in a repository
whose instructions named a surface), with no measured cost (CR-659).

A brief of a role marked `surface: true` (the Chief of Staff) is the exception to the warning: run in
a checkout that declares a surface, it writes nothing and stops with one line naming the surface's
folder; run on a project with no surface, it stops with one line naming `/chantier:site-manager`.

### `take`, `round`, `handoff`, `brief`: the PR template

`take`, `round`, `handoff` and a Driver's `brief` look in the project's code repository (with an
external planning surface, its clone) for the template files a forge reads and print the one found
on the CR's `template:` line, else `template: shipped`: GitHub `pull_request_template.md` in
`.github/`, the root or `docs/`, then the folder `.github/PULL_REQUEST_TEMPLATE/`; GitLab
`.gitlab/merge_request_templates/`, `Default.md` first; names compared without regard to case.
Read-only, with no git and no forge: no template is opened and nothing is written. Not for a
release or a CR that opens no PR, and never in a worker's brief. Built on a measure: 88 of 126
ordinary Drivers, in projects that have their own PR template, also read chantier's (CR-692).

### `models`

`models`: it prints each role's model and escalation lists per host and the layer that set each, and
`models set` writes one role's whole list on one host (`--host` required, `--reset` removes the key)
in the project's `chantier.yaml` (the surface's project file, else the code repository's root file),
with the board's own checks, and appends no journal line; an agent runs `models set` only on the
user's word; built on the user's answers model-lists-Q2, Q6 and models-Q1 to Q5 (2026-12-08), with
no measured cost. With `--surface` it writes the list in the planning surface root's `chantier.yaml`
instead, for all its projects, with the same checks and the planning sync running; a project that
plans in its own repository is refused. Built on a real case of 2026-12-22, one loop writing six
projects' files to set the same lists (CR-675). A list may hold `newest-<family>` (`newest-opus`):
it is written as typed and resolved at each read to the family's newest model from the shipped
catalogue, with no network; the user's answers on CR-677, with no measured cost.

### `host`

`host`: read-only, it prints how the host does a capability: the row of the plugin's
`references/hosts/<host>.json` (the batch's recorded host, else the session's; for
`start-foreman`, the calling session's when it differs and the batch can move there, between
`claude` and `t3code`, CR-703), whose means end, on
a row not marked proved, with one sentence saying the path was never tried for real here; it writes
nothing and reads no network; built on the user's answer simplify-cards-Q13, with no measured cost.

### `issues`

`issues`: `issues` prints, read-only, whether the project listens to the owner's `/chantier`
comments on its GitHub issues labelled `chantier`, the repository, owner and interval, the last
read, the forge reader's last error and each issue's Griller and state comment (with `--spend`, what
its Griller sessions spent); `issues on` and `off` are the switch, run by the Site Manager on the
user's word (`help issues`). `assign`, `claim` and `release` hold one issue Griller per issue and 24
h; `budget` prices that Griller's sessions against `issues.budget`, warns once at 80 % and stops it
at 100 % or on a spend not read, and `--raise` records the user's yes once; `sync` writes the state
comment's body and prints the `gh` commands that give the issue its CR's `P` label and that comment,
and `--posted` records them. The CLI posts nothing itself. Built on the user's answers Q1 to Q44 of
the CR that added the listening (`601`, 2026-12-09) and Q1 to Q47 of the CR that added the issue
Griller (merged 2026-12-10), with no measured cost. No role is named for it: `models_of` in the role
data makes the issue Griller use the board Griller's lists, and the watcher's third kind is told by
the claim.

### `help`

`help`: read-only, it prints one help topic or several, each whole under its own header, from the
plugin's own cards (`references/topics.json` names each topic's readings, the roles it serves and
the line that names it); a name that is no topic but a command, old names included, prints that
command's `--help` from the CLI's own parser and runs nothing; the names that are neither are listed
on the last line, and a call with no known name is refused (the owner's answer of 2026-12-24, which
reverses the refusal of the whole call for one unknown name); with no name it lists the topics, or
one role's with `--for`, reading roles only as that data; it needs no batch (`--batch` is accepted
and ignored) and no project, writes nothing, reads no network and never runs through a profile; when
a requested topic has a dev-only reading (`{"dev": ...}`), it still needs no project, but finds the
session's project, read-only (git reads included), to know the mode, and prints that reading in
chantier's own dev mode only, one line in its place otherwise; the CLI names a topic in a refusal or
a line where a rare case starts; built on the user's answer simplify-cards-Q18 (2026-11-24), with no
measured cost.

### `judge`

`judge`: it words the steering session's ask to the user for a CR handed back, from the record only
(its readiness word, gaps, gate exemption or waiver, local gate clause, open waits and owed items,
the facts of the `handed back:` line, and, for a study with a PR that an earlier version recorded
in a batch, its report's path and the paths its specification in the planning folder delivers), and
prints the facts with no ask for a blocked hand-back (of a recorded study, its way out) or a CR of a
stack that is not alone; it reads no forge and runs no git, and it writes nothing but, with
`--record`, the ask that `asks` records, with the steering session's one sentence; it decides no
merge and no take-back; built on the user's answers simplify-cards-Q11 and Q22 (F7), with no
measured cost.

### `retro draft`

`retro draft`: it drafts the batch's retro points from the batch's `events.jsonl` (asks, refusals,
blocks, Driver restarts, red long gates) and, from the spend `cost` reads, the CRs' cost outliers and the
time the slots stood idle (`idle slots:`, from the batch's events and, through
`surface_inputs.for_batch`, the surface root's `chantier.yaml`, the open batch's `batch.json` and
`events.jsonl` of the surface's other projects and each project's `forge-journal.jsonl`), each point with the `home:`, `count:` and `why not code:` fields left for its author; it prints the
draft, or, with `--write`, appends it to `4-batch/retro.md` only when that file has no draft
section, never touching the author's text; it reads no forge, runs no git, logs no event and files
no point; built on the user's answers simplify-cards-Q9 (M5) and Q22 (F14) and free-slots-Q6, with no measured cost.

### `live`

`live`: a terminal client of the Chantier Board's published API, read-only toward the Board, shipped
in `clients/tui/`; it reads the Board only (the recorded one, or the active profile's) (never the
planning folder, the forge or git), writes one file only, `live.json` in the user's chantier
configuration folder (the two column widths the user dragged), on a drag's release and at no other
moment, and messages no agent; `--once` reads no `live.json` and writes nothing (it still reads
`profiles.json` and `board.json`); built on the user's request of 2026-11-20, with no measured cost.

### `init`

`init`: it creates the empty stage folders of the planning folder and their `.gitignore`. In a
planning surface (`--project <surface>/projects/<name>`, a folder that need not exist, under a git
root that is a main checkout and holds no `.agents/changes/`) it also creates what is missing,
overwriting nothing, of `project.md`, `checkout.yml` and `chantier.yaml`, and it writes only inside
`projects/<name>/`. It alone writes in a surface with no planning sync and no `--unpublished`: what
it creates stays on this machine until a Chantier Board starts, and it says so. In a surface it
reads the network twice, with the user's own credentials and never prompting: one `git ls-remote
--symref <url> HEAD`, bounded in time, for the remote's default branch, and `gh auth status` or
`glab auth status --hostname <host>` for a remote on GitHub or GitLab. It runs no git write, no
clone and no forge write: it prints the `git clone`, the project's `planning:` line and the row of
the surface's `README.md`, which the steering session applies on the user's yes. With no remote and
nothing at the clone's path, it also prints the commands that create the repository (`gh repo
create`, or `glab repo create`, never run here), clone it and run `init --remote`: they are only
printed, and an agent runs each on the user's yes. Built on the user's answers to CR-679's questions
(2026-12-24) and to CR-694's, with no measured cost.

### `migrate`

`migrate`: `migrate [--yes]` with `--project <surface>/projects/<name>` moves a project's plan from
`.agents/changes/` of the clone `checkout.yml` names into the project's `changes/` in the surface.
Without `--yes` it checks everything, lists what would move and be deleted, and writes nothing. It
reads both planning folders, `checkout.yml`, `project.md`, the clone's project instructions, the
liveness of the planning sync, of the code repository's Board and watchers, and, with `git
ls-files`, how many of the old files git tracks. With `--yes`, holding the lifecycle lock of both
folders, it copies every CR folder of every stage, the batch records and every file but this
machine's state into the target, byte for byte, writes over nothing, and only then deletes the
clone's `.agents/changes/`: a copied file only while the target holds its very bytes, anything else
only while it is as it was before the copy. What changed or appeared since stays, is named, and the
run does not report a complete success. A failed copy removes what that run wrote, and a link is
never followed. It runs no git write and no forge call: the planning sync publishes the plan, and
the agent commits the removal in a worktree of the clone and opens its PR. It refuses, before any
write, what it cannot do whole (a batch in the source, a plan in the target, a link in either
folder's layout, a running writer, a linked worktree, no planning sync, a run through a profile).
Built on the user's answers to CR-694's questions, with no measured cost.

## The forge calls of the batch's commands

The forge calls of the batch's commands, with the user's own `gh` or `glab`, and the network for
them: `ship` reads the base branch and the draft state of the PR it records, once per call, and
`take`, `round` and `handoff` read the base branch of a stacked CR's PR (a CR of a `stack` batch's
chain with a PR recorded) for each such CR they print; a failed read prints `base ? (not read from
<link>: …)` and blocks nothing; `forge-stack` (`create`, `show`, `rebuild`, `unstack`) reads the
batch's PRs or MRs and the forge's stacks, and writes only stacks and bases: it creates a stack
(GitHub), dissolves one and retargets a PR's base or an MR's target branch, and nothing else on the
forge (no PR opened, closed, merged, approved or commented). `issues on` reads the repository's
labels, once, and, with `--create-label` on the user's yes, creates `chantier` and `P1` to `P4`
where missing (`gh label create`), the one forge write of `issues`, nothing else on the forge. Built
on the record's drift from the forge in batch-17 and batch-18 (`ship`'s read, CR-270
`ship-reads-forge`) and on the stack batches (`forge-stack`, CR-234, CR-245, CR-313), named in this
rule after the fact (`agents-md-names-cli-forge-reads`).

## The git exceptions

The CLI has named git exceptions: the Chantier Board's planning sync, which runs `git add`,
`commit`, `fetch`, `merge --ff-only --autostash`, `rebase --autostash`, `rebase --abort`, `push`
and, read-only, `merge-base` and `ls-tree` (to tell the arrivals) (never forced, never
`--no-verify`), in the planning surface's checkout only, while the Board runs, the batch's end
cleanup (above), and `push` (in "The commands"): one `git push
--force-with-lease=<branch>:<expected>` of a CR's recorded `chantier/*` branch (never the default
branch), from its worktree, by a caller holding the lease, never forced, never `--no-verify`,
nothing retried, and `conflicts`'s read, `git merge-tree --write-tree --name-only --no-messages`
(after a `git --version`), one per pair, in the main checkout or the project's clone: it writes the
merged trees' objects to the object store, and no ref, branch, index or worktree file, and one
fetch for a CR whose Driver runs on another machine: at its `verdict`, `ship` or `handback ready`,
when the main checkout or the project's clone lacks the head that machine says, `git fetch --no-tags
--no-recurse-submodules <remote> +refs/heads/<branch>:refs/remotes/<remote>/<branch>` of the CR's
recorded `chantier/*` branch, which moves that remote-tracking ref only; a failed fetch refuses the
command and records nothing. The rest of the CLI keeps no git write.
