# Contributing to chantier

This guide is for the people who work on chantier itself. To use it, read the
[README](README.md).

## How the project is built

### What is chantier?

You only ever talk to the **Site Manager**, in your own session.
It keeps the backlog, asks you the questions a change needs, and starts work only on your go.

1. **It learns your project.** It reads your `AGENTS.md` (or `CLAUDE.md`) for how you build,
   test, ship, merge and release, your default branch and your team, and asks you what it does
   not say. There is nothing else to configure: every agent reads the same file.
2. **You file work.** Each item becomes a **Change Request**: a folder that keeps the raw request
   (`intake/`), its analysis (`01-intent.md`), every answer you give (`02-answers.md`) and the
   self-contained **Change Specification** (`03-change-spec.md`), and, when it needs another CR
   first, a `depends.json` (`{"after": ["<slug>"]}`). After the grill, the Site Manager
   restates the CR and asks whether it is grilled enough; on your word a **spec-writer** agent
   writes `03-change-spec.md`, and the Site Manager reviews it against your answers before showing
   it to you; on an impactful CR a **spec critic** agent checks it first.
3. **You start a batch** ("run the P1s"; four slots; the Site Manager asks you whether the CRs run in parallel, as a series or as a stack, and recommends one: [batch modes](README.md#batch-modes)). After a preflight and your go, the
   Site Manager starts one **Foreman** in a nested session. In **direct mode** (used under Remote
   Control, where the host cannot start a Foreman session, or when you force it) no Foreman starts: the Site
   Manager steers the batch from its own session, with the same limits, folders and reports, and a
   batch (a CR added while it runs is queued and taken when a slot frees, and a paused batch takes several, the first start setting it running); it may switch to Foreman mode on your word.
   Direct mode is less dynamic than Foreman mode (the Site
   Manager, busy steering, holds no grill in that session) but has the same lifecycle: a batch is
   running, then paused, then closed on your word. See [direct mode](docs/use-cases-direct.md).
4. **The Foreman runs the batch.** It starts one background **Driver** per working CR (a slot is a
   running Driver), plus a stack driver and a QA driver, which takes a slot, when needed, and keeps itself warm with a heartbeat.
5. **Each Driver creates the CR's git worktree and branch, then runs short foreground workers**
   in it: Investigator, Coder, Inspector, Debugger, Verifier, Conflict resolver, and any review
   step you added. Then it commits, rebases, pushes, opens the PR and watches its CI itself,
   with `git` and `gh` or `glab`, as your project says. The Driver writes the PR description from
   the default template shipped in the skill
   (`skills/chantier/references/topics/pr-template-body.md`), unless your project has its own
   template, which ranks above it.
6. **The Foreman reports back** (the Site Manager, in direct mode). You steer through the Site
   Manager (add, drop, a note on a CR; "I merged #42"); it forwards one `order` line to the
   Foreman. You merge; the Foreman merges only a release's PR or fix, on your word.
7. **A Release driver releases, when you ask.** It follows your project's own procedure, and
   stops for your approval before each irreversible action.

The agents do the work, git and the forge included, but for the forge calls of `ship`, `take`, `round`, `handoff` and `forge-stack` (`CONSTITUTION.md` names them). The `chantier` Python CLI (`uv run`) is
the frame beside them, in the planning folder (`.agents/changes/`, or an external surface), as
plain JSON and Markdown (and, from the board or `chantier models set`, a project's `chantier.yaml`
in its planning surface, or the surface's root one (the board's `surface` keys, `models set
--surface`), or, with no surface, the repository's root `chantier.yaml`, which the user
commits): the CR lifecycle
(inbox, backlog, batch, archives, trash), the batch's limits (slots, budget, rounds, your word
on an irreversible action), the record (each CR's branch and worktree names, its PR, the long
gate's log, the cost, the `STATUS` files) and the lines that synchronise the team (orders, asks,
hand-backs, notes). It refuses what the batch does not allow and tells an agent what is off (an
unpushed head, a worktree not yet created); it decides nothing: the Foreman and the Drivers do,
under your project's own rules (`AGENTS.md` and what it links rank above chantier's cards).

chantier is four things in one repository:

