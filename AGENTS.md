# AGENTS.md

- Run `just check` before you hand back; it must pass on Linux, macOS and Windows. A chantier
  worker (a subagent a Driver starts: Coder, Inspector, Verifier, Conflict resolver, Debugger)
  runs `just check-changed <base>` as its fast gate instead, `<base>` being the one on its brief's
  `worktree:` line (in a stack, the branch below), and does not run the whole suite. The CR's
  Driver does not run it for a CR with a PR: the `check` jobs at the PR's head are its check.
  Work handed back with no PR is still checked by a local `just check`. Everyone else, a session
  outside a batch included, runs `just check`.
- The PR's CI is this project's pre-push gate: a CR's Driver still rebases first, but runs neither
  `just check` nor `just eval-dry-run` before the first push. The jobs that stand in are every
  `just check` job of Linux and Windows, shards included, and `just eval-dry-run` on ubuntu and on
  Windows, read from the forge's check list at the PR's pushed head and judged as today (macOS
  runs in its own workflow, after the merge or on demand, and is never waited for). A red one that
  is the CR's is a round. One exception: the Driver still does the empty-cache run of a changed
  `eval-dry-run` job ([CONTRIBUTING.md](CONTRIBUTING.md), "Daily work"). It proves the job's steps;
  it is not a pre-push gate.
- The long gate is the pipeline's `just scenario (ubuntu-latest)` job, green at the PR's head: a
  change to the CLI, the cards or the scenario passes it before its PR; a change to the docs or the
  eval kit alone needs none. Windows coverage: before a PR is called ready to merge, it also
  passes the long gate `scenario` locally (`chantier gate <cr> scenario`) at its head. In a
  parallel or series batch each PR the long gate covers owes this run, since each lands alone on
  main (a docs-only or eval-kit-only PR owes none). In a stack batch only the CR on top of the
  stack owes it, a docs-only top included, and when a CR joins on top the run moves to it; releases
  cut the stack into parts (under the first, between two, above the last), and then the top of each
  part owes it, the run moving to a CR that joins on top of its part. No Windows run covers the
  merged result; that is left to the pipeline's ubuntu job.
- A change to `hooks/` or `types/` passes `just mod` before its PR; the agent runs it itself, and
  one that cannot stops and says so, with no workaround.
