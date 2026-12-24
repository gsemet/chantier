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
- The plugin must work with no setup. Before you add or change a configuration file or key, a file
  or setting that chantier (or an agent for it) writes, a use of the network or a tool to install,
  read `CONSTITUTION.md`, "No setup, the files written and the network".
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
  also goes in `CONSTITUTION.md`, "No setup, the files written and the network".
- Never edit a version by hand: `just version X.Y.Z` or `just bump-version [minor|major]`.
- The CLI is one Python package, run by one method, and stays portable (POSIX and Windows, UTF-8
  everywhere). Before you sync the checkout, run chantier by any command but the `$CHANTIER` you
  were given, or change the launcher, the launch modes, `pyproject.toml`, `uv.lock` or a dependency,
  read `CONSTITUTION.md`, "The package and how it runs".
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
  user names when asking the Researcher for it (on T3 Code by `--offered`). A `newest-<family>` entry
  the user wrote in a list is their yes, by family, to the newer models it resolves to. No look-alike
  model, tool or agent chosen by chantier and no workaround in the skill or the CLI; an agent judges
  freely within what it has.
- Repository text in English. See [CONTRIBUTING.md](CONTRIBUTING.md).

## chantier

- planning: https://github.com/gsemet/gsemet-foss-planning-surface, projects/chantier
- release: [CONTRIBUTING.md](CONTRIBUTING.md), "Release", and [docs/release-process.md](docs/release-process.md); the claims before a release: [evals/README.md](evals/README.md), "Before a release: the claims"
- demo: `docs/demo/README.md`, "A live demo"