1. **Seven skills.** [`skills/chantier/`](skills/chantier/) holds the router (`SKILL.md` asks
   which role the session takes), the cards, the CLI and the assets; the entries
   [`skills/chief-of-staff/`](skills/chief-of-staff/), [`skills/site-manager/`](skills/site-manager/), [`skills/configure/`](skills/configure/),
   [`skills/griller/`](skills/griller/), [`skills/researcher/`](skills/researcher/) and [`skills/status/`](skills/status/) are thin and load the same cards. [`references/`](skills/chantier/references/) holds the card set:
   `floor.md` (the ten rules no role, card, order or message overrides) and `concepts.md` (the shared
   words); one card per role (`chief-of-staff.md`, `site-manager.md`, `griller-skill.md`, `foreman.md`, `cr-driver.md`,
   `release-driver.md`, `stack-driver.md`, `qa-driver.md`, `pruning-driver.md`, the worker cards `investigator.md`,
   `coder.md`, `inspector.md`, `debugger.md`, `verifier.md`, `conflict-resolver.md` and
   `demo-driver.md`, `spec-writer.md`, `spec-critic.md`, `retro-critic.md`, `study-reviewer.md` and `review-step.md`,
   `griller.md` for the board's Griller, and `researcher.md` for a study's session); `topics/` (the pieces read at their moment, with
   `chantier help <name>`, each listed in `topics.json`); `status-layout.md`, `sync-checkout.md` (the
   dev-mode sync, which `help sync` prints in dev mode only), `routing.md`, `init.md` and `forges/` (one reference per forge);
   `topics/pr-template-body.md` is the default PR description a CR Driver writes, `pr-template.md`
   its scope and rules, `pr-audit.md` the list the Driver audits it against;
   `release-template.md` is the
   default release notes and announcement thread the release Driver writes when the project has none of
   its own; `hosts/claude-code.json` and `hosts/copilot.json` hold what is proper to a host (tools,
   heartbeat, sessions), each behaviour marked proved or untested, which `chantier host` prints, and
   `hosts/claude-code.md` holds the recommended allow rules. They are written for agents: short, exact,
   one meaning per word. A card says what a role judges and how; the project's own rules
   (`chantier rules`) rank above it.