- `main` is protected: work on a branch, open a PR, merge by rebase when CI is green.
- The plugin must work with no setup (a runnable long gate needs its `long_gate.commands` entry in
  the code repository's root `chantier.yaml`): the user's `AGENTS.md`, and optional `chantier.yaml` (or
  `chantier.yml`) files, at the project's root and, with an external planning surface, at the
  surface's root and in the project's folder there, are the only configuration, above the plugin's
  shipped `config/chantier.defaults.yml`; the user's profiles (`chantier login`, see `CONSTITUTION.md`), only say where a project's commands run (with none, chantier runs on the shipped defaults; `uv` is the only tool to install, and the CLI needs no network once uv's cache holds its
  packages, except the Board's read of a batch's PRs, the forge reader, the Chantier Board's planning sync, whose fetch and push need it, the board's Griller run (the host CLI's calls to its model), and the forge calls of `ship`, `take`, `round`, `handoff`, `forge-stack` and `issues on`, made with the user's own `gh` or `glab` (see `CONSTITUTION.md`), `chantier push`'s push to the remote, and a command run through a profile (`chantier login`), which reaches the profile's Board), and on a batch recorded on T3 Code the commands that price its spend (`cost`, `close`, and `status --refresh`, `pause` and the board's live figure with them) read T3 Code's store, read-only (its SQLite file in T3 Code's user data folder, `$CHANTIER_T3CODE_DATA` else `~/.t3/userdata`), for the Claude transcript of each of the batch's threads, and write nothing there (the user's answer budget-Q1, 2026-12-01; `issues budget` and `issues --spend` read it too, with or without a batch, for the issue Griller's threads, and also read, read-only, those sessions' Claude Code transcripts and Copilot's session data), and chantier writes only in the planning folder (`.agents/changes/`, or the project's folder of an
  external planning surface), as plain JSON and Markdown (among them the project's `issues.json`, written by `issues on|off`, its `issues` entries by `issues assign`, `claim`, `release`, `budget` (its `warned`) and `budget --raise` (the Chief of Staff's, or the issue Griller's on the user's yes) and `sync --posted`, and its `read_at` by the forge reader, never published, every one of these writes under `chantier/issues.lock` in the git folder; and a CR's `work/issue-state.md`, written by `issues sync`), and, through the launcher's `--sync` in
  the dev mode, uv's sync of chantier's own checkout's `.venv`, and the project's `chantier.yaml` in an
  external planning surface's project folder, from the board's Configuration page and from
  `chantier models set`, and the planning surface's root `chantier.yaml`, which the board's Configuration page writes for its `surface` key alone (`surface.slots`, the limit on the Drivers across the surface, and `surface.reservation`, how long a freed slot waits for its project), and `chantier models set --surface` for one role's list, with the same reading, checks and writing as the project's file, and, after the user's yes, a `/chantier:configure` session for all the surface's projects (an agent's file edit, not the CLI's), and which the surface's planning sync publishes, being a published path, and, with no external planning surface, the code repository's root
  `chantier.yaml`, from `chantier models set`, which chantier neither commits nor pushes (through a
  profile, the same file on the Board's machine), and a
  `/chantier:configure` session's own edit of the project's `chantier.yaml`, after the user's yes (an
  agent's file edit, not the CLI's), and a CR's
  cleaned archive in its PR when the project asks for it, and fast-forwards a clean main checkout
  after a merge it records, and `chantier push` updates a CR's recorded branch on the remote (and the worktree's tracking ref), the Chantier Board keeps its two keys, and the user's profiles (`chantier login`, `logout`), in `chantier/profiles.json` (mode 0600), and `live` keeps the two column widths the user dragged in `chantier/live.json` (the user's default mode, written by `live` only), two files outside any project, in the user's config folder (`$CHANTIER_CONFIG_HOME`, else `platformdirs`' user configuration folder: `%APPDATA%` on Windows, `~/Library/Application Support` on macOS unless an absolute `$XDG_CONFIG_HOME` is set, `$XDG_CONFIG_HOME` or `~/.config` elsewhere); a profile applies only to the projects it was logged in for, and to none served by another surface on this machine, the host CLI that the board's Griller runs keeps its own
  session files, as for any session of the user, and while it serves its PID, address
  and version, and the forge reader's PID, version and last reads, in the repository's git folder
  (`chantier/board.json`, with its write lock `chantier/board.json.lock`; the forge reader's lock is
  `chantier/board-forge.lock`), and the role briefs `brief` writes
  (`chantier/briefs/<project>/<batch>/<unit>-<role>.md`), overwritten at each run, never
  published, and the Chantier Board's planning sync commits, rebases and pushes the planning
  surface's published paths (`projects/` and the root `chantier.yaml`, never the surface's other
  files), rebases and pushes with them the local commits of the surface's branch made by hand, and
  keeps `chantier/board-sync.lock` and `chantier/board-sync.wake` in the git folder,
  `issues.json`'s lock `chantier/issues.lock` there too, the live surface-slot reservations (`chantier/surface-slots.json`, never published, and its lock `chantier/surface-slots.lock` beside it, in the git folder),
  each watcher's lock too (`chantier/watch-<project>/<session>.lock`: one per project and session
  that ran a watcher, held while it runs, empty, never removed; a seatless watcher also holds
  `<session>.noseat` beside it, the same way),
  and removes the merged and done CRs' worktrees and
  branches at a batch's end (see `CONSTITUTION.md`), and,
  on the user's yes, the Chief of Staff adds to `~/.claude/settings.json` the allow rules preflight's P10 named and those `issues on` names, and replaces, in `~/.claude/settings.json`, `.claude/settings.json` and `.claude/settings.local.json`, a rule of the user's that names, in the old form, `chantier serve`, `chantier webui`, `chantier board serve` or `chantier board webui` with the replacement P10 names, and nothing else
  there.
- `agents/` (Claude Code) and `com.github.copilot/agents/` (Copilot) are hand-written, one file
  per role and host: change a role on both hosts together; their bodies must stay identical.
- A role's contract lives in `skills/chantier/references/` (the cards), never in an agent file
  or in the CLI. The CLI reads the roles as data (each role's card, wrapper, first line and kind)
  and prints a role's brief whole: the parent starts an agent with the short prompt `brief`
  prints, which names the brief file holding the card. A card says what the role judges; the CLI
  refuses with its rails (`rails.py`), advises with `next` and its `next:` lines, and never
  decides a merge or a take-back: `judge` only words the ask to the user, the steering session
  decides, and the user's yes merges. A user's project rules rank above both. The CLI knows roles
  only as data (`skills/chantier/roles.yaml`, read by `brief`, `help --for` and `msg steering`);
  two named exceptions: the cost code knows the two specification
  agents by their agent type (`spec-writer`, `spec-critic`), to put them on the grill line, and the surface
  Board knows the board's Griller (`board-griller`), to start it with its brief and read its
  `[griller→board]` line (see `CONSTITUTION.md`).
- The CLI's scope: the CR lifecycle, the batch's frame (limits, record, STATUS files), the means
  to synchronise and a few tools. The agents do the work, git and the forge included; a new CLI
  tool comes from measured token-costly behaviour, never from speculation. The CLI runs no git
  write and no forge call but those `CONSTITUTION.md` names. That file is part of the project's
  rules, with the same rank as this one, read by section: before you change what a command, the
  Chantier Board, a watcher or the planning sync reads, writes or runs, read its section there. A
  new exception is written there, not in this bullet; a new written file or use of the network
  also goes in the "no setup" bullet.
- Never edit a version by hand: `just version X.Y.Z` or `just bump-version [minor|major]`.
- The CLI is one Python package declared in the root `pyproject.toml`, its dependencies listed
  there once and locked in `uv.lock`. One method runs it, `uvx --from <source> chantier`: as a
  plugin, from the plugin's own folder; in chantier's own checkout (a `.git` at the plugin root),
  when the session's project is chantier (the dev mode),
  `uv sync --locked --project` at the moments the cards name (a session's start, a batch's
  start, after a merge that changes `uv.lock`, before an eval's launch); it checks first, and a sync that chantier's own
  processes block names them and waits, never stopping or killing one but the session's own board
  and watcher on the user's yes (the cards), then `uv run --no-sync --project` runs the local
  code, live; the plugin ships one launcher, `skills/chantier/scripts/chantier.py`, run as
  `uv run --script "<plugin root>/skills/chantier/scripts/chantier.py" …` from uv's own
  environment, never the checkout's `.venv`, which picks the mode by this rule and runs the CLI by
  this one method, adding `--skill` in the plugin mode, and, with `--sync` in the dev mode only,
  runs the checked sync (the check, the holders named read-only, the sync when there are none,
  else `sync pending: held by …`); it stops no process, installs nothing, has no dependency of
  its own and runs no `uv sync` but under `--sync` (built on study-fable-v2's measure, the
  `$CHANTIER` paragraph of about 2.3 KB in each of the four skills, and the user's answers
  simplify-cards-Q18 and Q22); chantier's own sessions never run `uvx --from <checkout>`, with one
  exception: the build check before an eval's launch ([evals/README.md](evals/README.md)), which
  runs no chantier command, only `python` in the served build; other projects run the
  plugin mode, `uvx --from <plugin root>`, even from chantier's checkout. Another project runs
  chantier from its checkout in plugin mode, a build that points at the checkout's source, so each
  new process runs the code the checkout holds, with no version bump; uv builds again only when
  `pyproject.toml` changes. A process already running (a board, its planning sync, the forge reader, a
  watcher) keeps the modules it has loaded until it is replaced (for the board, `board --restart`
  on the user's yes), and anything it loads or serves later (a module, a card, a web client file)
  comes from the checkout as it then stands, with no notice at equal versions. While a chantier dev
  session holds its seat (its `seat.json` names a `build`, its watcher's lock is held), watchers of
  another build (a plugin copy, another checkout) start no board, and a board of another build is
  replaced by `board --restart` on the user's yes; a plugin-mode session of the same checkout is
  the same build. The dev session is still told, on `status`, the watcher's start line and `board`,
  when the board runs another build than its checkout's (`board.json` records each entry's
  `source`).
  A dependency ships wheels for Linux, macOS
  and Windows and replaces hand-written code. The CLI stays portable (POSIX and Windows, UTF-8
  everywhere).
- Tests (`tests/`) check the structure and the CLI's refusals on a prepared state, calling the CLI
  in-process: keep them few, parametrized and fast (`just test` at most 30 s above its 18.5 s of
  2026-11-14 on the user's Windows machine); the batch workflow belongs to `just scenario`.
- A session here runs chantier itself, read live from the main checkout: use it to debug it. An
  edit loads at the next session or with `/reload-plugins`, with no reinstall; a worktree's edit
  loads once merged into the main checkout.
- Each chantier batch ends, before its release, with the cost eval: a `real-foreman` run in `stack`
  mode, on the host the batch ran on, on the frozen 5 CRs of `evals/kit/sandbox-crs/` (no new
  campaign, so runs stay comparable). The Chief of Staff names it in the batch's plan and starts it
  on the owner's go. The run's report holds the cost scorecard against run 8
  (`evals/results/cost-real-foreman-2026-12-03-run8.json`, the fixed reference) and, once there is
  one, against the previous batch's closing eval, with the targets of the batch's CRs; its JSON is
  saved whatever its verdict.
- During an eval the main checkout does not change, neither its files nor its branch: any other
  work goes in a worktree. An eval's workspace is outside this repository: it does not read
  `.claude/settings.json` and gets the plugin from the user's own install.
- A change under `skills/chantier/scripts/cli/src/chantier/clients/web/` (the web client) reads its `DESIGN.md` first and
  keeps it true.
- Screenshots of a change that can be seen (a board page, a docs diagram, a command's coloured
  output): [.agents/guidelines/screenshots.guidelines.md](.agents/guidelines/screenshots.guidelines.md)
  says the technique, the before and after, and where they go in the PR.
- No model outside the role's list without the user's yes to that model; no look-alike tool or
  agent. A role's `model` and `escalation` are ordered lists, shipped or written by the user in a
  `chantier.yaml`; the next entry is taken only when the host does not offer the model before, or
  refuses it as unavailable or unknown, or for a limit; or, for a study's review, the entry the
  user names when asking the Researcher for it (on T3 Code by `--offered`). No look-alike model, tool or agent chosen
  by chantier and no workaround in the skill or the CLI; an agent judges freely within what it has.
- Repository text in English. See [CONTRIBUTING.md](CONTRIBUTING.md).

## chantier

- planning: https://github.com/gsemet/gsemet-foss-planning-surface, projects/chantier
- release: [CONTRIBUTING.md](CONTRIBUTING.md), "Release", and [docs/release-process.md](docs/release-process.md); the claims before a release: [evals/README.md](evals/README.md), "Before a release: the claims"
- demo: `docs/demo/README.md`, "A live demo"