2. **A CLI** ([`skills/chantier/scripts/cli/`](skills/chantier/scripts/cli/)): a Python package
   declared in the root `pyproject.toml` and locked in `uv.lock`, on Linux, macOS and Windows. Installed
   as a plugin, it runs by `uvx --from "<plugin root>" chantier --skill "<skill folder>"`, from the
   plugin's own folder; a session gets the form from the launcher at its start (`--sync` in the
   steering session's, then `--print`, and `$CHANTIER` is the printed line); in this checkout (a
   `.git` at the plugin root), when the session's project is chantier (the dev mode), by `uv run --no-sync --project "<root>" chantier`, the local code,
   live, after the steering session's checked `uv sync --locked --project "<root>"`, which waits
   for holders (a session's
   start, a batch's start, a merge that changes `uv.lock`, before an eval's launch); chantier's own
   sessions never run `uvx --from <checkout>`, with one exception: the build check before an
   eval's launch ([evals/README.md](evals/README.md)), which runs no chantier command, only
   `python` in the served build; other projects run the plugin mode, `uvx --from "<plugin root>"`, even
   from this checkout (see "In this checkout" below). The plugin build of a checkout points at its
   source (`scripts/hatch_build.py`), while a host's plugin copy is a copy that changes with its
   version. Its scope is the frame
   the agents work in: the CR lifecycle (`file`, `triage`, `abandon`, `open`, the stages,
   `cancel`, `pause`, `close`), the batch's limits and record (`take`, `round`, `handback`,
   `ship`, `release go`; `rails.py` says what is refused), the means to synchronise (`order`,
   `asks`, `note`, `gate`, its lock and its stop) and a few tools (`rules`, `cost`). It runs no git
   command that changes anything (it reads the head, the remote and the status to say what is
   off) and no forge command but the reads of `ship`, `take`, `round` and `handoff` and the stacks and bases `forge-stack` makes, with the user's own `gh` or `glab` (`CONSTITUTION.md` names them): the agents have `git`, `gh` and `glab` and do the rest. It writes
   only in the planning folder (the target repository's `.agents/changes/`, or the project's
   folder of an external planning surface, plus its own `.gitignore`, and the Chantier Board's key,
   record and the forge reader's record in the git folder (`chantier/board.json`), the forge reader's lock
   (`chantier/board-forge.lock`), and each watcher's
   lock, `chantier/watch-<project>/<session>.lock`, with a seatless watcher's `<session>.noseat`
   beside it),
   as plain JSON and
   Markdown: the CR folders in `1-inbox/`, `2-backlog/`,
   `3-ready/`, `4-batch/` (`1-pending/`, `2-actives/`, `3-done/`), `5-archives/` and `6-trash/`
   (each with a `work/` folder while it runs), and the batch's own files at the root of
   `4-batch/` (`batch.json`, `events.jsonl`, the brief, `STATUS.md`). The one write elsewhere is not the CLI's: on the user's yes, the Site Manager adds to `~/.claude/settings.json` the allow rules preflight's P10 named, replaces there the user's own rules that name the renamed commands (`chantier serve`, `chantier webui`: P10 names each with its replacement), and nothing else there. The agents read the project's `AGENTS.md`, and the optional `chantier.yaml` files (the project's root and, with an external planning surface, the surface's) set the team, the models and the limits above the plugin's shipped defaults.
   The CLI knows no role: the cards hold each role's contract, and `brief` builds each
   prompt from them and the facts. One named exception among the tools: `board`, the Chantier Board, the server of Chantier Web and Chantier Live, for
   the user on this machine and the local network, behind a key (in its URL for the web client, in
   a header or a WebSocket's first message for any other client), through one published API over a
   WebSocket, and over HTTP as the same protocol behind a proxy for instance (it serves the record
   and the planning folder's files (it alone reads the planning files for the live clients, told
   of changes by the system's file notifications (inotify, FSEvents, ReadDirectoryChangesW), or,
   on a system where none works, by a check every 5 s (the user's own decision of 2026-11-21, not
   a fallback), and publishes 1 s after the last change), and the web client's files, one client among others, edits the backlog only through the CLI's role-free commands,
   never edits a batch and never messages an agent, one named exception, a batch's PRs: while a
   client asks for them (one read, or a subscription), at most once every 10 s per project and
   batch, while a PR of that batch is not done, a subscription's first read included (within the
   same 10 s), it reads the forge, read-only, with the user's own `gh` or `glab`, on
   its own (no agent asks it), and needs the network for that, and a second, from the same read:
   when its forge read finds a PR merged that the record does not hold, it appends one line to
   `forge-journal.jsonl` (planning folder, never published), which `status` prints for the Site
   Manager to record at its next `status`; the board itself records nothing and messages no agent;
   a configuration save (the web client's Configuration page, or any client's `config.put`) also appends one `config@1` line to that journal for each key
   whose effective value it changes (the limits, and each role's agent, model and escalation),
   which `status` and the watcher carry to the Site Manager; each write it makes to the backlog
   also appends one `board@1` line to the project's journal, which the Site Manager's watcher
   reads; takes its dependencies like the
   rest of the CLI and knows no role; its web client, in `clients/web/`, is hand-written HTML, CSS and ES modules, with no
   build step, served as plain files (`--ui` serves another folder, or none); the Board's code
   names nothing of it (a test checks it)).
   The Board keeps two keys, a private one that reads and acts and a public one that reads only;
   a client that holds the public key opens an allow-list of reads and acts on nothing. `chantier
   web` prints Chantier Web's link and starts the Board when none runs; `chantier login` stores a
   Board's address and key as a profile so that the CLI's other commands (`--profile`) run on
   another machine through the private-key op `cli.run`; with `--environment <name>`, that machine
   can hold a CR's Driver, and runs `gate` and `push` itself, in its own worktree, between two
   `cli.run` calls. The board's Griller (a named exception, see
   `docs/chantier-web.md`) starts the headless host CLI as the `board-griller`
   agent, one run per typed message, on an item of the inbox, the backlog or `3-ready` only.
   The Board's two functions, the forge reader and the planning sync, and what it reads are drawn in [`docs/chantier-board.svg`](docs/chantier-board.svg).
   The board's process also runs the surface's planning sync, a named git exception: while the Board
   runs, it commits, rebases and pushes the planning surface's published paths and the local
   commits of the surface's branch; the board's own code commits nothing.
   The forge reader is the Chantier Board's second role, a named exception among the tools: one
   process per planning surface and machine, `chantier board`, started by a session's watcher,
   detached, when none runs and the session holds the seat, on the user's one yes for the watcher
   and the board, by the Site Manager on a host that cannot run the watcher, or by a seatless
   watcher (`watch --no-seat`), which an isolated Griller runs on the user's one yes and which takes
   no seat; one a watcher started stops by itself when its seat leaves or 30 minutes after its last
   subscribed client, after its planning sync's last cycle. A seatless watcher's board stops 30 minutes
   after its last client, or when a Site Manager's session takes it over (its watcher holding the
   seat, or its `board --seat`): a clean stop after its planning sync's last cycle, then that session's own
   start. The forge reader reads the
   forge, read-only, with the user's own `gh` or `glab`, on its own, and needs the network for
   that: at most once every 20 s while at least one client is subscribed to the Board (a board
   page, a session's watcher, `chantier live`), and not otherwise, but for a board started with
   `--forge-always` by the Site Manager on a host that cannot run the watcher, which reads it
   every 20 s with or without a client (the user's answer of 2026-11-21), one query per
   repository of each project whose running batch has a PR the record does not hold merged, done, cancelled or abandoned; it appends to that project's `forge-journal.jsonl`
   (planning folder, never published) one line per merge the record does not hold and per CI
   turning red on a PR ready to merge, and nothing else; and, while a project's `issues.json` says
   listening (`chantier issues on`, batch or not), at most once every `issues.every`, it reads that
   project's GitHub repository (the one `origin` names, read with `git remote get-url`), read-only,
   with `gh api`: the issues labelled `chantier` changed since its last read and their comments, and
   appends one `issue-comment@1` line per `/chantier` comment of `issues.owner` it keeps; each session's watcher, run for the
   Site Manager's whole session with or without a batch, subscribes to the Chantier Board's
   `events` topic for its project (the forge reader's lines, the board's writes, the planning sync's and an
   outside poller's `issue@1` lines), never reads the journal file or the forge, and starts the
   Board, detached, when none runs and its session holds the seat, and ends 20 s after the last new event for it that wakes, and no
   sooner than `events.wake_every` after its start, which wakes its session, or when the
   project's seat is another session's, or 2 h after its start with no event for it that wakes,
   while the project does not listen to issues
   (so a watcher an ended session left behind stops). A seatless watcher reads the planning sync's
   `sync-*@1` lines and its own lines only, starts a Board only at its launch while a seat of the
   surface names a session, never ends on the seat, and ends after 2 h with nothing to tell, or with
   no link while one does; the forge reader records nothing in
   a batch, runs no git but the read of a listening project's `origin` URL and messages no agent (the
   Board runs no git but its planning sync's, that read of its forge reader and that of a command its
   `cli.run` runs, the batch's end cleanup), and every journal
   line, the CLI commands' included in their own process, goes through the one append function; an outside poller (the user's own program, never started
   by chantier) writes into a project's journal only through `journal add`, only `issue@1` lines,
   and only for an issue a CR's `issue:` line names. It spares the user one round trip per merge and
   per board session ("rescan").
   A new CLI tool comes only from measured token-costly behaviour of the
   agents, or is one of `CONSTITUTION.md`'s named exceptions, never from speculation about what they
   might need.
3. **A plugin**: [`.github/plugin/`](.github/plugin/) (GitHub Copilot: `plugin.json` and the marketplace) and
   [`.claude-plugin/`](.claude-plugin/) (Claude Code) ship the skill
   and one agent per role and host: [`agents/`](agents/) for Claude Code (`chantier:<role>`),
   [`com.github.copilot/agents/`](com.github.copilot/agents/) for Copilot (`chantier-<role>`, a
   prefix a project agent named after the role cannot shadow). An agent file holds only its
   host's frontmatter (model, tools) and a short body; both hosts' bodies are identical, which the
   tests check. The Foreman is a session, not an agent: its list of models is in
   [`config/chantier.defaults.yml`](config/chantier.defaults.yml), and its start takes the start block
   `chantier brief foreman` prints (the host row `start-foreman`).

4. **A mod** ([`hooks/`](hooks/), Claude Code only): Chantier Pane, a read-only pane over
   `.agents/changes/STATUS.json`. `hooks/hooks.json` names `register.tsx`, which
   hooks `skill.prompt`, `session.compact` (the automatic reload), the `/chantier-pane` command
   and the `cr-board` pane, and guards the writes of a worker and a CR Driver (`agent.spawn` and
   `tool.call`: it starts an agent whose prompt holds a `writes:` line in its first folder (a CR Driver in its worktree, or in the project's root before the worktree exists) and
   refuses its Write, Edit or NotebookEdit outside the folders named, and the Bash or PowerShell
   writes it can see; what it cannot see, such as an interpreter's inline code, is left to the
   cards); `types/index.d.ts`
   (named in `plugin.json`) is its contract. It writes nothing and runs no process but
   `git rev-parse`; besides `STATUS.json` it reads one file, the git folder's `chantier/board.json`,
   for Chantier Web's key (the links of its Services section), and writes what it reads there nowhere. Copilot has no such thing: its manifest names no hooks. The mod reads
   `STATUS.json` (`schema` 3) as `status.py` writes it: change both together. Chantier Pane pane
   reads `STATUS.json` (`schema` 3); Chantier Web reads the Board's API, which the views of
   `status.py` feed: change them together (protocol 1, `docs/server-api.md`: an addition only; a change is protocol 2).

The design rule that shapes everything: **no model outside the role's list without the user's yes to
that model; no look-alike tool or agent.** When a tool, a host feature or an agent is not exactly
available, chantier stops and says so. A start moves along the role's list of models only for a model
the host does not offer or refuses as unavailable or unknown, or for a limit.
Within what they have, the Foreman and the Drivers judge freely: the cards state
goals and boundaries, not procedures. Keep both true in any change.

### Repository layout

```text
.claude-plugin/             ← Claude Code plugin manifest and marketplace
.github/plugin/             ← GitHub Copilot plugin manifest and marketplace
agents/                     ← Claude Code agents, one per role
hooks/, types/              ← Claude Code only: Chantier Pane mod and its contract, the reload after a compaction, and the guard of the writes of a worker and a CR Driver
config/                     ← the plugin's shipped defaults (chantier.defaults.yml): the models each role runs, equal to the agent files' (a test checks it)
com.github.copilot/agents/  ← Copilot agents, one per role (chantier-<role>)
skills/chief-of-staff/    ← the Chief of Staff's entry point, for a whole planning surface (thin)
skills/site-manager/      ← the Site Manager's entry point (thin: it loads the cards below)
pyproject.toml, uv.lock       ← the CLI's package: the only declaration of its dependencies, and their lock
skills/configure/           ← `/chantier:configure`, the models by questions in the chat (thin: it loads configure.md)
skills/griller/             ← the Griller's entry point (thin)
skills/researcher/          ← the Researcher's entry point: a study's own session (thin)
skills/status/              ← `/chantier:status`, the progress report (thin: it loads status-layout.md)
skills/chantier/
├── SKILL.md                ← the router: asks which role this session takes
├── references/             ← the cards: floor, concepts, one card per role, topics/ and
│                             topics.json (`chantier help`), status-layout, sync-checkout,
│                             routing, init, forges/ (one reference per forge: GitHub,
│                             GitLab), pr-template (the template itself:
│                             topics/pr-template-body.md), pr-audit, release-template, and
│                             hosts/ (one data file per host: Claude Code, Copilot, and
│                             Claude Code's allow rules)
├── roles.yaml              ← the roles as data (`brief`, `help --for`, `just roles`)
└── scripts/cli/            ← the `chantier` CLI's source (its web client in `clients/web/`,
                              its terminal client in `clients/tui/`), its tests and
                              `session_usage.py`
scenario/                   ← one whole batch, scripted, no model
evals/                      ← eval campaigns with real agents, and their reports
scripts/                    ← version tooling, run by `just`, and the wheel's build hook,
                              `hatch_build.py`
docs/                       ← diagrams, screenshots, the user docs (tutorial, use cases, reference pages), release notes
```

## Set up

Install [`uv`](https://docs.astral.sh/uv/), [`just`](https://just.systems/) and `git`.
Nothing else: `uv` fetches Python, the CLI's dependencies and the check tools (ruff, mypy).

To run your working copy in Claude Code, install the plugin from your checkout, once:

```bash
claude plugin marketplace add ./
```

```bash
claude plugin install chantier@chantier
```

The plugin is then read live from that checkout, and [`.claude/settings.json`](.claude/settings.json)
keeps it on in every session of this repository: a session here runs chantier itself, which is
how you debug it. An edit loads at the next session or with `/reload-plugins`, with no reinstall.
The main checkout is what runs: a branch switched there changes the plugin, and a worktree's work
counts once merged. After each merge it records, the steering session fast-forwards a clean main
checkout on `main`, so a merged fix to the CLI runs at once; the cards load at the next session or
with `/reload-plugins`.

In this checkout, `$CHANTIER` runs the local code, live, with no fetch (the dev mode: the plugin
root holds `.git`, when the session's project is chantier); an installed plugin, and another
project's session even from this checkout, runs the plugin mode, `uvx --from "<plugin root>"`.
At a session's start the skills run the launcher, `uv run --script "<plugin root>/skills/chantier/scripts/chantier.py"`,
with `--sync` (the steering session only) and then `--print`: `$CHANTIER` is the printed line.
The checkout's environment is synced by the steering session
(`uv sync --locked --project "<root>"`, after a check: at a session's start, a batch's start, after
a merge that changes `uv.lock`, before an eval's launch) and every command then runs
`uv run --no-sync --project "<root>" chantier`, so a running board or gate never holds a file a
command needs to rewrite (os error 32 on Windows), and another project's process never holds the
checkout's `.venv`; the sync itself runs only when the environment is out of date and no chantier
process holds it; otherwise the session goes on unsynced with `sync pending` and stops nothing,
but its own board and watcher on the user's yes; chantier's own sessions never run `uvx --from <checkout>`,
with one exception: the build check before an eval's launch ([evals/README.md](evals/README.md)),
which runs no chantier command, only `python` in the served build.

Another project runs chantier from its checkout in plugin mode, a build that points at the
checkout's source, so each new process runs the code the checkout holds, with no version bump; uv
builds again only when `pyproject.toml` changes. A process already running (a board, its planning sync,
the forge reader, a watcher) keeps the modules it has loaded until it is replaced (for the board,
`board --restart` on the user's yes), and anything it loads or serves later (a module, a card, a web
client file) comes from the checkout as it then stands, with no notice at equal versions. While a
chantier dev session holds its seat (its `seat.json` names a `build`, its watcher's lock is held),
watchers of another build (a plugin copy, another checkout) start no board, and a board of another
build is replaced by `board --restart` on the user's yes; a plugin-mode session of the same checkout
is the same build. The dev session is still told, on `status`, the watcher's start line and `board`,
when the board runs another build than its checkout's (`board.json` records each entry's `source`).

## Daily work

```bash
just                # list the recipes
just check          # lint (ruff, mypy, the lock) and structure tests: CI runs it on a batch's PR; run it for work with no PR, or outside a batch
just check-changed  # the lint and the tests the change selects, a worker's gate; not the whole `just check`
just test -k agent  # structure tests, with pytest arguments
just scenario       # one whole batch, end to end, through the real CLI and a fake gh, then glab
just eval-dry-run   # the eval kit, end to end on a local sandbox: reset, setup, a staged run, audit, judge
just copilot-models # refresh the Copilot model catalog from GitHub's tables (network), then review the diff and its differences
just mod            # the mod: claude plugin validate, then claude plugin test (needs a claude binary)
```

The mod is checked apart from `just check` and CI, which have no `claude` binary. `just mod` is
the way to run `validate` and `test`: it finds `claude` on the `PATH`, else the executable of the
process `CLAUDE_PID` names (on Claude Desktop `claude` is not on the `PATH`), and stops with one
line when it finds none. It runs, from the repository's root:

```bash
claude plugin validate .        # the manifest, hooks.json and what register.tsx hooks and calls
claude plugin test .            # hooks/register.test.tsx, against the engine, no session
```

The type-check is by hand:

```bash
tsc -p <folder>                 # see below
```

`tsc` is not one of the project's tools: fetch it where you need it (`typescript` from npm).
Keep outside the mod folder a `<folder>/tsconfig.json`, with the options from the header of the
engine's `claude-code/index.d.ts`, and that d.ts under `<folder>/types/claude-code/`; its
`include` names those and the absolute paths of `hooks/` and `types/`.

`validate` warns about the marketplace description and the missing icon; those are known. The
tests stand in for the file system, the process and the session's folder with the engine's own
`on` hooks; they do not draw a real pane. The hooks' tests are the proof of the pane: no
screenshot of it is taken.

- Repository text is in English.
- Write code and docs in the style of the surrounding files: short sentences, exact terms.
- Tests check the structure (versions, manifests, agents, references, and a smoke run in a fresh
  repository) and the CLI's refusals on a prepared state, called in-process; keep them few,
  parametrized and fast (`just test` at most 30 s above its 18.5 s of 2026-11-14). They do not
  evaluate the batch workflow: run `just scenario` ([scenario/](scenario/README.md)) when you
  change it; CI runs it too, on Linux. A new check goes to a unit or to pytest, as
  [Adding a case](scenario/README.md#adding-a-case) says. A change to the eval kit
  (`evals/kit/`) runs `just eval-dry-run`, as [Changing the kit](evals/README.md#changing-the-kit) says. So does a change under the CLI's
  `src/` (`skills/chantier/scripts/cli/src/`); a cards-only change does not owe it. Outside a
  batch, that run is local, before the first push. In a batch, CI alone runs it, on ubuntu and
  Windows: not the Driver, the Coder, the Inspector or the Verifier. One exception: the Driver still
  does the empty-cache run of a changed `eval-dry-run` job (next bullet), which proves the job's
  steps and is not a pre-push gate. On a CR that changes the kit or adds a case, the Coder and the
  Verifier may run single cases (`evals/kit/dry_run.py --case <name>`).
- A change that adds a CI job to `.github/workflows/`, or changes the steps of one, runs that
  job's steps once on the local machine before the push, in the workflow's order, with
  `UV_CACHE_DIR` set to a new empty folder (the same folder for every step of that run, outside
  the repository). A runner's uv cache is empty at each run and the local one is warm: a step that
  reads the cache passes every local gate and fails at its first CI run.
  - The steps repeated are the job's `run:` steps that do the job's work, a warm-up step included
    (such as the one before `just eval-dry-run`), which is so proved. The actions
    (`actions/checkout`, `astral-sh/setup-uv`, `extractions/setup-just`) and the steps that only
    set up the runner's machine are not repeated: above all the git identity step, whose
    `git config --global` must never touch the developer's own configuration.
  - The output is the Verifier's evidence (`work/verifier/evidence/`), quoted in the PR body. Not so
    for the `eval-dry-run` job: the CR's Driver does its empty-cache run, before the push, and that
    output is still kept and quoted in the PR body.
  - A change that touches no CI job's steps does not owe it: a cold run downloads everything again.
  - The cold cache is the only local proof. Other differences with the runner (its system, the
    tools installed there) are proved by CI alone; the specification names them.
- With real agents, the [eval campaigns](evals/README.md): one quick campaign (`real-foreman`
  or `real-direct`, five frozen CRs on the sandbox) after a change to a role or the flow, in the
  mode it touched; `full` and both quick campaigns before a release, launched in the modes the release's claims
  file (`evals/results/claims-vX.Y.Z.md`) names, the file completed with the reports (they read the main checkout: run them before
  the batch, or after the merge of everything under the version PR and before the user merges
  it); `claude-planted` after a
  change to how a batch handles
  failures; `copilot` for a change to Copilot's mechanics. Each run commits its report, with the
  [scorecard](evals/SCORECARD.md) for the Claude campaigns, run from Claude Desktop or from T3 Code
  (the report names its host, and only runs of the same host compare line by line).
- Before a release, run `just copilot-models` and carry into the PR the differences that touch an
  agent file's model; a model GitHub no longer lists that an agent file names makes `just check`
  fail until the agent file changes.
- `main` is protected: every change goes through a pull request, merged by rebase once CI
  (`just check` on Linux and Windows, the Windows check in two shards, `just scenario` on Linux,
  and `just eval-dry-run` on Linux and Windows) is green. macOS runs apart, in
  `.github/workflows/macos.yml`, after the merge or on demand, and is not waited for.

## Code standards

The plugin's Python (every `.py` file under `skills/`, tests included) meets these targets, and
`just check` enforces them on Linux, macOS and Windows through `just lint` and two tests
(`tests/test_code_targets.py`):

- **File:** at most 400 lines, one responsibility per module, no import cycle.
- **Function:** at most 50 lines, complexity at most 10, at most 5 arguments, 12 branches, 6
  returns, 50 statements, nesting at most 3 levels.
- **Style:** `ruff format` and `ruff check` clean (`E`, `W`, `F`, `I`, `B`, `UP`, `SIM`, `C90`,
  `PL`, `RUF`), lines of 100 at most; a `# noqa: <code>` names its code and says why.
- **Types:** every function annotated, `mypy --strict` clean.
- **Start-up:** the CLI's start-up (parsing and dispatch) imports only the standard library and
  chantier's own modules; a command imports its libraries when it runs (`test_code_targets.py`
  checks `--version` and `--help`).

The tooling scripts (`scripts/`) meet the Style target too (`ruff format` and `ruff check` clean, through
`just lint`); the other targets stay for the plugin's Python under `skills/`.

The code of `src/chantier/` is in layers, and a module imports only from its own layer or the ones
below: `core/` (errors, files, clock, git, the JSON records as pydantic models, the repository,
the plan's store, the batch, the seat), then the domain modules (`lifecycle/`, `playbook/`,
`costs/`, `status/`, `rails.py`, `procs.py`, `plugin_files.py`), then `commands/` (one module per family of commands,
each with its `register(sub)`) and `board/`, then `cli.py`.

The modules listed in `tests/test_store_reads.py` read the planning folder only through the plan's store
(`Repo.store`); a new module of `board/`, `forge/` or `status/` follows it. `tests/test_store_runtime.py`
proves it at run time: the board, `status` and the forge reader open or list no file of the planning folder outside
the store. The configuration is not the store's: `playbook/` reads it.

A dependency must replace hand-written code and ship wheels for Linux, macOS (x86_64 and arm64)
and Windows: the root `pyproject.toml` sets `no-build = true`, so nothing is built from source. After
a change to its dependencies, run `uv lock` (from the root); `just lint` refuses a stale lock.

The board's page (`clients/web/`: HTML, CSS and native ES modules, no build step, no framework)
meets these targets, which `just lint` (Biome, run by `uvx` on a Node.js taken from PyPI and pinned
in the `justfile`) and `tests/test_code_targets.py` enforce:

- **File:** every `.js` and `.css` file at most 300 lines (Biome checks both), one responsibility
  per module, one module per view under `js/views/`.
- **Function:** at most 50 lines, at most 5 parameters, cognitive complexity at most 10 (Biome has
  no cyclomatic rule: its cognitive one is the closest, and the stricter for nesting); `const` by
  default, no `var`, no unused variable or import, no global but the module's scope.
- **CSS:** no `!important`, no id selector, nesting at most 3 levels (the test counts the braces;
  Biome has no such rule), tokens only, as `clients/web/DESIGN.md` says (every colour, radius, space
  and type size is a token of `css/tokens.css`), and a computed width or colour passed as a custom
  property.
- **Page:** no inline script or style, no `style=` and no `on...=` attribute, no resource loaded
  from outside (the policy allows `self` only; the page loads its own font from `clients/web/fonts/`,
  `font-src 'self'`, and no font from outside), every link, script and import relative and inside
  `clients/web/`, `innerHTML` set in `js/core/dom.js` only.
- **Words:** one file per language under `js/i18n/`, the same keys in each (a test checks it); a
  language is added by one file and one line in `js/model/words.js`.
- **Layout:** `js/core/` (`transport`, `store`, `router`, `refresh`, `paint`, `dom`, `format`: no view
  knowledge), `js/model/` (`semantics`, `grill`, `events`, `words`: pure, no DOM, the one place
  where "to review", the chain, the merge order, the levels and the rounds are defined),
  `js/ui/` (the shell: icons, parts, sidebar, picker, bottom bar, header, host),
  `js/views/` (`registry.js` and one module per view), `css/` (`tokens`, `base`, `shell`,
  `components`, `components/` (the card, the column and the chip, one sheet each), `widgets`,
  `panel`, then one file per view; the board's design rules are in `DESIGN.md`).
- **A view's contract:** `render(state)` returns markup built with `html` from `core/dom.js`;
  `mount(root, state)`, optional, runs once per project and view and returns its cleanup;
  `after(root, state)`, optional, runs after every paint (to measure or draw arrows). A view reads
  the store's state and the model, never `fetch`, a WebSocket or `localStorage`; only `js/core/transport.js` (with `ws-link.js` and `http-link.js`) opens a WebSocket or fetches an `api/` address, the page's own files staying allowed; the URL and `localStorage`
  belong to `core/router.js` and `core/store.js`.
- **HTML escaping:** the `html` tag escapes every value unless it is markup built by `html`, a list
  of it, or `raw(...)` (for trusted constants such as icons). Never concatenate a string from the
  record into markup. A redraw goes through `core/paint.js`, which keeps focus (`data-key`) and
  scroll (`data-scroll`) and draws nothing when the markup is unchanged.
- **Lint tool:** Biome 2.6.7 through `uvx --from nodejs-wheel==24.19.0 npx --yes @biomejs/biome@2.6.7`
  (`just lint`); `biome.json` at the root holds the rules.

## Versions

One version, `MAJOR.MINOR.PATCH`, is carried by the CLI, the root `pyproject.toml` and `uv.lock`,
`SKILL.md`, the plugin manifests and marketplaces, and the agents. Never edit it by hand:

```bash
just version-show
just version 1.2.3            # an exact version
just bump-version             # patch; or `just bump-version minor`, `just bump-version major`
```

The script writes nothing if one file disagrees with the current version. Preflight refuses to
run when the skill, the CLI and the agents disagree, so every file must move together.

## Release

1. From an up-to-date `main` with green CI, or, for a release CR above other CRs of a stack or a
   series, from the branch of the highest open CR under it, take the version: the release CR's, else the Driver's choice, with
   its reason in the PR. Then, on a new branch, write the release folder `docs/release-notes/<today>-vX.Y.Z/` as
   [docs/release-process.md](docs/release-process.md) says.
2. Prepare the release. This checks the claims file, then the notes of the version to be
   released, then runs `just lint` and `just test`, and only then bumps the version and commits in
   one step: it stages `docs/release-notes/` and the release's claims file
   (`evals/results/claims-vX.Y.Z.md`) and commits `release: vX.Y.Z`, the one commit that stays
   `main`'s head once the PR is merged, which step 4's `just tag` relies on; it pushes nothing. The
   claims file must exist in the release branch's tree when `just release` runs (committed, or
   untracked there): when it does not, `just release` refuses at its start, before the bump:

   ```bash
   just release          # patch; or `just release minor`, `just release major`
   ```

   A run that fails or is killed is simply run again: the version to release comes from the one
   committed at `HEAD`, so it is never bumped twice. It takes over 12 minutes: run it where no
   shell timeout can cut it.

3. Push the branch and open the pull request. The user reviews the release folder in the PR's body
   and its files, and merges it by rebase once CI is green, after the changes it releases (in a
   stack, from the release PR in one action or one PR at a time from the bottom, the PRs above it
   left for the next release; under the release's grant the steering session merges it alone once
   the PRs under it are merged; a change inserted below it makes the release PR update its release
   notes). That merge starts the next steps.
4. Tag the merged commit on `main` and push the tag. It runs from the main checkout, on `main`:

   ```bash
   just tag    # or: just --justfile <main checkout>/justfile tag
   ```

   `just tag` first fast-forwards the main checkout to `origin/main`, and never by force. It
   refuses, changing nothing, in four cases: the checkout is not on `main`, it has tracked changes,
   the fetch fails, or main cannot fast-forward. Each refusal says what to do; you settle the
   checkout by hand and run `just tag` again.

   It then refuses unless origin/main's head is the `release: vX.Y.Z` commit of the local version, so
   a commit pushed after the merge never gets the tag.

   Its `main checkout: ...` line says when `uv.lock` changed. In chantier's own checkout, the sync
   then follows (after a merge that changes `uv.lock`, as `CONSTITUTION.md`,
   "The package and how it runs", says).

5. Publish the reviewed notes as they are, with the images attached:

   ```bash
   uv run --script scripts/release_notes.py --prepare vX.Y.Z --output <tmp>/release-notes.md --assets <tmp>/assets
   gh release create vX.Y.Z --title vX.Y.Z --verify-tag --notes-file <tmp>/release-notes.md <each file that --prepare listed>
   ```

   `--verify-tag` makes `gh` refuse when the tag `just tag` pushed is not on the forge, instead
   of creating one.

   A typo found after publication is fixed by editing the release on GitHub. The published text
   may then differ from the file, and that is accepted.
6. The user posts the thread from `tweet.md`.

Users get the new version by updating the plugin from its marketplace, then restarting their
session.
